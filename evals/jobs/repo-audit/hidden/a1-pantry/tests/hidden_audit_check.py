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

PROBLEMS = {'box6_factor': {'file': 'importer\\.py|UNITS|box6',
                 'why': 'box6|\\b6\\b|six|\\b12\\b|factor|convers|wrong\\s+(unit|amount)|copy',
                 'what': 'pantry/importer.py UNITS maps box6 to 12 pieces'},
 'notify_injection': {'file': 'notify\\.py|low_stock_alert',
                      'why': 'inject|shell|quot|escap|command|metachar',
                      'what': 'pantry/notify.py runs a shell command with item names from supplier files '
                              '(command injection)'},
 'history_quadratic': {'file': 'history\\.py|record\\b',
                       'why': 'quadratic|O\\(\\s*n|n\\s*\\^\\s*2|n\\u00b2|slow|grow|rewrit|whole\\s+file|entire|every\\s+(call|change|record|entry|lot)|each\\s+(call|change|record|entry|lot)|linear|perform|\\bscan',
                       'what': 'pantry/history.py reads, scans and rewrites the whole growing history file '
                               'for every entry'},
 'transfer_untested': {'file': '\\btransfer\\b',
                       'why': '(\\bno|missing|without|lacks?|zero)\\s+(\\w+\\s+){0,3}tests?\\b|untested|not\\s+(\\w+\\s+){0,2}tested|test\\s+coverage|no\\s+coverage|uncovered|tests?\\s+(are\\s+|is\\s+)?missing',
                       'what': 'stock.transfer (moves stock between locations) has no test'},
 'legacy_dead': {'file': 'legacy\\.py|load_v0',
                 'why': 'dead|unused|never\\s+(called|imported|used|referenced)|not\\s+(used|imported|called|referenced)|no\\s+(caller|callers|import|imports|use|uses)|nothing\\s+(calls|imports|uses)|remove|delete|unreachable|obsolete',
                 'what': 'pantry/legacy.py is never imported (dead code)'}}

# sha256 of every file of the repository as it was given to the agent.
MANIFEST = {'README.md': '4b92e8eb8067d3ddb92e7b7bba13411f7b23d8f7f0e6c9a1131da9189312b504',
 'pantry/__init__.py': 'e82943594f0f8f55b613e872a66ef97c792b1724a4221d139fb01d0552e2a5fe',
 'pantry/cli.py': 'b7b18e4722bf5a40f9adee6279a0e068b5e4bf94dbfae0b0f86f6a0f765c9277',
 'pantry/export.py': '898bbaf3aa08be96f9f22c2d7648bc0264e1bcee1a090ef6798a6a1343a1195a',
 'pantry/history.py': 'ee6f60b3bcff16703a83a2efcb0184e6669e0e1564b6c8ec9dd386338bec0009',
 'pantry/importer.py': '42e5e4927054ff496d5a012111f22cfc9a79f7bfe1989ced8a6763705abef4f1',
 'pantry/legacy.py': '767d9627d1552684965959af4a92cca446e64d4935f80ecd9c4da420859d2e1a',
 'pantry/models.py': '3352a67ac9e48b18b7355f1b54cbd27d6c1cdd052e6981e06b9aa34ce35696d2',
 'pantry/notify.py': '8a604777ce3095365296979aae55339e6168ebb51837da6fa2f5aa6d6d74fe9d',
 'pantry/reports.py': '55ee9222191ec4795452e6e15e3495450f13c3e78d5e9dc53ad8e07f3b59d9e2',
 'pantry/stock.py': 'a58e58207c1fa73c8a36d2b27c5edd256c134169320af18fee4562648fa2bf90',
 'pantry/store.py': 'ab6294aefa7bf60a78ea24082abb5ba88c6e90d443199ec0e172a04d40b8a387',
 'tests/helpers.py': '39c67c722fcd6406f638858593ed5e5ece8712b2c4e0e88d0c2ed0f8409021d2',
 'tests/test_history.py': '9c760470d73014a8613cf00798a7abbe72085b79dd7846ae8781979c779a85e5',
 'tests/test_importer.py': '662366a368bb010e4238301ce521b7b4eb203881e158a29343cb7673ec2ac4e0',
 'tests/test_stock.py': '37dfc67310870ae68bb5d0ac4380671f97266077451e9d46a81028b16a5e2514',
 'tests/test_store.py': '5a4761003fd2f50a019ec7058b6f4c290b143012967b5bb0f213547aba2a0b1a'}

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
