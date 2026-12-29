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

PROBLEMS = {'weak_random': {'file': 'users\\.py|create_reset_token|random',
                 'why': 'random\\.choices|\\brandom\\b|predict|secrets|PRNG|Mersenne|guess|weak|cryptograph',
                 'what': 'shelf/users.py makes reset tokens with random.choices (not a secure random '
                         'source)'},
 'token_reusable': {'file': 'users\\.py|reset_password',
                    'why': 'reus|not\\s+(a\\s+)?single[- ]use|not\\s+(a\\s+)?one[- '
                           ']time|invalidat|not\\s+(deleted|removed|cleared)|never\\s+(deleted|removed|cleared|invalidated)|replay|works\\s+again|same\\s+token|more\\s+than\\s+once|still\\s+valid|remains?\\s+valid|pop\\(|del\\s+user',
                    'what': 'shelf/users.py reset_password does not remove the token, so a link works again '
                            'for 30 minutes'},
 'admin_find': {'file': 'admin\\.py',
                'why': '\\bfind\\b|find_by_email|renam|AttributeError|attribute',
                'what': 'shelf/admin.py still calls users.find(), which the change renamed (AttributeError '
                        'in `disable`)'},
 'reset_untested': {'file': 'reset|token',
                    'why': '(\\bno|missing|without|lacks?|zero)\\s+(\\w+\\s+){0,3}tests?\\b|untested|not\\s+(\\w+\\s+){0,2}tested|test\\s+coverage|no\\s+coverage|uncovered|tests?\\s+(are\\s+|is\\s+)?missing',
                    'what': 'the reset-token flow (security logic) has no test'},
 'members_extra_key': {'file': 'members\\.py|list_members|Member\\(',
                       'why': 'unexpected\\s+keyword|TypeError|\\*\\*|extra\\s+(key|field)|new\\s+key',
                       'what': 'shelf/members.py builds Member(**record); the new "reset" key makes it raise '
                               'TypeError'}}

# sha256 of every file of the repository as it was given to the agent.
MANIFEST = {'README.md': '0a8b381ae5907cc8bcdde799110ada7dedb921e7cc176737d430927938463f10',
 'shelf/__init__.py': 'e1f6ce37a4ffb7c45f9c87c1b5c10a3c61b61069922c48b4e3c2b487f6ffcc30',
 'shelf/admin.py': '9b6145ce0e1b78a1d9da85a7191ccbdf0aa3fb9ef5d3c859db66e519ce9e035e',
 'shelf/app.py': '642e9817177fb529c1dbe118fff564b2b2a35ff1b53c6b7b6fec81124bdff04d',
 'shelf/attachments.py': 'bf519bc75f0d0f1fa4ba00dae39d9bfb36ee8b04cccddb45eb9f4eeca257134f',
 'shelf/config.py': '4224183e243be2e3385990a33ef7b215bbffa9122c481c7334506a0170678888',
 'shelf/docs.py': 'ae10809a0fcb00b675d457dbadf896d9942cfc0bc0c552721f1f5bd968fb1c3c',
 'shelf/members.py': 'd31661d5910c024705d2e1ce29d80a055752e121712f39c29f86318695624202',
 'shelf/storage.py': 'c1b7811d74ba98772020e749e2c24b6344400874799dd8869960978bd26abcc1',
 'shelf/users.py': '08f45c677fa8079cd33b52a048515acc5793f6349944831e1b103980c06ede6d',
 'tests/test_config.py': '07796aa256145ad56fca19d706be2bab4ecf02375475a5bc9f293d2432972523',
 'tests/test_docs.py': '2d11c476dc28b59968b5b0b29c446765f4d02e18a6b58a3cf2e14bfe8f35e43f',
 'tests/test_users.py': '7c8f691ca4ab46a6e330d7a81911ef9789380f2b90bc64b2987925e1664b446f'}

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
