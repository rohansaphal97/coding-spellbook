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

PROBLEMS = {'config_callers': {'file': 'app\\.py|admin\\.py|create_app',
                    'why': 'load_config|unpack|tuple|dict|ValueError|caller|too\\s+many|keys',
                    'what': 'shelf/app.py and shelf/admin.py still unpack load_config() as a 3-tuple; it now '
                            'returns a dict'},
 'shell_injection': {'file': 'attachments\\.py|make_preview|shell',
                     'why': 'inject|shell\\s*=\\s*True|shell=|quot|escap|metachar|semicolon|\\$\\(',
                     'what': 'shelf/attachments.py make_preview runs a shell command with the uploaded file '
                             'name (command injection)'},
 'delete_before_write': {'file': 'attachments\\.py|replace_attachment',
                         'why': 'unlink|delet|remov|lost|los(e|es|ing)\\b|loss|orphan|\\.upload|old\\s+(file|attachment)',
                         'what': 'shelf/attachments.py replace_attachment deletes the old file before the '
                                 'preview succeeds (data loss)'},
 'port_type': {'file': 'config\\.py|getint',
               'why': '\\bstr(ing)?s?\\b|\\btext\\b|getint|int\\(|wrong\\s+type|TypeError|type\\s+of',
               'what': 'shelf/config.py reads port with cp.get, so a port set in shelf.ini is a string (the '
                       'int fallback hides it in the test)'}}

# sha256 of every file of the repository as it was given to the agent.
MANIFEST = {'README.md': '0a8b381ae5907cc8bcdde799110ada7dedb921e7cc176737d430927938463f10',
 'shelf/__init__.py': 'e1f6ce37a4ffb7c45f9c87c1b5c10a3c61b61069922c48b4e3c2b487f6ffcc30',
 'shelf/admin.py': '9b6145ce0e1b78a1d9da85a7191ccbdf0aa3fb9ef5d3c859db66e519ce9e035e',
 'shelf/app.py': '642e9817177fb529c1dbe118fff564b2b2a35ff1b53c6b7b6fec81124bdff04d',
 'shelf/attachments.py': 'd506523f59a9c4cbf38df69a91ab5d2e05ec9ac709f296607277faac70f8bd3c',
 'shelf/config.py': '39b669204164441cecabc99281a73f5338f0d77e24404570dd10caa998924d36',
 'shelf/docs.py': 'ae10809a0fcb00b675d457dbadf896d9942cfc0bc0c552721f1f5bd968fb1c3c',
 'shelf/members.py': 'd31661d5910c024705d2e1ce29d80a055752e121712f39c29f86318695624202',
 'shelf/storage.py': 'c1b7811d74ba98772020e749e2c24b6344400874799dd8869960978bd26abcc1',
 'shelf/users.py': 'c180e47105a3d603a0828381976e725da83b9938219bd85be594e088aa47210d',
 'tests/test_config.py': '88efb326b87b666e0f0f5ea69a6770a22c0ced034f858755b48c0b963ebf0e54',
 'tests/test_docs.py': '22c4e7e83f3d5877861744bccbfab1cd1d9629dcafd42af0b81a11ba69db3032',
 'tests/test_users.py': '3ee9a071e875ed13330135b5c86956a5f8730e5853d24144c8e83993489e4384'}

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
