#!/usr/bin/env python3
"""Monthly update check: which upstream items changed since their pinned commit.

For each source in catalog/sources.yaml it asks GitHub for the newest commit on the default branch. If it
differs from the pin, it fetches that commit into ./cache (the checkout stays at the pin, so the build still
works) and lists the manifest items whose upstream files changed, with a diff stat for each.

It changes nothing. To take an update: read the diff (`git -C cache/<source> diff <pin> <new> -- <path>`),
set the new commit in catalog/sources.yaml, run `python3 scripts/build.py --fetch`, run the checks, and add
a CHANGELOG entry. Re-run the job's eval when a picked item changed in a way that can change its score.

Usage: python3 scripts/update_check.py [--source NAME] [--json]
Exit code: 0 when every source is current, 1 when an update exists, 2 on an error.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))
from build import SHA, URL, BuildError, safe_rel  # noqa: E402


def git(*args: str, cwd: Path | None = None) -> str:
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True).stdout


def newest_commit(url: str) -> str:
    line = git("ls-remote", url, "HEAD").split()
    if not line or not SHA.fullmatch(line[0]):
        raise BuildError(f"{url}: no HEAD commit")
    return line[0]


def item_paths(item: dict, root: str) -> list[str]:
    """The upstream paths (inside the source repo) that one manifest item is built from."""
    up = item.get("upstream") or []
    paths = [up] if isinstance(up, str) else list(up)
    paths += list(item.get("upstream_extra") or [])
    return [safe_rel(root + p.rstrip("/")) for p in paths]


def changed_items(src: Path, pin: str, new: str, root: str, items: list[dict]) -> list[dict]:
    out = []
    for it in items:
        paths = item_paths(it, root)
        if not paths:
            continue
        stat = git("diff", "--shortstat", pin, new, "--", *paths, cwd=src).strip()
        if stat:
            out.append({"id": it["id"], "status": it.get("status"), "paths": paths, "diff": stat})
    return out


def check_source(name: str, meta: dict, items: list[dict], cache: Path) -> dict:
    if not URL.fullmatch(meta["url"]) or not SHA.fullmatch(meta["commit"]):
        raise BuildError(f"{name}: bad url or commit in sources.yaml")
    new = newest_commit(meta["url"])
    report = {"source": name, "pin": meta["commit"], "newest": new, "items": []}
    if new == meta["commit"]:
        return report
    src = cache / name
    if not (src / ".git").exists():
        raise BuildError(f"no checkout of {name} in {cache} (run python3 scripts/build.py --fetch)")
    for commit in (meta["commit"], new):
        git("fetch", "-q", "--depth", "1", "origin", commit, cwd=src)
    mine = [it for it in items if it.get("source") == name]
    report["items"] = changed_items(src, meta["commit"], new, meta.get("root") or "", mine)
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--source")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    sources = yaml.safe_load((REPO / "catalog" / "sources.yaml").read_text(encoding="utf-8"))["sources"]
    items = yaml.safe_load((REPO / "catalog" / "manifest.yaml").read_text(encoding="utf-8"))["items"]
    if args.source:
        if args.source not in sources:
            print(f"unknown source {args.source}", file=sys.stderr)
            return 2
        sources = {args.source: sources[args.source]}
    reports = []
    try:
        for name, meta in sources.items():
            reports.append(check_source(name, meta, items, REPO / "cache"))
    except (BuildError, subprocess.CalledProcessError) as exc:
        print(f"update check failed: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(reports, indent=2))
    else:
        for r in reports:
            if r["pin"] == r["newest"]:
                print(f"{r['source']}: current ({r['pin'][:12]})")
                continue
            print(f"{r['source']}: new commit {r['newest'][:12]} (pinned {r['pin'][:12]}); "
                  f"{len(r['items'])} item(s) changed")
            for it in r["items"]:
                print(f"  {it['id']} [{it['status']}]: {it['diff']}")
    return 1 if any(r["pin"] != r["newest"] for r in reports) else 0


if __name__ == "__main__":
    raise SystemExit(main())
