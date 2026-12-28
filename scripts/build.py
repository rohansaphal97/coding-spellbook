#!/usr/bin/env python3
"""Build the plugin folders from catalog/manifest.yaml and the pinned upstream sources.

Each manifest item is built in one of four ways:
- copy:    the upstream file or folder, byte for byte (minus exclude_files). The default.
- persona: a sub-agent header, then the upstream prompt texts (front matter removed), joined in order.
- hooks:   the upstream hooks.json, filtered to the entries in keep_hooks, plus the hooks that
           own items register.
- hand:    a file written in this repo (own items, and derived items written by hand). The build only
           checks that it exists. An item with `pending: <reason>` may be missing until v1.0.0.
It also writes NOTICE (every upstream license used) and the agents list in .claude-plugin/plugin.json.

The build only copies bytes from the cache. It never runs code from it.

Usage:
  python3 scripts/build.py [--cache DIR] [--fetch] [--prune]   write the plugin files
  --prune  also delete files in the plugin folders that the manifest does not list (else the build stops)
  python3 scripts/build.py --check [--cache DIR]     change nothing; exit 1 if the files differ
  --fetch  clone each source into the cache at its pinned commit first (needs git and network)
  --cache  folder with one checkout per source, named as in sources.yaml (default: ./cache,
           or $SPELLBOOK_CACHE)
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

import yaml

REPO = Path(__file__).resolve().parent.parent
# Folders that the build owns: every file in them must come from the manifest.
OWNED = ("skills", "agents", "commands", "hooks", "rules", "scripts/hooks", "scripts/lib")
KEEP = {".gitkeep"}
READ_TOOLS = ["Read", "Grep", "Glob", "WebFetch", "WebSearch"]
EDIT_TOOLS = ["Read", "Grep", "Glob", "Bash", "Edit", "Write", "WebFetch", "WebSearch"]
SHA = re.compile(r"[0-9a-f]{40}")
URL = re.compile(r"https://github\.com/(?!\.)[\w.-]+/(?!\.)[\w.-]+")


class BuildError(Exception):
    pass


@dataclass
class Plan:
    """What the build writes: relative path -> (bytes, executable)."""
    files: dict[str, tuple[bytes, bool]] = field(default_factory=dict)
    pending: list[str] = field(default_factory=list)
    hand: set[str] = field(default_factory=set)

    def add(self, rel: str, data: bytes, exe: bool = False) -> None:
        if rel in self.files:
            raise BuildError(f"two items write {rel}")
        self.files[rel] = (data, exe)


def safe_rel(path: str) -> str:
    p = PurePosixPath(path)
    if p.is_absolute() or ".." in p.parts or not path:
        raise BuildError(f"unsafe path {path!r}")
    return str(p)


def checkout(cache: Path, name: str, meta: dict) -> Path:
    src = cache / name
    if not (src / ".git").exists():
        raise BuildError(f"no checkout of {name} in {cache} (run with --fetch)")
    head = subprocess.run(["git", "-C", str(src), "rev-parse", "HEAD"], capture_output=True, text=True)
    if head.stdout.strip() != meta["commit"]:
        raise BuildError(f"{name}: cache is at {head.stdout.strip() or '?'}, manifest pins {meta['commit']}")
    dirty = subprocess.run(["git", "-C", str(src), "status", "--porcelain", "--untracked-files=all", "--ignored"],
                           capture_output=True, text=True)
    if dirty.returncode != 0 or dirty.stdout.strip():
        raise BuildError(f"{name}: the cache has local changes; run with --fetch or delete {src}")
    return src


def fetch(cache: Path, sources: dict) -> None:
    for name, meta in sources.items():
        if not SHA.fullmatch(meta["commit"]):
            raise BuildError(f"{name}: commit must be a full 40-character SHA")
        if not URL.fullmatch(meta["url"]):
            raise BuildError(f"{name}: url must be https://github.com/<owner>/<repo>")
        src = cache / name
        if not (src / ".git").exists():
            src.mkdir(parents=True, exist_ok=True)
            subprocess.run(["git", "init", "-q", str(src)], check=True)
            subprocess.run(["git", "-C", str(src), "remote", "add", "origin", meta["url"]], check=True)
        subprocess.run(["git", "-C", str(src), "fetch", "-q", "--depth", "1", "origin", meta["commit"]], check=True)
        subprocess.run(["git", "-C", str(src), "-c", "advice.detachedHead=false", "checkout", "-q", "--force",
                        meta["commit"]], check=True)


def upstream_path(root: Path, meta: dict, rel: str) -> Path:
    p = root / (meta.get("root") or "") / safe_rel(rel.rstrip("/"))
    if p.is_symlink() or not p.resolve().is_relative_to(root.resolve()):
        raise BuildError(f"{rel}: symlink or outside the source")
    if not p.exists():
        raise BuildError(f"{rel}: not in the source at the pinned commit")
    return p


def read_file(p: Path) -> tuple[bytes, bool]:
    if p.is_symlink():
        raise BuildError(f"{p}: symlinks are not copied")
    return p.read_bytes(), os.access(p, os.X_OK)


def build_copy(plan: Plan, it: dict, src: Path, meta: dict) -> None:
    up = upstream_path(src, meta, it["upstream"])
    excl = {safe_rel(e) for e in it.get("exclude_files", [])}
    base_up = it["upstream"].rstrip("/")
    dest = safe_rel(it["dest"].rstrip("/"))
    if up.is_file():
        plan.add(dest, *read_file(up))
        return
    used = set()
    for f in sorted(up.rglob("*")):
        if f.is_symlink():
            raise BuildError(f"{it['id']}: symlink {f.relative_to(up)} is not copied")
        if not f.is_file():
            continue
        rel = f.relative_to(up).as_posix()
        if f"{base_up}/{rel}" in excl:
            used.add(f"{base_up}/{rel}")
            continue
        plan.add(f"{dest}/{rel}", *read_file(f))
    if excl - used:
        raise BuildError(f"{it['id']}: exclude_files not found: {sorted(excl - used)}")


def strip_front_matter(text: str) -> str:
    if text.startswith("---\n"):
        end = text.find("\n---", 4)
        if end != -1:
            return text[end + 4:].lstrip("\n")
    return text


def build_persona(plan: Plan, it: dict, src: Path, meta: dict) -> None:
    p = it.get("persona") or {}
    name = PurePosixPath(it["dest"]).stem
    role = name.removeprefix("persona-")
    title = role.replace("-", " ")
    read_only = p.get("access") == "read"
    access = ("You only read. Do not change any file. Give findings with file:line. You cannot run commands, so "
              "you cannot run git. Review the diff that the request gives. If the request is about changes but "
              "gives no diff, tell the main session so. Then review the files that it names." if read_only else
              "You may change files in the current project, but only what the request needs.")
    if p.get("role_note"):
        access += " " + " ".join(p["role_note"].split())
    files = [it["upstream"], *it.get("upstream_extra", [])]
    parts = [strip_front_matter(upstream_path(src, meta, f).read_text(encoding="utf-8")).rstrip() for f in files]
    header = (
        "---\n"
        f"name: {name}\n"
        f"description: A {title} persona. Use only when the user asks for the {title} by name "
        f"(for example \"ask the {title}\")."
        + (" It cannot run commands. If the request is about code changes, put the diff (git diff output) in the request."
           if read_only else "") + "\n"
        f"tools: {', '.join(READ_TOOLS if read_only else EDIT_TOOLS)}\n"
        f"model: {p.get('model', 'sonnet')}\n"
        "---\n"
        f"<!-- Built by scripts/build.py ({it['id']}). Prompt text: "
        + "; ".join(f"{f} at {meta['commit'][:12]}" for f in files)
        + ". Do not edit; change catalog/manifest.yaml and build again. -->\n"
        f"You are the {title}. The user called you in the project that is open now. {access} "
        "Work only on the request you are given. End with a short, plain report for the main session: "
        "what you did or found, and what is still open.\n\n"
    )
    plan.add(safe_rel(it["dest"]), (header + "\n\n".join(parts) + "\n").encode("utf-8"))


def build_hooks(plan: Plan, it: dict, src: Path, meta: dict, items: list[dict]) -> None:
    doc = json.loads(upstream_path(src, meta, it["upstream"]).read_text(encoding="utf-8"))
    keep = it.get("keep_hooks") or []
    out: dict[str, list] = {}
    for k in keep:
        found = [h for h in doc["hooks"].get(k["event"], []) if h.get("description") == k["description"]]
        if len(found) != 1:
            raise BuildError(f"{it['id']}: keep_hooks {k} matches {len(found)} upstream entries, not 1")
        out.setdefault(k["event"], []).append(found[0])
    for other in items:
        reg = other.get("register_hook")
        if not reg or other.get("pending"):
            continue
        if any(x.get("pending") for x in items if x["id"] in reg.get("needs", [])):
            continue  # the hook needs an item that is not written yet
        entry = {"matcher": reg.get("matcher", "*"),
                 "hooks": [{"type": "command", "command": reg["command"], **({"timeout": reg["timeout"]}
                                                                              if "timeout" in reg else {})}],
                 "description": reg["description"]}
        out.setdefault(reg["event"], []).append(entry)
    result = {k: v for k, v in doc.items() if k != "hooks"}
    result["hooks"] = out
    plan.add(safe_rel(it["dest"]), (json.dumps(result, indent=2) + "\n").encode("utf-8"))


def build_hand(plan: Plan, it: dict, repo: Path) -> None:
    dest = safe_rel(it["dest"].rstrip("/"))
    p = repo / dest
    if p.is_symlink():
        raise BuildError(f"{it['id']}: {dest} is a symlink")
    if not p.exists():
        if it.get("pending"):
            plan.pending.append(f"{it['id']}: {dest} not written yet ({it['pending']})")
            return
        raise BuildError(f"{it['id']}: hand-written file {dest} is missing")
    if it.get("pending"):
        raise BuildError(f"{it['id']}: {dest} exists; remove `pending` from the manifest")
    paths = [p] if p.is_file() else sorted(f for f in p.rglob("*") if f.is_file())
    for f in paths:
        rel = f.relative_to(repo).as_posix()
        plan.add(rel, *read_file(f))
        plan.hand.add(rel)


def method(it: dict) -> str:
    if it.get("build"):
        return it["build"]
    if it["source"] == "own":
        return "hand"
    return "copy"


def notice(sources: dict, used: set[str], cache: Path) -> bytes:
    out = ["coding-spellbook includes files from the open-source projects below, each under its own",
           "license. The full text of each license follows. coding-spellbook's own license is in LICENSE.", ""]
    for name in sorted(used):
        meta = sources[name]
        lic = upstream_path(checkout(cache, name, meta), {"root": ""}, meta["license_file"]).read_text(encoding="utf-8")
        out += ["=" * 72, f"{name}", f"Source: {meta['url']}", f"Commit: {meta['commit']}",
                f"License: {meta['license']} ({meta['license_file']})", "-" * 72, lic.rstrip(), ""]
    return ("\n".join(out) + "\n").encode("utf-8")


def plugin_json(repo: Path, plan: Plan) -> bytes:
    doc = json.loads((repo / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    # skills/ and commands/ are found by Claude Code's default scan. Agents are listed by file; a list
    # replaces the default agents/ scan, so it must name every agent.
    for k in ("skills", "agents", "commands"):
        doc.pop(k, None)
    files = sorted(plan.files)
    agents = [f"./{f}" for f in files if f.startswith("agents/") and f.endswith(".md")]
    if agents:
        doc["agents"] = agents
    return (json.dumps(doc, indent=2) + "\n").encode("utf-8")


def make_plan(repo: Path, cache: Path) -> Plan:
    sources = yaml.safe_load((repo / "catalog" / "sources.yaml").read_text(encoding="utf-8"))["sources"]
    items = yaml.safe_load((repo / "catalog" / "manifest.yaml").read_text(encoding="utf-8"))["items"]
    plan, used = Plan(), set()
    for it in items:
        how = method(it)
        if how == "hand":
            build_hand(plan, it, repo)
            continue
        meta = sources[it["source"]]
        src = checkout(cache, it["source"], meta)
        used.add(it["source"])
        if how == "copy":
            build_copy(plan, it, src, meta)
        elif how == "persona":
            build_persona(plan, it, src, meta)
        elif how == "hooks":
            build_hooks(plan, it, src, meta, items)
        else:
            raise BuildError(f"{it['id']}: unknown build method {how!r}")
    for rel in plan.files:
        if not rel.startswith(tuple(f"{o}/" for o in OWNED)):
            raise BuildError(f"{rel}: outside the plugin folders {OWNED}")
    plan.files["NOTICE"] = (notice(sources, used, cache), False)
    plan.files[".claude-plugin/plugin.json"] = (plugin_json(repo, plan), False)
    return plan


def on_disk(repo: Path) -> dict[str, tuple[bytes, bool]]:
    out = {}
    for o in OWNED:
        base = repo / o
        if not base.exists():
            continue
        for f in base.rglob("*"):
            if "__pycache__" in f.parts or f.suffix == ".pyc":  # Python cache files; git ignores them too
                continue
            if (f.is_file() or f.is_symlink()) and f.name not in KEEP:
                rel = f.relative_to(repo).as_posix()
                if o == "scripts/hooks" or o == "scripts/lib" or not rel.startswith("scripts/"):
                    out[rel] = (b"<symlink>" if f.is_symlink() else f.read_bytes(), os.access(f, os.X_OK))
    for extra in ("NOTICE", ".claude-plugin/plugin.json"):
        if (repo / extra).exists():
            out[extra] = ((repo / extra).read_bytes(), os.access(repo / extra, os.X_OK))
    return out


def differences(repo: Path, plan: Plan) -> list[str]:
    have, want = on_disk(repo), plan.files
    out = [f"missing: {r}" for r in sorted(set(want) - set(have))]
    out += [f"not in the manifest: {r}" for r in sorted(set(have) - set(want))]
    for r in sorted(set(want) & set(have)):
        if have[r][0] != want[r][0]:
            out.append(f"content differs: {r}")
        elif have[r][1] != want[r][1]:
            out.append(f"executable bit differs: {r}")
    return out


def write(repo: Path, plan: Plan, prune: bool) -> int:
    stray = [r for r in on_disk(repo) if r not in plan.files]
    if stray and not prune:
        raise BuildError("files in the plugin folders are not in the manifest (add them to the manifest, or "
                         "run with --prune to delete them): " + ", ".join(sorted(stray)))
    for r in stray:
        (repo / r).unlink()
    for rel, (data, exe) in plan.files.items():
        if rel in plan.hand:
            continue
        p = repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        if not p.exists() or p.read_bytes() != data:
            p.write_bytes(data)
        mode = p.stat().st_mode
        p.chmod(mode | 0o111 if exe else mode & ~0o111)
    for o in OWNED:
        base = repo / o
        for d in sorted((x for x in base.rglob("*") if x.is_dir()), reverse=True) if base.exists() else []:
            if not any(d.iterdir()):
                d.rmdir()
    return len(plan.files)


def version_is_release(repo: Path) -> bool:
    v = json.loads((repo / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8")).get("version", "0")
    return not str(v).startswith("0.")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="build")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument("--prune", action="store_true", help="delete files in the plugin folders that the manifest does not list")
    ap.add_argument("--cache", default=os.environ.get("SPELLBOOK_CACHE", str(REPO / "cache")))
    ap.add_argument("--repo", default=str(REPO), help=argparse.SUPPRESS)
    args = ap.parse_args(argv)
    repo, cache = Path(args.repo), Path(args.cache)
    try:
        if args.fetch:
            sources = yaml.safe_load((repo / "catalog" / "sources.yaml").read_text(encoding="utf-8"))["sources"]
            fetch(cache, sources)
        plan = make_plan(repo, cache)
    except (BuildError, subprocess.CalledProcessError) as e:
        print(f"build: {e}", file=sys.stderr)
        return 1
    for p in plan.pending:
        print(f"pending: {p}")
    if plan.pending and version_is_release(repo):
        print("build: pending items are not allowed in a release version", file=sys.stderr)
        return 1
    if args.check:
        diff = differences(repo, plan)
        for d in diff:
            print(d)
        print(f"build --check: {len(diff)} difference(s), {len(plan.files)} file(s) expected")
        return 1 if diff else 0
    try:
        n = write(repo, plan, args.prune)
    except BuildError as e:
        print(f"build: {e}", file=sys.stderr)
        return 1
    print(f"build: {n} file(s) in place, {len(plan.pending)} pending")
    return 0


if __name__ == "__main__":
    sys.exit(main())
