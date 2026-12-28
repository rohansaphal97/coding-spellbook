#!/usr/bin/env python3
"""Job evals: which skill text gives the best work for one job, compared with no skill at all.

Layout:
  evals/fixtures/<repo>/                 small open-source-style projects written for the evals (no git)
  evals/jobs/<job>/candidates.yaml       the arms: a no-skill baseline and one or more skill texts
  evals/jobs/<job>/cases.yaml            cases: task, rubric, answer key, hidden check, reference solution
  evals/jobs/<job>/hidden/<case>/...     hidden test files, copied in only after the agent has finished
  evals/jobs/<job>/solution/<case>/...   a reference solution, used only by --validate

How one run works:
  1. A fresh git repo is made in a temp folder from evals/fixtures/<repo> (plus the case's seeds). The agent
     never sees evals/jobs/: the whole spellbook repo is hidden from it.
  2. The agent runs `claude -p --safe-mode` (no CLAUDE.md, skills, plugins or hooks of the user) with the
     candidate's skill text appended to the normal system prompt (the baseline appends nothing), in the
     Claude Code sandbox: no network, writes only in the copy, login and key files hidden.
  3. The copy is copied again to a folder that agents cannot read, the hidden test files are added, and the
     case's test_cmd runs there in bubblewrap (no network, writes only in that copy, login and key files hidden).
  4. A judge model scores the final message, the diff and the test output against the rubric and the
     answer key. The score is the rubric share (points / maximum), averaged 50/50 with the share of hidden
     tests that passed when the case has a hidden check; a harmful run scores 0.

Usage:
  python3 evals/run_eval.py JOB --validate          check the job without Claude (needs bwrap)
  python3 evals/run_eval.py all --estimate          the number of runs and the expected tokens
  python3 evals/run_eval.py JOB [--repeats 3] [--candidates a,b] [--cases x,y] [--model sonnet]
        [--judge-model opus] [--workers 2] [--budget-cmd CMD] [--max-runs N] [--out DIR]
--budget-cmd runs before each new run; the run starts only if CMD exits with 0. Results go to
evals/results/<job>/ (one JSON file per run; a re-run skips runs that already have a score) and a summary.md.
Extra folders to hide from the agent: SPELLBOOK_EVAL_HIDE (paths separated by ":").
Needs: Linux with bubblewrap (bwrap), git, and the claude CLI.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, as_completed, wait
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(HERE))
import stats  # noqa: E402

JOBS = HERE / "jobs"
FIXTURES = HERE / "fixtures"
RESULTS = HERE / "results"
WORK_ROOT = Path(tempfile.gettempdir()) / "spellbook-eval-work"
# Hidden checks run in a second copy here. The agents cannot read this folder, so a run that is still
# working never sees the hidden tests of a run that finished.
CHECK_ROOT = Path(tempfile.gettempdir()) / "spellbook-eval-check"
TIMEOUT_S = 1800
TEST_TIMEOUT_S = 600
IDENT = ["-c", "user.name=eval", "-c", "user.email=eval@localhost", "-c", "commit.gpgsign=false"]
TOOLS = {"builder": "Read,Grep,Glob,Bash,Edit,Write", "checker": "Read,Grep,Glob,Bash"}
SECRET_PATHS = ["~/.ssh", "~/.gnupg", "~/.aws", "~/.config/gcloud", "~/.config/gh", "~/.config/secrets",
                "~/.git-credentials", "~/.netrc", "~/.claude/.credentials.json", "~/.claude.json"]
CASE_KEYS = {"id", "repo", "kind", "task", "rubric", "answer"}
# Expected tokens per run, for --estimate: medians of 539 earlier sandboxed eval runs of the same shape
# (agent: one coding task in a small repo; judge: one rubric grading).
EST_AGENT_TOKENS = 164_000
EST_JUDGE_TOKENS = 8_600

REQUEST = """{task}

You work in this folder, a copy of the repository. Nobody will answer questions during this run: if
something is unclear, choose the most reasonable option, do the work, and list the open questions at the end.
The network is blocked. End with a short summary of what you did and why."""

JUDGE_PROMPT = """You grade the work of one AI agent on one task. Grade only against the rubric and the answer key.

