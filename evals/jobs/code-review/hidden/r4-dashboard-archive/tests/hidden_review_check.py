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

PROBLEMS = {'between_end_inclusive': {'file': 'rollup\\.py|hourly_series',
                           'why': 'BETWEEN|inclusive|boundar|IndexError|index|out\\s+of\\s+range|off[- ]by[- '
                                  ']one|exactly|end\\b|<=|half-open',
                           'what': 'meter/rollup.py hourly_series uses BETWEEN (end included): an event at '
                                   'exactly `end` gives index `hours` and an IndexError'}}

# sha256 of every file of the repository as it was given to the agent.
MANIFEST = {'README.md': '1960f7743fc826a1c83e0e75fc597fc9045b52dc94e137f903678bdcd763621c',
 'meter/__init__.py': '49fc72c42d4c866bbefaa22ca00795a5957e3249f47f65293bd1ebdc28dfdbe3',
 'meter/cli.py': '611ad9f317d1ff51f35cb1de70f682f6ff870de081825554b962fd931d215b98',
 'meter/db.py': 'e3634c11ed9266a955a500c502928255d3e33329915de6e996b19fabe85eee8b',
 'meter/events.py': 'b7239573d784e03b2ae40c999b5dbbdea13261355fad90fbf64fba8a43008b8a',
 'meter/ingest.py': '26e8e259d995d9daff8dd7848a70621f950b99213f1d6037a6781402327b195e',
 'meter/query.py': '3161868c24d4645bdaedb757ccd9879b8b504cab128666f7673c29add6ea3cbc',
 'meter/report.py': '5e354c10fa12714cf7b189101a0fd75bf0c5d3c4de5cb284e1e67866346b65df',
 'meter/retry.py': '108f4d5598cd548dd79ad8f1e5c8411df047d896e11fb3e54dd2b8200eec7d0d',
 'meter/rollup.py': 'b0c7398f131d6a18883e9ba46d900e84b6c0170f221e29f5dc37292d4244259c',
 'tests/test_dashboard.py': '95477a6f0abbbdf50794004d399b19d361de69f64994ac36f5faab8cb4fca757',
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
