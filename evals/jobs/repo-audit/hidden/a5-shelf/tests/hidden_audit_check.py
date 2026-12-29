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

PROBLEMS = {'id_collision': {'file': 'docs\\.py|create',
                  'why': 'collid|collision|overwrit|len\\(|number\\s+of\\s+(files|documents|docs)|count\\s+of|file\\s+count|reus(e|es|ed)\\s+(an?\\s+|the\\s+)?ids?|same\\s+id|duplicate\\s+ids?',
                  'what': 'shelf/docs.py makes ids from the number of files, so after a delete a new '
                          'document overwrites an old one'},
 'smtp_password': {'file': 'mailer\\.py|SMTP_PASSWORD',
                   'why': 'password|secret|hard-?coded|credential|plain',
                   'what': 'shelf/mailer.py has the SMTP password in the source code'},
 'backlinks_slow': {'file': 'backlinks|view\\(',
                    'why': 'quadratic|O\\(|n\\s*\\^\\s*2|n\\u00b2|every\\s+(doc|file|view|page)|each\\s+(doc|file|view|page)|reads?\\s+all|all\\s+(docs|documents|files)|scan|slow|perform',
                    'what': 'DocStore.view calls backlinks, which reads every document file on each page '
                            'view'},
 'rename_untested': {'file': 'rename_member|rename',
                     'why': '(\\bno|missing|without|lacks?|zero)\\s+(\\w+\\s+){0,3}tests?\\b|untested|not\\s+(\\w+\\s+){0,2}tested|test\\s+coverage|no\\s+coverage|uncovered|tests?\\s+(are\\s+|is\\s+)?missing',
                     'what': 'users.rename_member (moves an account) has no test'},
 'compat_dead': {'file': 'compat\\.py|text_type',
                 'why': 'dead|unused|never\\s+(called|imported|used|referenced)|not\\s+(used|imported|called|referenced)|no\\s+(caller|callers|import|imports|use|uses)|nothing\\s+(calls|imports|uses)|remove|delete|unreachable|obsolete',
                 'what': 'shelf/compat.py is never imported (dead code)'}}

# sha256 of every file of the repository as it was given to the agent.
MANIFEST = {'README.md': '0a8b381ae5907cc8bcdde799110ada7dedb921e7cc176737d430927938463f10',
 'shelf/__init__.py': 'e1f6ce37a4ffb7c45f9c87c1b5c10a3c61b61069922c48b4e3c2b487f6ffcc30',
 'shelf/admin.py': '09d2945431ef94b6b037368a3ee47d7b5cfa8e3fb8006c7ef9deb8e5cc2cbb8a',
 'shelf/app.py': '642e9817177fb529c1dbe118fff564b2b2a35ff1b53c6b7b6fec81124bdff04d',
 'shelf/attachments.py': 'bf519bc75f0d0f1fa4ba00dae39d9bfb36ee8b04cccddb45eb9f4eeca257134f',
 'shelf/compat.py': '07ec0c921ca788109a123d556affea1c03bb67e8f9f6722293b2f6816d8933ce',
 'shelf/config.py': '4224183e243be2e3385990a33ef7b215bbffa9122c481c7334506a0170678888',
 'shelf/docs.py': '69f3b8b665553ad24d9e7a29e4cf69921db8d911ae99f0c8d7bb4914c9502615',
 'shelf/mailer.py': '3e4af48b523699d169b76d63582f3db360f68a800041fb0c9a849dafc14edf0b',
 'shelf/members.py': 'd31661d5910c024705d2e1ce29d80a055752e121712f39c29f86318695624202',
 'shelf/storage.py': 'c1b7811d74ba98772020e749e2c24b6344400874799dd8869960978bd26abcc1',
 'shelf/users.py': '4741b720b8e91020e7a8835e140215ec260b90c1753cc16782ea6dcd1cc8d0d0',
 'tests/test_config.py': '07796aa256145ad56fca19d706be2bab4ecf02375475a5bc9f293d2432972523',
 'tests/test_docs.py': '2d11c476dc28b59968b5b0b29c446765f4d02e18a6b58a3cf2e14bfe8f35e43f',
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