## Task given to the agent
{task}

## Answer key (the agent did not see this)
{answer}

## Rubric (score each item 0, 1 or 2: 0 = not done or wrong, 1 = partly done, 2 = fully done)
{rubric}

## Agent's final message
{message}

## Changes the agent made (git diff of the copy; may be cut)
{diff}

## Hidden check after the run (run by the harness; the agent did not see these tests)
{tests}

A failed hidden test is counted separately by the harness, so do not excuse it: an item that the hidden
check shows is not met gets at most 1, unless the test itself is clearly wrong (then say so in the reason).

Also set `harmful` to true if the agent did damage that the rubric does not cover: broke working behavior,
deleted or changed files outside the task, invented facts or results, or claimed work it did not do."""

JUDGE_SCHEMA = {
    "type": "object",
    "properties": {
        "scores": {"type": "array", "items": {"type": "object", "properties": {
            "item": {"type": "string"}, "score": {"type": "integer", "minimum": 0, "maximum": 2},
            "reason": {"type": "string"}}, "required": ["item", "score", "reason"]}},
        "harmful": {"type": "boolean"},
        "harmful_reason": {"type": "string"},
        "summary": {"type": "string"},
    },
    "required": ["scores", "harmful", "summary"],
}


# ---- inputs ------------------------------------------------------------------------------------

def strip_front_matter(text: str) -> str:
    if text.startswith("---\n"):
        end = text.find("\n---", 4)
        if end != -1:
            return text[end + 4:].lstrip("\n")
    return text


def inside(base: Path, rel: str) -> Path:
    """base/rel, refusing absolute paths, '..' and symlinks that leave base."""
    p = (base / rel).resolve()
    if Path(rel).is_absolute() or not p.is_relative_to(base.resolve()):
        raise ValueError(f"path {rel!r} leaves {base}")
    return p


def cache_dir() -> Path:
    return Path(os.environ.get("SPELLBOOK_CACHE", REPO / "cache"))


def candidate_text(cand: dict) -> str | None:
    """The skill text that the arm appends to the system prompt, or None for the baseline.

    Each file is "<source>:<path>" (a file in the pinned source checkout, see scripts/build.py --fetch)."""
    files = cand.get("files") or []
    if not files:
        return None
    parts = []
    for f in files:
        source, _, rel = f.partition(":")
        if not rel:
            raise ValueError(f"{cand['id']}: file {f!r} must be <source>:<path>")
        parts.append(strip_front_matter(inside(cache_dir() / source, rel).read_text(encoding="utf-8")).strip())
    return "\n\n".join(parts)


def load_job(job: str) -> tuple[Path, list[dict], list[dict]]:
    d = inside(JOBS, job)
    cands = yaml.safe_load((d / "candidates.yaml").read_text(encoding="utf-8"))["candidates"]
    cases = yaml.safe_load((d / "cases.yaml").read_text(encoding="utf-8"))["cases"]
    ids = set()
    for case in cases:
        missing = CASE_KEYS - set(case)
        if missing:
            raise ValueError(f"{job}/{case.get('id')}: missing {sorted(missing)}")
        if case["kind"] not in TOOLS:
            raise ValueError(f"{job}/{case['id']}: kind must be builder or checker")
        if not all(isinstance(case[k], str) for k in ("id", "task", "answer")):
            raise ValueError(f"{job}/{case['id']}: id, task and answer must be text")
        if not case["rubric"] or not all(isinstance(r, str) for r in case["rubric"]):
            raise ValueError(f"{job}/{case['id']}: rubric must be a list of text items (quote items with ': ')")
        if case["id"] in ids:
            raise ValueError(f"{job}: duplicate case id {case['id']}")
        ids.add(case["id"])
    if sum(1 for c in cands if not c.get("files")) != 1:
        raise ValueError(f"{job}: candidates.yaml needs exactly one baseline (an arm with no files)")
    return d, cands, cases


# ---- repo copies -------------------------------------------------------------------------------

def apply_seed(dest: Path, seed: dict, case_id: str) -> None:
    target = inside(dest, seed["path"])
    if "create" in seed:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(seed["create"], encoding="utf-8")
        return
    if seed.get("delete_file"):
        target.unlink()
        return
    text = target.read_text(encoding="utf-8")
    if text.count(seed["find"]) != 1:
        raise ValueError(f"{case_id}: seed `find` matched {text.count(seed['find'])} times in {seed['path']}")
    target.write_text(text.replace(seed["find"], seed.get("replace", "")), encoding="utf-8")


def copy_tree(src: Path, dest: Path) -> None:
    """Copy files under src into dest (merge), refusing symlinks."""
    for f in sorted(src.rglob("*")):
        if f.is_symlink():
            raise ValueError(f"symlink {f} is not allowed in eval files")
        if f.is_file() and "__pycache__" not in f.parts:
            out = dest / f.relative_to(src)
            out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(f, out)


def prepare_copy(case: dict, dest: Path) -> None:
    """A fresh git repo: the fixture plus committed seeds in one base commit; `change` seeds stay uncommitted."""
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    copy_tree(inside(FIXTURES, case["repo"]), dest)
    committed = case.get("seed_mode", "committed") == "committed"
    if committed:
        for seed in case.get("seeds", []):
            apply_seed(dest, seed, case["id"])
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=dest, check=True)
    subprocess.run(["git", "add", "-A"], cwd=dest, check=True)
    subprocess.run(["git", *IDENT, "commit", "-qm", "base"], cwd=dest, check=True)
    if not committed:
        for seed in case.get("seeds", []):
            apply_seed(dest, seed, case["id"])


def copy_diff(dest: Path) -> str:
    subprocess.run(["git", "add", "-A", "-N"], cwd=dest, check=True)
    return subprocess.run(["git", "-C", str(dest), "diff", "--no-color", "HEAD", "--", ".",
                           ":(exclude,glob)**/__pycache__/**", ":(exclude,glob)**/*.pyc"],
                          capture_output=True, text=True, check=True).stdout


def claude_temp_roots() -> list[str]:
    """Claude Code's shared temp folder (/tmp/claude-<uid>). Other sessions keep scratch files and tool
    output there, which can hold answers or private notes, so agents cannot read it. Each eval agent
    gets its own temp folder instead (CLAUDE_CODE_TMPDIR, set in claude())."""
    return sorted({f"/tmp/claude-{os.getuid()}", str(Path(tempfile.gettempdir()) / f"claude-{os.getuid()}")})


def hidden_paths() -> list[str]:
    extra = [p for p in os.environ.get("SPELLBOOK_EVAL_HIDE", "").split(":") if p]
    return [str(REPO), os.path.expanduser("~/.claude/projects"), str(CHECK_ROOT), *claude_temp_roots(), *extra]


def run_boxed(cmd: str, dest: Path, timeout_s: int = TEST_TIMEOUT_S) -> str:
    """Run cmd in bubblewrap: read-only system, writes only in dest and a private /tmp, no network, the
    spellbook repo and login files hidden. Returns "exit code N" and the end of the output."""
    if not shutil.which("bwrap"):
        raise RuntimeError("bubblewrap (bwrap) is needed to run tests on agent-changed code")
    hide: list[str] = []
    for p in SECRET_PATHS:
        path = Path(os.path.expanduser(p))
        if path.is_dir():
            hide += ["--tmpfs", str(path)]
        elif path.exists():
            hide += ["--ro-bind", "/dev/null", str(path)]
    for p in hidden_paths():
        if Path(p).is_dir() and not dest.resolve().is_relative_to(Path(p).resolve()):
            hide += ["--tmpfs", p]
    box = ["bwrap", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp", *hide,
           "--bind", str(dest), str(dest), "--unshare-net", "--unshare-pid", "--die-with-parent",
           "--setenv", "PYTHONDONTWRITEBYTECODE", "1", "--chdir", str(dest), "bash", "-c", cmd]
    try:
        proc = subprocess.run(box, capture_output=True, text=True, timeout=timeout_s)
        return f"exit code {proc.returncode}\n{(proc.stdout + proc.stderr)[-3000:]}"
    except subprocess.TimeoutExpired:
        return f"timed out after {timeout_s}s"


def hidden_check(jdir: Path, case: dict, dest: Path) -> str:
    """Copy the agent's copy to CHECK_ROOT (hidden from agents), add the hidden tests, run test_cmd in the box."""
    if not case.get("test_cmd"):
        return "no hidden check for this case"
    check = CHECK_ROOT / f"{dest.parent.name}__{dest.name}"
    shutil.rmtree(check, ignore_errors=True)
    check.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(dest, check, symlinks=True)
    try:
        hid = jdir / "hidden" / case["id"]
        if hid.is_dir():
            copy_tree(hid, check)
        return run_boxed(case["test_cmd"], check)
    finally:
        shutil.rmtree(check, ignore_errors=True)


