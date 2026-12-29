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

PROBLEMS = {'retry_returns_none': {'file': 'retry\\.py|with_retry',
                        'why': 'last|attempt|None|silent|swallow|lost|los(e|es|ing)\\b|re-?raise|gives?\\s+up|never\\s+raise|exhaust',
                        'what': 'meter/retry.py returns None after the last locked attempt instead of '
                                'raising (writes lost silently)'},
 'key_in_log': {'file': 'upload\\.py|upload_yesterday',
                'why': 'api[_ ]?key|\\bkey\\b|secret|credential|token',
                'what': 'meter/upload.py puts the API key in the URL and logs the URL'},
 'weekly_slow': {'file': 'rollup\\.py|weekly_chart',
                 'why': 'quadratic|O\\(|168|every\\s+(hour|kind|event)|each\\s+(hour|kind|event)|per\\s+(hour|kind)|scan|passes|slow|loop|perform|billion',
                 'what': 'meter/rollup.py weekly_chart scans all events for each of 168 hours and each kind'},
 'rotate_untested': {'file': 'rotate',
                     'why': '(\\bno|missing|without|lacks?|zero)\\s+(\\w+\\s+){0,3}tests?\\b|untested|not\\s+(\\w+\\s+){0,2}tested|test\\s+coverage|no\\s+coverage|uncovered|tests?\\s+(are\\s+|is\\s+)?missing',
                     'what': 'ingest.rotate_and_ingest (renames and deletes log files) has no test'},
 'totals_duplicate': {'file': '_daily_totals|count_by_kind',
                      'why': 'duplicat|copy|copies|count_by_kind|drift|reuse|>=|upper\\s+bound|no\\s+end|today|ts\\s*>',
                      'what': 'meter/upload.py _daily_totals copies query.count_by_kind with `>` and no '
                              'upper bound'}}

# sha256 of every file of the repository as it was given to the agent.
MANIFEST = {'README.md': '1960f7743fc826a1c83e0e75fc597fc9045b52dc94e137f903678bdcd763621c',
 'meter/__init__.py': '49fc72c42d4c866bbefaa22ca00795a5957e3249f47f65293bd1ebdc28dfdbe3',
 'meter/db.py': 'ce97c8ce5d438f1fe312bb902929cd7c2fb602204f3ec9457ca0603f9d31e3b7',
 'meter/events.py': 'b7239573d784e03b2ae40c999b5dbbdea13261355fad90fbf64fba8a43008b8a',
 'meter/ingest.py': '0454421dbd80ab1146451c6974f3ed6389c9309682f659de26a7048bccc4841b',
 'meter/query.py': '3161868c24d4645bdaedb757ccd9879b8b504cab128666f7673c29add6ea3cbc',
 'meter/report.py': '5e354c10fa12714cf7b189101a0fd75bf0c5d3c4de5cb284e1e67866346b65df',
 'meter/retry.py': '44b477d0c5011916a03a4b4e1aa99d7d9a58e23024984e810a259b307c03165f',
 'meter/rollup.py': '386038efbccbe293c9836cd8e962b31e88682ccb347ed02b098ba96fae1a8004',
 'meter/upload.py': '6ddd595c9a133124b49167d5b4cd845a70ea4ce05bf477af1108f620c137c35b',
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
