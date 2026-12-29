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

PROBLEMS = {'search_any': {'file': '\\bsearch\\b',
                'why': '\\bany\\b|all\\(|every\\s+word|each\\s+word|one\\s+of\\s+the\\s+words|only\\s+one\\s+word|some\\s+word',
                'what': 'shelf/docs.py search uses any() but must match every word'},
 'get_attachment_traversal': {'file': 'attachments\\.py|get_attachment',
                              'why': 'travers|\\.\\./|outside|escape|arbitrary|any\\s+file|safe_name|attachment_path|sanitiz',
                              'what': 'shelf/attachments.py get_attachment skips safe_name (path traversal)'},
 'duplicates_quadratic': {'file': 'duplicat|same\\s+title',
                          'why': 'quadratic|O\\(|n\\s*\\^\\s*2|n\\u00b2|pair|nested|reads?\\s+(each|every)|re-?read|million|slow|perform',
                          'what': 'DocStore.duplicates compares every pair and reads both files inside the '
                                  'inner loop'},
 'merge_untested': {'file': '\\bmerge\\b',
                    'why': '(\\bno|missing|without|lacks?|zero)\\s+(\\w+\\s+){0,3}tests?\\b|untested|not\\s+(\\w+\\s+){0,2}tested|test\\s+coverage|no\\s+coverage|uncovered|tests?\\s+(are\\s+|is\\s+)?missing',
                    'what': 'DocStore.merge (moves attachments, deletes a document) has no test'},
 'admin_hash_copy': {'file': 'admin\\.py|_hash',
                     'why': "copy|copies|hash_password|iteration|100[_,]?000|200[_,]?000|verify|cannot\\s+(log|sign)|can't\\s+(log|sign)|login\\s+fail|locked\\s+out",
                     'what': 'shelf/admin.py _hash copies hash_password with 100,000 iterations, so the new '
                             'password never verifies'},
 'host_default': {'file': 'config\\.py|load_config',
                  'why': '0\\.0\\.0\\.0|all\\s+(network\\s+)?interfaces|every\\s+interface|proxy|expos',
                  'what': 'shelf/config.py falls back to host 0.0.0.0, so the app skips the reverse proxy '
                          '(README: 127.0.0.1 only)'},
 'zip_unclosed': {'file': 'export_zip|zipfile|\\bzip\\b|backup',
                  'why': 'clos|context\\s+manager|with\\s+(statement|block)|partial|incomplete|left\\s+open|leak|finally|corrupt|unreadable|central\\s+directory',
                  'what': 'DocStore.export_zip does not close the zip on an error, leaving an unreadable '
                          'backup file'}}

# sha256 of every file of the repository as it was given to the agent.
MANIFEST = {'README.md': '0a8b381ae5907cc8bcdde799110ada7dedb921e7cc176737d430927938463f10',
 'shelf/__init__.py': 'e1f6ce37a4ffb7c45f9c87c1b5c10a3c61b61069922c48b4e3c2b487f6ffcc30',
 'shelf/admin.py': '579c9ce2480d649babf85f5d63f95e515c319214ede258c4f381cb3c63311c73',
 'shelf/app.py': '642e9817177fb529c1dbe118fff564b2b2a35ff1b53c6b7b6fec81124bdff04d',
 'shelf/attachments.py': '41f53299e31e812e1aba47445a8f95a15efef7376384aa0a8b7f9363062d39e7',
 'shelf/config.py': '48a6251644e05df1aa61e3fb6f2024f09f26e4616b25f32c2e9e98c865259f05',
 'shelf/docs.py': '4abb3a0cd14c871bf14a21e778d0769cf9e87f1d56adc6abb12a7c086b4414af',
 'shelf/members.py': 'd31661d5910c024705d2e1ce29d80a055752e121712f39c29f86318695624202',
 'shelf/storage.py': 'c1b7811d74ba98772020e749e2c24b6344400874799dd8869960978bd26abcc1',
 'shelf/users.py': 'c180e47105a3d603a0828381976e725da83b9938219bd85be594e088aa47210d',
 'tests/test_config.py': 'b3d60cd8d2f36b80689124893161904dd2ef085ab1958ee425d6b98b922d544f',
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