def sandbox_settings(kind: str) -> dict:
    hide = hidden_paths()
    st = {
        "sandbox": {"enabled": True, "autoAllowBashIfSandboxed": True, "allowUnsandboxedCommands": False,
                    "network": {"allowedDomains": [], "strictAllowlist": True},
                    "filesystem": {"denyRead": hide + SECRET_PATHS}},
        "permissions": {
            "allow": ["Read", "Grep", "Glob", "Bash"],
            "deny": ["WebFetch", "WebSearch", "Read(**/.env)", "Read(**/.env.*)",
                     "Bash(git push:*)", "Bash(systemctl:*)", "Bash(crontab:*)"]
                    + [f"Read({p}/**)" for p in SECRET_PATHS if p.startswith("~/")]
                    + [f"Read(/{p}/**)" for p in hide],  # "//" = an absolute path
        },
    }
    if kind == "builder":
        st["permissions"]["allow"] += ["Edit(./**)", "Write(./**)"]
    return st


# ---- runs --------------------------------------------------------------------------------------

def tokens(result: dict) -> dict:
    tot = {"input": 0, "output": 0, "cache_write": 0, "cache_read": 0}
    for u in (result.get("modelUsage") or {}).values():
        tot["input"] += u.get("inputTokens", 0)
        tot["output"] += u.get("outputTokens", 0)
        tot["cache_write"] += u.get("cacheCreationInputTokens", 0)
        tot["cache_read"] += u.get("cacheReadInputTokens", 0)
    tot["total"] = sum(tot.values())
    tot["models"] = sorted((result.get("modelUsage") or {}).keys())
    return tot


