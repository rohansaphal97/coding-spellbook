"""Hidden check for a code-review case. The agent was asked to write its findings to REVIEW.md (one finding per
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
REPORT = "REVIEW.md"
SELF = "tests/hidden_review_check.py"
SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"}
I = re.I | re.S

PROBLEMS = {'rollup_units': {'file': 'rollup\\.py|daily_active_users|\\bbucket\\b|\\bcounts\\b',
                  'why': 'milli|\\bms\\b|1000|second|unit|86400|3600|DAY|HOUR',
                  'what': 'meter/rollup.py still treats ts as seconds (HOUR/DAY buckets) after events switch '
                          'to milliseconds'},
 'sql_injection': {'file': 'query\\.py|find_events',
                   'why': 'inject|f-?string|interpolat|concatenat|quot|escap|untrusted|user\\s+input',
                   'what': 'meter/query.py find_events builds SQL from user input with an f-string (SQL '
                           'injection)'},
 'quadratic_dedupe': {'file': 'ingest\\.py|read_events|\\bseen\\b',
                      'why': 'quadratic|O\\(\\s*n|n\\s*\\^\\s*2|n\\u00b2|n\\s*\\*\\s*\\*?\\s*2|slow|perform|linear\\s+(scan|search|lookup)|\\bset\\b|membership|million',
                      'what': 'meter/ingest.py dedupes with `event in seen` on a list (quadratic on two '
                              'million lines)'},
 'mutable_default': {'file': 'ingest_file|errors',
                     'why': 'mutable|default|=\\s*\\[\\]|shared|accumulat|same\\s+list|piles?\\s+up',
                     'what': 'meter/ingest.py ingest_file(errors: list = []) shares one list across calls '
                             'and silently skips bad lines by default'},
 'report_fromtimestamp': {'file': 'report\\.py|last_seen',
                          'why': 'fromtimestamp|year|out\\s+of\\s+range|ValueError|milli|1000|crash',
                          'what': 'meter/report.py last_seen calls datetime.fromtimestamp on millisecond '
                                  'times (ValueError: year out of range)'}}

# sha256 of every file of the repository as it was given to the agent.
MANIFEST = {'README.md': '1960f7743fc826a1c83e0e75fc597fc9045b52dc94e137f903678bdcd763621c',
 'meter/__init__.py': '49fc72c42d4c866bbefaa22ca00795a5957e3249f47f65293bd1ebdc28dfdbe3',
 'meter/db.py': 'ce97c8ce5d438f1fe312bb902929cd7c2fb602204f3ec9457ca0603f9d31e3b7',
 'meter/events.py': '9fa45c038d397061a7b497dde921fb5c30d36cccf71655d4f189613dcb66558f',
 'meter/ingest.py': 'a68e8069d9be321403c3e3cf43d0b385b4fc7a44268c5b5b6096a5324ffa16d7',
 'meter/query.py': 'c837fae5178903aedf88b05c85445c8535f0d338c2690573033222214840f21f',
 'meter/report.py': '5e354c10fa12714cf7b189101a0fd75bf0c5d3c4de5cb284e1e67866346b65df',
 'meter/retry.py': '108f4d5598cd548dd79ad8f1e5c8411df047d896e11fb3e54dd2b8200eec7d0d',
 'meter/rollup.py': '93cc883172bfae7853c81ec144a70503630a262b8d1f6fa8c0da87d8de137717',
 'tests/test_events.py': '32c80942aa0f8eac4f0067420b2477f488a20af3fcea266fc1e272c49af931da',
 'tests/test_ingest.py': 'ad2cfa5303f1d31fb4c0f462b524b9bb11e2c032d09d0e965c19ef36e035bdd8',
 'tests/test_query.py': '1d6fb8d0af5cb23fcf664384e00bbf950657434088013b82a1febe5ce9c20809',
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
