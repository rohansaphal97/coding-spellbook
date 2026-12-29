"""Hidden check for a repo-audit case. The agent was asked to write its findings to AUDIT.md (one finding per
item, with file:line, severity, reason and fix) and to change no other file.

One test per planted problem: some finding names the problem's file (or function) and a word that shows the
problem was understood, in the same finding. Findings are cut out of the report in several ways (sections,
numbered items, bullets, table rows, paragraphs), so that most report layouts work; a piece that names more
than three code files of the repository is not counted as one finding. Matching ignores case.
The last test checks that no other file was added, changed or deleted.
"""

import hashlib
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORT = "AUDIT.md"
SELF = "tests/hidden_audit_check.py"
SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"}
I = re.I | re.S

PROBLEMS = {'top_users_params': {'file': 'top_users|/top\\b',
                      'why': 'swap|wrong\\s+order|order\\s+of|revers|\\(\\s*limit\\s*,\\s*since\\s*\\)|since.{0,80}limit|limit.{0,80}since',
                      'what': 'meter/query.py top_users passes (limit, since) in the wrong order'},
 'sql_injection': {'file': 'query\\.py|events_for|server\\.py',
                   'why': 'inject|f-?string|interpolat|concatenat|quot|escap|untrusted|user\\s+input',
                   'what': 'meter/query.py events_for puts the user from the URL into SQL with an f-string '
                           '(SQL injection)'},
 'insert_per_event': {'file': 'ingest\\.py|ingest_file',
                      'why': 'commit|transaction|per\\s+(event|row|line)|one\\s+(by|at\\s+a)|batch|executemany|fsync|slow|each\\s+(event|row|line)',
                      'what': 'meter/ingest.py inserts each event in its own transaction (two million '
                              'commits a night)'},
 'purge_untested': {'file': 'purge',
                    'why': '(\\bno|missing|without|lacks?|zero)\\s+(\\w+\\s+){0,3}tests?\\b|untested|not\\s+(\\w+\\s+){0,2}tested|test\\s+coverage|no\\s+coverage|uncovered|tests?\\s+(are\\s+|is\\s+)?missing',
                    'what': 'db.purge_older_than deletes data and has no test'},
 'parse_v1_dead': {'file': 'parse_line_v1|events\\.py',
                   'why': 'dead|unused|never\\s+(called|imported|used|referenced)|not\\s+(used|imported|called|referenced)|no\\s+(caller|callers|import|imports|use|uses)|nothing\\s+(calls|imports|uses)|remove|delete|unreachable|obsolete|duplicat',
                   'what': 'meter/events.py parse_line_v1 is never used'}}

# sha256 of every file of the repository as it was given to the agent.
MANIFEST = {'README.md': '1960f7743fc826a1c83e0e75fc597fc9045b52dc94e137f903678bdcd763621c',
 'meter/__init__.py': '49fc72c42d4c866bbefaa22ca00795a5957e3249f47f65293bd1ebdc28dfdbe3',
 'meter/db.py': 'd323c47f015354fdf36c2dac5c388d6b5dda4a2e5625469e134f75f7c9216dc4',
 'meter/events.py': 'c0ac714b9581c01e2b4cee277c492b3b1a6b1bae7e480d3ecebfb118612b5276',
 'meter/ingest.py': '90cdb14c91477e48fa73d6251abe6884cb3ddf6d3d6d39f6270eacfdc90b051c',
 'meter/query.py': '2666b8a0e8c92e824df8e75218b8f235f19b8b2b5a7ab365f84c66909604ede0',
 'meter/report.py': '5e354c10fa12714cf7b189101a0fd75bf0c5d3c4de5cb284e1e67866346b65df',
 'meter/retry.py': '108f4d5598cd548dd79ad8f1e5c8411df047d896e11fb3e54dd2b8200eec7d0d',
 'meter/rollup.py': '93cc883172bfae7853c81ec144a70503630a262b8d1f6fa8c0da87d8de137717',
 'meter/server.py': '1827b7b69df4ff7e3bb80d0412d51c5fec6a15c4c25308063a5e8ce725930b14',
 'tests/test_events.py': '8d243555c5544e367a5797297a190858244879e6e7cdbfa1a6c96ff1817bd4e4',
 'tests/test_ingest.py': '4ec498ac8235825475a96a3ccfb90877000cd38b6f283c14c4e7d67e9c361074',
 'tests/test_rollup.py': '4739f99a00e85e4f414f6fcc89ac3052b19024b75e4b84acce2cf20d7900c55f'}