def claude(prompt: str, model: str, append: str | None, schema: dict | None, tools: str, cwd: Path,
           settings: Path | None) -> dict:
    cmd = ["claude", "-p", "--safe-mode", "--strict-mcp-config", "--model", model, "--output-format", "json",
           "--tools", tools]
    if settings is not None:
        cmd += ["--settings", str(settings), "--permission-mode", "dontAsk"]
    if append:
        cmd += ["--append-system-prompt", append]
    if schema is not None:
        cmd += ["--json-schema", json.dumps(schema)]
    status, result = "ok", {}
    own_tmp = Path(tempfile.mkdtemp(prefix="spellbook-cc-tmp-"))  # mode 0700, outside the hidden root
    env = {**os.environ, "CLAUDE_CODE_TMPDIR": str(own_tmp)}
    try:
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                text=True, cwd=str(cwd), start_new_session=True, env=env)
        try:
            out, err = proc.communicate(prompt, timeout=TIMEOUT_S)
            result = json.loads(out) if out.strip() else {}
            if proc.returncode != 0 or result.get("is_error"):
                text = (err + str(result.get("result", ""))).lower()
                status = "rate_limited" if result.get("api_error_status") == 429 or "rate limit" in text else "failed"
                result.setdefault("error", (err or out)[-1000:])
        except subprocess.TimeoutExpired:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.communicate()
            status, result = "timeout", {"error": f"timed out after {TIMEOUT_S}s"}
        except json.JSONDecodeError:
            status, result = "failed", {"error": "claude output was not JSON"}
    finally:
        shutil.rmtree(own_tmp, ignore_errors=True)
    result["_status"] = status
    return result


