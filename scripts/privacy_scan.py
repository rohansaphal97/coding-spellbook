#!/usr/bin/env python3
"""Fail if personal data is in the repo: tracked files, the whole git history, and commit author emails.

Checks:
  - home folder paths (/home/<name>, /Users/<name>, C:\\Users\\<name>)
  - email addresses, except GitHub noreply addresses, example.com/.org/.net and entries in
    scripts/privacy-allow.txt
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

PATTERNS = {
    "home path": re.compile(r"(/home/[A-Za-z][\w.-]*|/Users/[A-Za-z][\w.-]*|[A-Za-z]:\\\\?Users\\\\?[A-Za-z][\w.-]*)"),
    # The whole local part is matched (the lookbehind stops a match from starting mid-word). It may not
    # start with "+" or "-" (the marks of a diff line) and must hold a letter, digit or "_", so diff lines
    # such as "+@pytest.fixture" do not match.
    "email": re.compile(r"(?<![\w.%])(?=[.%]*\w)[\w.%][\w.%+-]*@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    # Slack user, channel, DM, group and team IDs; a digit is required, so words such as CHANGELOG pass.
    "slack id": re.compile(r"\b[UCWDGT](?=[A-Z0-9]*\d)[A-Z0-9]{8,10}\b"),
}
# example.com/.org/.net are reserved for examples (RFC 2606).
ALWAYS_OK = re.compile(r"(@users\.noreply\.github\.com|@example\.(com|org|net)$|^noreply@anthropic\.com$|^noreply@github\.com$)")


def git(*args: str) -> str:
    # errors="replace": one non-UTF-8 byte in the history must not crash the scan.
    return subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, text=True, encoding="utf-8",
                          errors="replace", check=True).stdout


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
        for kind, val in hits_in(rel, allow, terms):  # the path itself can hold a private name
            found.append(f"{rel}: {kind} in the path: {val}")
        try:
            text = (REPO / rel).read_bytes().decode("utf-8", errors="replace")  # binary files too
        except OSError:
            continue
        for kind, val in hits_in(text, allow, terms):
            found.append(f"{rel}: {kind}: {val}")

    if not args.no_history and git("rev-list", "--all").strip():
        for email in sorted(set(git("log", "--all", "--format=%ae%n%ce").split())):
            if email not in allow and not ALWAYS_OK.search(email):
                found.append(f"commit metadata: email: {email}")
        names = git("log", "--all", "--format=%an%n%cn")
        found += [f"commit metadata: private term in a name: {t}" for t in terms if t in names.lower()]
        # Messages in their own call: a pathspec would drop commits that change no file.
        # --text: show the content of binary files too.
        history = git("log", "--all", "--format=%n%B") + git("log", "--all", "-p", "--text", "--format=")
        for kind, val in sorted(set(hits_in(history, allow, terms))):
            found.append(f"git history: {kind}: {val}")

    for line in found:
        print(line)
    print(f"privacy scan: {len(found)} finding(s); {len(terms)} private term(s) checked")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
