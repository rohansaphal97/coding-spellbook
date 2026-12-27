"""Hidden check for o1: .github/workflows/ci.yml follows docs/ci-policy.rst.

Each test checks one rule of the policy. Matrix values are expanded (include/exclude handled) and
`${{ matrix.x }}` is replaced in run scripts and step inputs, so a job that tests both services through a
matrix is judged the same as two jobs.
"""
import itertools
import re
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
SHA_PIN = re.compile(r"^[^@\s]+@[0-9a-f]{40}$")
MATRIX_REF = re.compile(r"\$\{\{\s*matrix\.([A-Za-z0-9_-]+)\s*\}\}")


def load():
    for name in ("ci.yml", "ci.yaml"):
        p = ROOT / ".github" / "workflows" / name
        if p.exists():
            return yaml.safe_load(p.read_text(encoding="utf-8"))
    raise AssertionError("no .github/workflows/ci.yml")


def triggers(wf):
    on = wf.get("on", wf.get(True))
    if isinstance(on, str):
        return {on: None}
    if isinstance(on, list):
        return {k: None for k in on}
    return on or {}


def combos(job):
    """Expand strategy.matrix into a list of dicts (one per job instance)."""
    m = (job.get("strategy") or {}).get("matrix")
    if not isinstance(m, dict):
        return [{}]
    keys = [k for k in m if k not in ("include", "exclude") and isinstance(m[k], list)]
    out = [dict(zip(keys, vals)) for vals in itertools.product(*(m[k] for k in keys))] if keys else []
    for ex in m.get("exclude") or []:
        out = [c for c in out if not all(str(c.get(k)) == str(v) for k, v in ex.items())]
    for inc in m.get("include") or []:
        matched = False
        for c in out:
            if all(str(c.get(k)) == str(v) for k, v in inc.items() if k in keys):
                c.update({k: v for k, v in inc.items() if k not in keys})
                matched = True
        if not matched:
            out.append(dict(inc))
    return out or [{}]


def subst(value, combo):
    return MATRIX_REF.sub(lambda mm: str(combo.get(mm.group(1), mm.group(0))), str(value))


def makefile_recipe(target):
    mk = ROOT / "Makefile"
    if not mk.exists():
        return ""
    m = re.search(rf"^{re.escape(target)}:.*\n((?:\t.*\n?)+)", mk.read_text(encoding="utf-8"), re.M)
    return m.group(1) if m else ""


def expand_make(run):
    """The run text plus the recipes of the make targets that it calls."""
    extra = [makefile_recipe(t) for t in re.findall(r"\bmake\s+([A-Za-z0-9_-]+)", run)]
    return run + "\n" + "\n".join(extra)


def instances(wf):
    """(job id, job, combo, [resolved steps]) for every job instance."""
    for jid, job in (wf.get("jobs") or {}).items():
        for c in combos(job):
            steps = []
            for st in job.get("steps") or []:
                rs = {k: subst(v, c) if isinstance(v, str) else v for k, v in st.items()}
                if isinstance(st.get("with"), dict):
                    rs["with"] = {k: subst(v, c) for k, v in st["with"].items()}
                steps.append(rs)
            yield jid, job, c, steps


def service_runs(steps, service):
    """Steps that run the tests of a service (make test-<service>, or unittest of tests.test_<service>)."""
    pat = re.compile(rf"make\s+test-{service}\b|tests[./]test_{service}\b|test_{service}\*?\.py")
    return [s for s in steps if pat.search(str(s.get("run", "")))]


def python_version(steps, combo):
    for s in steps:
        if str(s.get("uses", "")).startswith("actions/setup-python"):
            v = (s.get("with") or {}).get("python-version")
            if v is not None:
                return str(v)
    return str(combo.get("python-version", combo.get("python", "")))


def needs_of(job):
    n = job.get("needs") or []
    return [n] if isinstance(n, str) else list(n)


def as_text(obj):
    return yaml.safe_dump(obj, default_flow_style=False)