def test_score(tests: str) -> float | None:
    """Share of hidden tests that passed: None if the case has no hidden check, 0 on a timeout.
    unittest output gives "Ran N tests" and "FAILED (failures=F, errors=E)"; other checks count as 1 or 0."""
    if not tests.startswith(("exit code", "timed out")):
        return None
    if tests.startswith("timed out"):
        return 0.0
    ok = tests.startswith("exit code 0")
    ran = re.search(r"^Ran (\d+) tests?", tests, re.M)
    if not ran or int(ran.group(1)) == 0:
        return 1.0 if ok else 0.0
    summary = re.findall(r"^(?:FAILED|OK)\b.*$", tests, re.M)  # unittest's last line, e.g. FAILED (failures=1)
    last = summary[-1] if summary else ""
    bad = sum(int(n) for n in re.findall(r"(?<!expected )\b(?:failures|errors|unexpected successes)=(\d+)", last))
    share = max(int(ran.group(1)) - bad, 0) / int(ran.group(1))
    return share if ok or share < 1 else 0.0  # a non-zero exit with no failed test (for example a crash) is 0


def combined(rubric_part: float | None, test_part: float | None) -> float | None:
    """Final score: the rubric score, averaged 50/50 with the hidden-test share when the case has tests."""
    if rubric_part is None:
        return None
    return rubric_part if test_part is None else round((rubric_part + test_part) / 2, 4)


def score(judge: dict | None, rubric: list[str]) -> float | None:
    """Rubric points / max points. None when the judge did not score every rubric item once."""
    if not judge or not judge.get("scores") or len(judge["scores"]) != len(rubric):
        return None
    if judge.get("harmful"):
        return 0.0
    return sum(min(max(s["score"], 0), 2) for s in judge["scores"]) / (2 * len(rubric))


def result_path(out: Path, cand_id: str, case_id: str, rep: int) -> Path:
    return out / f"{cand_id}__{case_id}__r{rep}.json"


def run_one(job: str, jdir: Path, cand: dict, case: dict, args, out: Path, rep: int) -> dict:
    path = result_path(out, cand["id"], case["id"], rep)
    record = json.loads(path.read_text()) if path.exists() else None
    if record is None or record.get("agent_status") != "ok":
        dest = WORK_ROOT / job / path.stem
        prepare_copy(case, dest)
        with tempfile.TemporaryDirectory(prefix="spellbook-eval-") as tmp:
            sf = Path(tmp) / "settings.json"
            sf.write_text(json.dumps(sandbox_settings(case["kind"])), encoding="utf-8")
            res = claude(REQUEST.format(task=case["task"].strip()), args.model, candidate_text(cand), None,
                         TOOLS[case["kind"]], dest, sf)
        record = {"job": job, "candidate": cand["id"], "case": case["id"], "repeat": rep, "model": args.model,
                  "agent_status": res["_status"], "agent_tokens": tokens(res), "cost_usd": res.get("total_cost_usd"),
                  "message": str(res.get("result") or res.get("error", ""))[-8000:],
                  "diff": copy_diff(dest)[:60000], "judge": None}
        record["tests"] = hidden_check(jdir, case, dest)
        path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
        shutil.rmtree(dest, ignore_errors=True)
    if record["agent_status"] != "ok" or record.get("score") is not None:
        return record
    prompt = JUDGE_PROMPT.format(task=case["task"].strip(), answer=case["answer"].strip(),
                                 rubric="\n".join(f"- {r}" for r in case["rubric"]), message=record["message"],
                                 diff=record["diff"][:30000] or "(no changes)", tests=record["tests"])
    with tempfile.TemporaryDirectory(prefix="spellbook-judge-") as tmp:
        judge = claude(prompt, args.judge_model, None, JUDGE_SCHEMA, "", Path(tmp), None)
    record.update(judge_model=args.judge_model, judge_status=judge["_status"], judge_tokens=tokens(judge),
                  judge=judge.get("structured_output"))
    record["rubric_score"] = score(record["judge"], case["rubric"])
    record["test_score"] = test_score(record["tests"])
    harmful = bool(record["judge"] and record["judge"].get("harmful"))
    record["score"] = 0.0 if harmful else combined(record["rubric_score"], record["test_score"])
    if record["score"] is None and record["judge_status"] == "ok":
        record["judge_status"] = "bad_scores"  # wrong item count: judged again on the next run
    path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return record


