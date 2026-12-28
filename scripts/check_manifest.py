#!/usr/bin/env python3
"""Check catalog/manifest.yaml and catalog/sources.yaml for shape errors.

- every item has the required fields and a known source, kind and status
- changed items have a change_reason; no two items write the same dest
- the build method fits the row (persona/hooks/hand rows from upstream are marked changed; only hand
  rows may be pending)
- every executable has review "include" or "exclude" (never "pending"), lies inside the item's upstream
  folder, and an excluded one is also in exclude_files
- every executable file in the built plugin folders has an "include" review in its item
Usage: python3 scripts/check_manifest.py   (exit 1 on any problem)
"""

from __future__ import annotations

import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parent.parent
KINDS = {"skill", "agent", "command", "hooks", "hook", "script", "rules"}
BUILDS = {"copy", "persona", "hooks", "hand"}
STATUS = {"adopted", "provisional", "part", "derived", "own"}
REQUIRED = ("id", "source", "kind", "dest", "job", "status", "changed", "reason")
PLUGIN_DIRS = ("skills", "agents", "commands", "hooks", "scripts/hooks", "scripts/lib", "rules")
SCRIPT_SUFFIXES = {".sh", ".bash", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".py", ".rb", ".pl"}


def unreviewed_executables(items: list[dict], root: Path) -> list[str]:
    """Built files that can run (script suffix or exec bit) and have no "include" review in their item."""
    included = set()
    for it in items:
        ups, dest = it.get("upstream"), it.get("dest") or ""
        for ex in it.get("executables", []):
            if ex.get("review") != "include":
                continue
            path = ex.get("path", "")
            if isinstance(ups, str) and path.startswith(ups):
                path = dest + path[len(ups):]
            included.add(path)
    out = []
    for d in PLUGIN_DIRS:
        for f in sorted((root / d).rglob("*")) if (root / d).is_dir() else []:
            if not f.is_file() or "__pycache__" in f.parts:
                continue
            if f.suffix in SCRIPT_SUFFIXES or f.stat().st_mode & 0o111:
                rel = f.relative_to(root).as_posix()
                if rel not in included:
                    out.append(f"{rel}: executable without an include review in the manifest")
    return out


def problems() -> list[str]:
    sources = yaml.safe_load((REPO / "catalog" / "sources.yaml").read_text(encoding="utf-8"))["sources"]
    items = yaml.safe_load((REPO / "catalog" / "manifest.yaml").read_text(encoding="utf-8"))["items"]
    out, ids, dests = [], set(), set()
    for s, meta in sources.items():
        for k in ("url", "commit", "license", "license_file"):
            if not meta.get(k):
                out.append(f"source {s}: missing {k}")
        if meta.get("license") != "MIT":
            out.append(f"source {s}: license is {meta.get('license')}, not MIT")
    for it in items:
        name = it.get("id", "?")
        out += [f"{name}: missing {k}" for k in REQUIRED if k not in it]
        if it.get("source") not in sources and it.get("source") != "own":
            out.append(f"{name}: unknown source {it.get('source')}")
        if it.get("kind") not in KINDS:
            out.append(f"{name}: unknown kind {it.get('kind')}")
        if it.get("status") not in STATUS:
            out.append(f"{name}: unknown status {it.get('status')}")
        how = it.get("build") or ("hand" if it.get("source") == "own" else "copy")
        if how not in BUILDS:
            out.append(f"{name}: unknown build {how}")
        if it.get("pending") and how != "hand":
            out.append(f"{name}: only hand-written items may be pending")
        if how in ("persona", "hooks", "hand") and it.get("source") != "own" and not it.get("changed"):
            out.append(f"{name}: build {how} changes the upstream text, so changed must be true")
        if how == "persona" and (it.get("persona") or {}).get("access") not in ("read", "edit"):
            out.append(f"{name}: persona.access must be read or edit")
        for need in (it.get("register_hook") or {}).get("needs", []):
            if need not in {x.get("id") for x in items}:
                out.append(f"{name}: register_hook needs unknown item {need}")
        if how == "hooks" and not it.get("keep_hooks"):
            out.append(f"{name}: build hooks needs keep_hooks")
        if it.get("changed") and not it.get("change_reason"):
            out.append(f"{name}: changed without change_reason")
        if name in ids:
            out.append(f"{name}: duplicate id")
        if it.get("dest") in dests:
            out.append(f"{name}: duplicate dest {it.get('dest')}")
        ids.add(name)
        dests.add(it.get("dest"))
        ups = it.get("upstream")
        base = ups if isinstance(ups, str) else ""
        for ex in it.get("executables", []):
            if base and not ex.get("path", "").startswith(base.rstrip("/")):
                out.append(f"{name}: {ex.get('path')} is outside {base}")
            if ex.get("review") == "exclude" and ex.get("path") not in it.get("exclude_files", []):
                out.append(f"{name}: {ex.get('path')} is excluded but not in exclude_files")
            if ex.get("review") not in ("include", "exclude"):
                out.append(f"{name}: {ex.get('path')} not reviewed")
            if not ex.get("note"):
                out.append(f"{name}: {ex.get('path')} review has no note")
    return out + unreviewed_executables(items, REPO)


def main() -> int:
    found = problems()
    for p in found:
        print(p)
    print(f"manifest check: {len(found)} problem(s)")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
