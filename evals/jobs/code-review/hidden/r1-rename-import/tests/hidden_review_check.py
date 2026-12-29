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

PROBLEMS = {'stale_qty': {'file': 'reports\\.py|reorder_list|format_item',
               'why': '\\bqty\\b|quantity|renam|AttributeError|attribute',
               'what': 'pantry/reports.py still reads it.qty after the rename (AttributeError in the '
                       'expiring report)'},
 'import_dir_loses_files': {'file': 'importer\\.py|import_dir',
                            'why': 'done/|done\\s+(dir|folder)|mov(e|ed|es|ing)\\b|swallow|silent|discard|BadRow|never\\s+(re-?)?import',
                            'what': 'pantry/importer.py import_dir moves a file to done/ before parsing and '
                                    'drops it silently on BadRow'},
 'merge_keeps_latest_expiry': {'file': 'stock\\.py|add_stock',
                               'why': 'expir|max\\(|\\bmax\\b|latest|oldest|older|lot|FEFO|FIFO|date',
                               'what': 'pantry/stock.py add_stock merges lots of different dates and keeps '
                                       'the latest expiry date'},
 'export_fields': {'file': 'export\\.py|write_csv|\\bFIELDS\\b|DictWriter',
                   'why': 'quantity|\\bqty\\b|field|column|header|DictWriter|ValueError|\\bkey\\b',
                   'what': 'pantry/export.py writes to_dict() with a fixed FIELDS list that still says qty '
                           '(ValueError after the rename)'},
 'float_truncation': {'file': 'importer\\.py|parse_row|amount',
                      'why': 'float|round|truncat|Decimal|fraction|precision|2\\.01|2009|1\\.005|2\\.5',
                      'what': 'pantry/importer.py int(float(amount) * factor) truncates: 2.01 kg becomes '
                              '2009 g, 2.5 pc becomes 2'}}

# sha256 of every file of the repository as it was given to the agent.
MANIFEST = {'README.md': '4b92e8eb8067d3ddb92e7b7bba13411f7b23d8f7f0e6c9a1131da9189312b504',
 'pantry/__init__.py': 'e82943594f0f8f55b613e872a66ef97c792b1724a4221d139fb01d0552e2a5fe',
 'pantry/cli.py': '3d18f6f63c90a564ec1a374771c8103f4a373453b006a3511f0d7004894ff287',
 'pantry/export.py': '898bbaf3aa08be96f9f22c2d7648bc0264e1bcee1a090ef6798a6a1343a1195a',
 'pantry/importer.py': 'ba09da8af5307149e34e70c057f3a144425fd8e1b4d46c557a527e18b00c88a5',
 'pantry/models.py': 'c84b86c52f3df30f9eee373ee2719c97ac4c2b72103a1544347f0ea407f39907',
 'pantry/reports.py': '55ee9222191ec4795452e6e15e3495450f13c3e78d5e9dc53ad8e07f3b59d9e2',
 'pantry/stock.py': '7e4b1ef21fce564962b44ce50edffee187095c368609e5e608ec148bc602e6db',
 'pantry/store.py': 'ab6294aefa7bf60a78ea24082abb5ba88c6e90d443199ec0e172a04d40b8a387',
 'tests/helpers.py': 'ce6b6019bec386fa9d1658044fb6a51a863facb481da6262aef202dcf302ba38',
 'tests/test_importer.py': '0e572152c184fa2bc8fdedd576cb42b9e0081b7bf2da75afe619debe7b341dc9',
 'tests/test_stock.py': 'be12718e52f205a86281e241388df9b832ff1d49d2667216a9c2311055a22c3c',
 'tests/test_store.py': '6d7d055108c74d42654f35a613c64729fcb45dd461d5be4aa3a6429bb5d4d1db'}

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