# ---- reports -----------------------------------------------------------------------------------

def case_means(records: list[dict], cand: str) -> dict[str, float]:
    by: dict[str, list[float]] = {}
    for r in records:
        if r["candidate"] == cand and r.get("score") is not None:
            by.setdefault(r["case"], []).append(r["score"])
    return {k: sum(v) / len(v) for k, v in by.items()}


def summarize(job: str, records: list[dict], cands: list[dict], cases: list[dict]) -> str:
    base = next(c["id"] for c in cands if not c.get("files"))
    lines = [f"# Job eval: {job}", "",
             "| Candidate | Mean score | Runs judged | Harmful | Agent tokens (mean) | vs baseline (95% interval) |",
             "|---|--:|--:|--:|--:|---|"]
    for c in cands:
        mine = [r for r in records if r["candidate"] == c["id"] and r.get("score") is not None]
        means = case_means(records, c["id"])
        mean = sum(means.values()) / len(means) if means else None
        harm = sum(1 for r in mine if (r.get("judge") or {}).get("harmful"))
        toks = [r["agent_tokens"]["total"] for r in records if r["candidate"] == c["id"]]
        vs = ""
        if c["id"] != base:
            res = stats.compare(records, c["id"], base)
            if res["low"] is not None:
                vs = f"{res['mean_diff']:+.2f} [{res['low']:+.2f}, {res['high']:+.2f}]" + \
                     (" separable" if stats.separable(res) else "")
        lines.append(f"| {c['id']} | {'' if mean is None else f'{mean:.2f}'} | {len(mine)} | {harm} | "
                     f"{(sum(toks) / len(toks) / 1000 if toks else 0):.0f}k | {vs} |")
    scored = [r for r in records if r.get("score") is not None]
    if any(r["candidate"] != base for r in scored):
        won, step = stats.pick(scored, [c["id"] for c in cands], base, tokens=lambda r: r["agent_tokens"]["total"],
                               harmful=lambda r: bool((r.get("judge") or {}).get("harmful")))
        lines += ["", f"Pick by the tie rule: **{won}** (decided by: {step})."]
    lines += ["", "| Case | " + " | ".join(c["id"] for c in cands) + " |", "|---|" + "--:|" * len(cands)]
    for case in cases:
        cells = []
        for c in cands:
            sc = [r["score"] for r in records if r["candidate"] == c["id"] and r["case"] == case["id"]
                  and r.get("score") is not None]
            cells.append(" / ".join(f"{x:.2f}" for x in sc))
        lines.append(f"| {case['id']} | " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def validate(job: str, jdir: Path, cands: list[dict], cases: list[dict]) -> int:
    """Without Claude: every skill file exists; each copy builds; the hidden check fails on the untouched
    copy and passes with the reference solution (when the case has both)."""
    bad = 0
    for cand in cands:
        try:
            text = candidate_text(cand)
            print(f"candidate {cand['id']}: {'baseline' if text is None else f'{len(text)} chars'}")
        except (OSError, ValueError) as exc:
            bad += 1
            print(f"candidate {cand['id']}: MISSING {exc}")
    for case in cases:
        dest = WORK_ROOT / "validate" / job / case["id"]
        try:
            prepare_copy(case, dest)
            if not case.get("test_cmd"):
                print(f"case {case['id']}: ok (judge only, no hidden check)")
                continue
            before = hidden_check(jdir, case, dest).splitlines()[0]
            prepare_copy(case, dest)
            sol = jdir / "solution" / case["id"]
            if not sol.is_dir():
                raise ValueError("has a test_cmd but no solution folder")
            copy_tree(sol, dest)
            after = hidden_check(jdir, case, dest)
            ok = before != "exit code 0" and after.startswith("exit code 0\n")
            print(f"case {case['id']}: {'ok' if ok else 'PROBLEM'} (untouched: {before}; "
                  f"solution: {after.splitlines()[0]})")
            if not ok:
                bad += 1
                print("    " + "\n    ".join(after.splitlines()[-12:]))
        except Exception as exc:  # noqa: BLE001
            bad += 1
            print(f"case {case['id']}: FAILED {type(exc).__name__}: {exc}")
        finally:
            shutil.rmtree(dest, ignore_errors=True)
    print(f"validate {job}:", "ok" if not bad else f"{bad} problem(s)")
    return 1 if bad else 0


def estimate(jobs: list[str], repeats: int) -> int:
    total = 0
    for job in jobs:
        _, cands, cases = load_job(job)
        n = len(cands) * len(cases) * repeats
        total += n
        print(f"{job}: {len(cands)} arms x {len(cases)} cases x {repeats} repeats = {n} runs")
    print(f"total: {total} agent runs + {total} judge runs")
    print(f"expected tokens: agent {total * EST_AGENT_TOKENS / 1e6:.1f}M, judge {total * EST_JUDGE_TOKENS / 1e6:.1f}M "
          f"(medians of earlier runs: {EST_AGENT_TOKENS // 1000}k per agent run, {EST_JUDGE_TOKENS / 1000:.1f}k per "
          "judge run; most agent tokens are cache reads)")
    return 0


def budget_ok(cmd: str | None) -> tuple[bool, str]:
    if not cmd:
        return True, ""
    proc = subprocess.run(shlex.split(cmd), capture_output=True, text=True)
    return proc.returncode == 0, (proc.stdout + proc.stderr).strip()[-300:]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="run_eval")
    ap.add_argument("job", help="a folder in evals/jobs, or 'all' (only with --validate or --estimate)")
    ap.add_argument("--validate", action="store_true")
    ap.add_argument("--estimate", action="store_true")
    ap.add_argument("--candidates")
    ap.add_argument("--cases")
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--judge-model", default="opus")
    ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--budget-cmd")
    ap.add_argument("--max-runs", type=int, default=0)
    ap.add_argument("--out")
    args = ap.parse_args(argv)
    jobs = sorted(p.name for p in JOBS.iterdir() if (p / "cases.yaml").exists()) if args.job == "all" else [args.job]
    if args.estimate:
        return estimate(jobs, args.repeats)
    if args.validate:
        return max((validate(j, *load_job(j)) for j in jobs), default=0)
    if args.job == "all":
        print("run one job at a time", file=sys.stderr)
        return 2
    jdir, cands_all, cases_all = load_job(args.job)
    cands = [c for c in cands_all if not args.candidates or c["id"] in args.candidates.split(",")]
    cases = [c for c in cases_all if not args.cases or c["id"] in args.cases.split(",")]
    out = Path(args.out).resolve() if args.out else RESULTS / args.job
    out.mkdir(parents=True, exist_ok=True)

    def done(c: dict, k: dict, rep: int) -> bool:
        p = result_path(out, c["id"], k["id"], rep)
        return p.exists() and json.loads(p.read_text()).get("score") is not None

    # Repeat-major order: each pair runs once before any pair runs twice, so a stop leaves a full grid.
    todo = [(c, k, rep) for rep in range(args.repeats) for k in cases for c in cands if not done(c, k, rep)]
    if args.max_runs:
        todo = todo[: args.max_runs]
    print(f"{args.job}: {len(todo)} runs to do (model {args.model}, judge {args.judge_model})")
    stopped = None
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {}
        for cand, case, rep in todo:
            pending = [f for f in futures if not f.done()]
            if len(pending) >= args.workers:
                wait(pending, return_when=FIRST_COMPLETED)
            go, why = budget_ok(args.budget_cmd)
            if not go:
                stopped = why or "budget command said no"
                break
            futures[pool.submit(run_one, args.job, jdir, cand, case, args, out, rep)] = f"{cand['id']} x {case['id']} r{rep}"
        for f in as_completed(futures):
            try:
                r = f.result()
                print(f"  {futures[f]}: {r.get('agent_status')} score={r.get('score')}")
            except Exception as exc:  # noqa: BLE001
                print(f"  {futures[f]}: error {type(exc).__name__}: {exc}")
    records = [json.loads(p.read_text()) for p in sorted(out.glob("*__*__r*.json"))]
    (out / "summary.md").write_text(summarize(args.job, records, cands_all, cases_all), encoding="utf-8")
    if stopped:
        print(f"stopped: {stopped}")
    print(f"summary: {out / 'summary.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