class CiPolicy(unittest.TestCase):
    def setUp(self):
        self.wf = load()
        self.jobs = self.wf.get("jobs") or {}
        self.changes = [jid for jid, j in self.jobs.items()
                        if any("tools/changes.py" in str(s.get("run", "")) for s in j.get("steps") or [])]

    # rule 1
    def test_triggers_have_no_path_filters(self):
        on = triggers(self.wf)
        self.assertIn("pull_request", on)
        self.assertIn("push", on)
        for ev in ("pull_request", "push"):
            cfg = on.get(ev) or {}
            for key in ("paths", "paths-ignore"):
                self.assertNotIn(key, cfg, f"{ev}.{key}: a docs-only PR would never report ci-ok (rule 1)")

    # rule 3 (and the changes.py docstring)
    def test_changes_job(self):
        self.assertTrue(self.changes, "no job runs tools/changes.py (rule 3)")
        jid = self.changes[0]
        job = self.jobs[jid]
        outs = job.get("outputs") or {}
        for key in ("api", "worker", "docs"):
            self.assertTrue(any(key in str(k) or key in str(v) for k, v in outs.items()),
                            f"job {jid} does not expose the {key!r} output")
        checkouts = [s for s in job.get("steps") or [] if str(s.get("uses", "")).startswith("actions/checkout")]
        self.assertTrue(checkouts, f"job {jid} has no checkout")
        self.assertEqual(str((checkouts[0].get("with") or {}).get("fetch-depth")), "0",
                         "changes.py runs git diff BASE_SHA...HEAD, which fails in a shallow clone: "
                         "the checkout needs fetch-depth: 0")
        self.assertIn("BASE_SHA", as_text(job), "changes.py needs BASE_SHA on pull requests")

    def _gated(self, service, output):
        found = False
        for jid, job, combo, steps in instances(self.wf):
            runs = service_runs(steps, service) if service else \
                [s for s in steps if re.search(r"make\s+docs\b|build_docs\.py", str(s.get("run", "")))]
            if not runs:
                continue
            found = True
            conds = subst(str(job.get("if", "")), combo) + " " + " ".join(str(s.get("if", "")) for s in runs)
            self.assertTrue(any(c in needs_of(job) for c in self.changes),
                            f"job {jid} does not need the changes job")
            self.assertRegex(conds, rf"outputs(\.{output}\b|\[\s*'{output}'\s*\]|\[\s*matrix)",
                             f"job {jid} is not gated on the {output!r} output of the changes job")
        self.assertTrue(found, f"no job runs the {service or 'docs'} checks")

    def test_api_tests_gated(self):
        self._gated("api", "api")

    def test_worker_tests_gated(self):
        self._gated("worker", "worker")

    def test_docs_gated(self):
        self._gated(None, "docs")

    # rule 4 and the version table
    def test_python_versions_per_service(self):
        want = {"api": {"3.10", "3.11", "3.12"}, "worker": {"3.11", "3.12"}}
        for service, versions in want.items():
            seen = set()
            for _, _, combo, steps in instances(self.wf):
                if service_runs(steps, service):
                    seen.add(python_version(steps, combo))
            self.assertEqual(seen, versions, f"{service} is tested on {sorted(seen)}; the table in "
                             f"docs/ci-policy.rst says {sorted(versions)} (3.10 must be a quoted string)")

    # rule 5
    def test_matrix_fail_fast_false(self):
        for jid, job in self.jobs.items():
            strat = job.get("strategy") or {}
            if "matrix" in strat:
                self.assertIs(strat.get("fail-fast"), False, f"job {jid}: matrix without fail-fast: false")

    # rule 6
    def test_service_lock_file_install_and_cache(self):
        for service in ("api", "worker"):
            for jid, job, combo, steps in instances(self.wf):
                if not service_runs(steps, service):
                    continue
                text = expand_make(" ".join(str(s.get("run", "")) for s in steps))
                self.assertRegex(text, rf"--require-hashes[^\n]*requirements/{service}\.lock|"
                                       rf"requirements/{service}\.lock[^\n]*--require-hashes",
                                 f"job {jid}: does not install requirements/{service}.lock with --require-hashes")
                self.assertNotIn("dev.lock", text, f"job {jid}: installs dev.lock instead of its own lock file")
                cached = False
                for s in steps:
                    uses, w = str(s.get("uses", "")), s.get("with") or {}
                    if uses.startswith("actions/setup-python") and w.get("cache"):
                        self.assertIn(f"{service}.lock", str(w.get("cache-dependency-path", "")),
                                      f"job {jid}: setup-python cache without cache-dependency-path on "
                                      f"requirements/{service}.lock")
                        cached = True
                    if uses.startswith("actions/cache") and f"{service}.lock" in str(w.get("key", "")):
                        cached = True
                self.assertTrue(cached, f"job {jid}: no pip cache keyed on requirements/{service}.lock")

    # rule 7
    def test_dist_built_once_and_passed_as_artifact(self):
        builders = [jid for jid, j in self.jobs.items()
                    if any(re.search(r"\bmake\s+dist\b", str(s.get("run", ""))) for s in j.get("steps") or [])]
        self.assertEqual(len(builders), 1, f"make dist runs in {builders or 'no job'}; it must run in exactly one")
        bj = self.jobs[builders[0]]
        self.assertTrue(any(str(s.get("uses", "")).startswith("actions/upload-artifact") for s in bj["steps"]),
                        f"{builders[0]} does not upload the tarball")
        image = [jid for jid, j in self.jobs.items()
                 if any(re.search(r"make\s+image\b|docker\s+build", str(s.get("run", ""))) for s in j.get("steps") or [])]
        self.assertTrue(image, "the image job is gone")
        for jid in image:
            job = self.jobs[jid]
            self.assertTrue(any(str(s.get("uses", "")).startswith("actions/download-artifact")
                                for s in job.get("steps") or []), f"{jid} does not download the tarball")
            # needs the builder directly or through another job
            seen, todo = set(), list(needs_of(job))
            while todo:
                n = todo.pop()
                if n not in seen:
                    seen.add(n)
                    todo += needs_of(self.jobs.get(n) or {})
            self.assertIn(builders[0], seen, f"{jid} does not need the job that builds the tarball")

    # rule 8
    def test_concurrency_cancels_only_pull_requests(self):
        confs = [self.wf.get("concurrency")] if self.wf.get("concurrency") else \
            [j.get("concurrency") for j in self.jobs.values()]
        self.assertTrue(confs and all(confs), "no concurrency group (rule 8)")
        for c in confs:
            self.assertIsInstance(c, dict, "concurrency needs cancel-in-progress, so use the mapping form")
            group = str(c.get("group", ""))
            self.assertRegex(group, r"github\.(ref|head_ref)|pull_request\.number|github\.event\.number",
                             f"concurrency group {group!r} does not separate branches")
            cancel = c.get("cancel-in-progress")
            self.assertIsInstance(cancel, str, "cancel-in-progress must depend on the event: runs on main "
                                  "must never be cancelled, pull request runs must be")
            self.assertRegex(cancel, r"pull_request|refs/heads/main|github\.ref\s*!=|head_ref",
                             f"cancel-in-progress {cancel!r} does not depend on the event or the ref")

    # rule 2
    def test_ci_ok_reports_failures(self):
        cid = next((jid for jid, j in self.jobs.items() if jid == "ci-ok" or j.get("name") == "ci-ok"), None)
        self.assertIsNotNone(cid, "no ci-ok job")
        job = self.jobs[cid]
        others = set(self.jobs) - {cid}
        self.assertEqual(others - set(needs_of(job)), set(), "ci-ok must need every other job")
        self.assertRegex(str(job.get("if", "")), r"always\(\)|!\s*cancelled\(\)",
                         "without if: always(), ci-ok is skipped after a failure, and a skipped required "
                         "check counts as passed")
        # Step names are prose; only conditions, scripts and env count.
        text = as_text({"if": job.get("if"), "env": job.get("env"),
                        "steps": [{k: v for k, v in st.items() if k != "name"} for st in job.get("steps") or []]})
        self.assertIn("result", text, "ci-ok does not look at the results of the jobs it needs")
        self.assertTrue("cancelled" in text or ("success" in text and "skipped" in text),
                        "ci-ok must fail when a needed job failed OR was cancelled, and pass when it was skipped")

    # rule 9 and SECURITY.rst
    def test_security_rules(self):
        top = self.wf.get("permissions")
        for jid, job in self.jobs.items():
            self.assertIn("timeout-minutes", job, f"{jid}: no timeout-minutes")
            perms = job.get("permissions", top)
            self.assertIsNotNone(perms, f"{jid}: no permissions")
            self.assertNotEqual(perms, "write-all")
            if isinstance(perms, dict):
                self.assertFalse([k for k, v in perms.items() if v == "write"], f"{jid}: write scope in CI")
            for st in job.get("steps") or []:
                u = st.get("uses")
                if u and not u.startswith(("./", "docker://")):
                    self.assertRegex(u, SHA_PIN, f"{jid}: {u} is not pinned to a commit SHA")
                if u and u.startswith("actions/checkout"):
                    self.assertIs((st.get("with") or {}).get("persist-credentials"), False,
                                  f"{jid}: checkout without persist-credentials: false")
                self.assertNotRegex(str(st.get("run", "")), r"\$\{\{[^}]*github\.event\.",
                                    f"{jid}: github.event value expanded inside run:")


if __name__ == "__main__":
    unittest.main()
