#!/usr/bin/env python3
"""Fail if personal data is in the repo: tracked files, the whole git history, and commit author emails.

Checks:
  - home folder paths (/home/<name>, /Users/<name>, C:\\Users\\<name>)
  - email addresses, except GitHub noreply addresses and entries in scripts/privacy-allow.txt
  - Slack-style IDs (U0..., C0..., W0...)
  - private terms: one per line in the file that SPELLBOOK_PRIVATE_TERMS names, or in .private-terms
    (gitignored). Use it for names of private projects; the list itself never goes into the repo.

Usage: python3 scripts/privacy_scan.py [--no-history]
Exit code 1 if anything is found.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
ALLOW_FILE = REPO / "scripts" / "privacy-allow.txt"
SELF = "scripts/privacy_scan.py"  # this file holds the patterns as text

PATTERNS = {
    "home path": re.compile(r"(/home/[a-z][\w.-]*|/Users/[A-Za-z][\w.-]*|[A-Za-z]:\\\\?Users\\\\?[A-Za-z][\w.-]*)"),
    "email": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    "slack id": re.compile(r"\b[UCW]0[A-Z0-9]{8,10}\b"),
}
ALWAYS_OK = re.compile(r"(@users\.noreply\.github\.com|^noreply@anthropic\.com$|^noreply@github\.com$)")


def git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, text=True, check=True).stdout


def load_lines(path: Path) -> list[str]:
    if not path.is_file():
        return []
    return [ln.strip() for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.startswith("#")]


def allowed() -> set[str]:
    # Lines are "<exact text>  # reason"; only the text counts.
    return {ln.split("  #", 1)[0].strip() for ln in load_lines(ALLOW_FILE)}


def private_terms() -> list[str]:
    path = Path(os.environ.get("SPELLBOOK_PRIVATE_TERMS", REPO / ".private-terms"))
    return [t.lower() for t in load_lines(path)]


def hits_in(text: str, allow: set[str], terms: list[str]) -> list[tuple[str, str]]:
    out = []
    for kind, rx in PATTERNS.items():
        for m in rx.finditer(text):
            val = m.group(0)
            if val in allow or ALWAYS_OK.search(val):
                continue
            out.append((kind, val))
    low = text.lower()
    out += [("private term", t) for t in terms if t in low]
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="privacy_scan")
    ap.add_argument("--no-history", action="store_true", help="scan only the tracked files")
    args = ap.parse_args(argv)
    allow, terms = allowed(), private_terms()
    found: list[str] = []

    for rel in git("ls-files").splitlines():
        if rel == SELF:
            continue
        path = REPO / rel
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for kind, val in hits_in(text, allow, terms):
            found.append(f"{rel}: {kind}: {val}")

    if not args.no_history and git("rev-list", "--all").strip():
        for email in sorted(set(git("log", "--all", "--format=%ae%n%ce").split())):
            if email not in allow and not ALWAYS_OK.search(email):
                found.append(f"commit metadata: email: {email}")
        history = git("log", "--all", "-p", "--format=%n%B", "--", ".", f":(exclude){SELF}")
        for kind, val in sorted(set(hits_in(history, allow, terms))):
            found.append(f"git history: {kind}: {val}")

    for line in found:
        print(line)
    print(f"privacy scan: {len(found)} finding(s); {len(terms)} private term(s) checked")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