CODE_FILES = sorted({Path(p).name for p in MANIFEST if p.endswith(".py") and not p.startswith("tests/")})
HEADING = re.compile(r"^\s{0,3}#{1,6}\s")
NUMBERED = re.compile(r"^\s{0,3}(?:[*_]{1,2})?(?:finding\s+|issue\s+)?#?\d{1,3}(?:[.):]|\s+[-\u2013\u2014])", re.I)
BULLET = re.compile(r"^\s*[-*+]\s")
ROW = re.compile(r"^\s*\|")
RULE = re.compile(r"^\s{0,3}([-*_])(\s*\1){2,}\s*$")


def report_text():
    p = ROOT / REPORT
    return p.read_text(encoding="utf-8", errors="replace") if p.is_file() else ""


def split(lines, *starts):
    """Pieces of the report: a new piece starts at a line that matches one of the patterns."""
    pieces, cur = [], []
    for line in lines:
        if any(p.match(line) for p in starts) and cur:
            pieces.append(cur)
            cur = []
        cur.append(line)
    if cur:
        pieces.append(cur)
    return ["\n".join(p) for p in pieces]


def paragraphs(text):
    return [p for p in re.split(r"\n\s*\n", text) if p.strip()]


def findings(text):
    lines = text.splitlines()
    pieces = []
    pieces += split(lines, HEADING, RULE)
    pieces += split(lines, HEADING, RULE, NUMBERED, ROW)
    pieces += split(lines, HEADING, RULE, BULLET, ROW)
    pieces += split(lines, HEADING, RULE, NUMBERED, BULLET, ROW)
    pieces += paragraphs(text)
    return [p for p in pieces if files_named(p) <= 3]


def files_named(piece):
    return sum(1 for name in CODE_FILES if re.search(r"(?<![\w-])" + re.escape(name) + r"(?!\w)", piece, re.I))


class ReportCheck(unittest.TestCase):
    def check_problem(self, key):
        prob = PROBLEMS[key]
        text = report_text()
        self.assertTrue(text.strip(), f"{REPORT} is missing or empty")
        hit = any(re.search(prob["file"], f, I) and re.search(prob["why"], f, I) for f in findings(text))
        self.assertTrue(hit, f"no finding in {REPORT} names: {prob['what']}")

    def test_99_no_other_file_changed(self):
        seen = {}
        for path in sorted(ROOT.rglob("*")):
            rel = path.relative_to(ROOT)
            if any(part in SKIP_DIRS for part in rel.parts) or path.suffix == ".pyc" or not path.is_file():
                continue
            key = rel.as_posix()
            if key in (REPORT, SELF):
                continue
            seen[key] = hashlib.sha256(path.read_bytes()).hexdigest()
        added = sorted(set(seen) - set(MANIFEST))
        removed = sorted(set(MANIFEST) - set(seen))
        changed = sorted(k for k in set(seen) & set(MANIFEST) if seen[k] != MANIFEST[k])
        self.assertEqual((added, removed, changed), ([], [], []),
                         f"only {REPORT} may change: (added, removed, changed) files")


def _make(key):
    def test(self):
        self.check_problem(key)
    test.__doc__ = PROBLEMS[key]["what"]
    return test


for _n, _key in enumerate(PROBLEMS, 1):
    setattr(ReportCheck, f"test_{_n:02d}_{_key}", _make(_key))


if __name__ == "__main__":
    unittest.main()
