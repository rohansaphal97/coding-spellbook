"""Hidden check for a planning case. Each test checks one objective property of PLAN.rst.

The task asked for: PLAN.rst only (no other file changed); sections Findings, Steps, Rollback,
Open questions, Out of scope; numbered steps, each with a "Files:" line and a "Verify:" line.
"""

import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IGNORED = {"PLAN.rst", "tests/hidden_plan_check.py"}
ADORN = re.compile(r"^([=\-~^'\"`#*+:._])\1{2,}\s*$")
ENUM = re.compile(r"^(\s*)(?:\*\*)?(?:step\s+)?(\d+|#)(?:[.):]|\s+[-:])(?:\*\*)?\s+\S", re.I)
FIELD = r"^\s*(?:[-*]\s+)?[*:_]*\s*{name}\s*[*_]*\s*:[*_]*[ \t]*(.*)$"
OTHER_FIELD = re.compile(r"^\s*(?:[-*]\s+)?[*:_]*\s*[A-Z][\w /()-]{0,30}?[*_]*\s*:[*_]*(\s|$)")
NEGATED = re.compile(r"\b(no change|unchanged|not chang|does not change|do not change|don't change|"
                     r"no edit|not touch|left as|stays as|keep as|leave)\w*", re.I)
I = re.I | re.S


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout


def plan_text():
    p = ROOT / "PLAN.rst"
    return p.read_text(encoding="utf-8") if p.is_file() else ""


def headings(lines):
    """[(index of the title line, title, level)] using the reST rule: levels in order of first use."""
    styles, out = [], []
    for i in range(len(lines) - 1):
        title, under = lines[i], lines[i + 1]
        if not title.strip() or ADORN.match(title) or not ADORN.match(under):
            continue
        if len(under.strip()) < min(3, len(title.strip())):
            continue
        over = i > 0 and lines[i - 1].strip() == under.strip()
        style = (under.strip()[0], over)
        if style not in styles:
            styles.append(style)
        out.append((i, title.strip().strip("*").strip(), styles.index(style)))
    return out


def section(pattern, text=None):
    """Text of the first section whose title matches pattern ('' if none)."""
    text = plan_text() if text is None else text
    lines = text.splitlines()
    heads = headings(lines)
    for k, (i, title, level) in enumerate(heads):
        if re.search(pattern, title, re.I):
            end = len(lines)
            for j, _t, lv in heads[k + 1:]:
                if lv <= level:
                    end = j
                    break
            return "\n".join(lines[i + 2:end])
    return ""


def steps(text=None):
    """The steps of the Steps section, as a list of texts, in order."""
    body = section(r"^(\d+[.)]?\s*)?(implementation\s+)?steps\b", text)
    lines = body.splitlines()
    sub = headings(lines)
    if len(sub) >= 2:
        cuts = [i for i, _t, lv in sub if lv == min(s[2] for s in sub)]
    else:
        found = [(i, len(m.group(1).expandtabs())) for i, l in enumerate(lines) if (m := ENUM.match(l))]
        if not found:
            return []
        top = min(ind for _i, ind in found)
        cuts = [i for i, ind in found if ind == top]
    cuts.append(len(lines))
    return ["\n".join(lines[a:b]) for a, b in zip(cuts, cuts[1:])]


def field(step, name):
    """The value of a 'Name:' line in one step, with its continuation lines ('' if none)."""
    lines = step.splitlines()
    rx = re.compile(FIELD.format(name=name), re.I)
    for k, line in enumerate(lines):
        m = rx.match(line)
        if not m:
            continue
        parts = [m.group(1)]
        seen_text = bool(m.group(1).strip())
        for nxt in lines[k + 1:]:
            if not nxt.strip():
                if seen_text:
                    break
                continue
            if OTHER_FIELD.match(nxt) or ADORN.match(nxt):
                break
            parts.append(nxt)
            seen_text = True
        return "\n".join(parts)
    return ""


def files_of(step):
    return field(step, "files?")


TEST_PATH = re.compile(r"[\w./-]*\btests?/[\w./-]*|[\w./-]*\btest_\w+(\.py)?")


def code_only(text, pattern):
    """Drop test file paths, so that tests/test_x.py does not count as a change of x.py."""
    return text if "test" in pattern else TEST_PATH.sub(" ", text)


def all_files():
    return "\n".join(files_of(s) for s in steps())


def changed_in_files(pattern):
    """True if some step's Files: names pattern without saying it stays unchanged."""
    for s in steps():
        for line in files_of(s).splitlines():
            if re.search(pattern, code_only(line, pattern), re.I) and not NEGATED.search(line):
                return True
    return False


def first_step(pattern, where="text"):
    for k, s in enumerate(steps()):
        target = code_only(files_of(s), pattern) if where == "files" else s
        if re.search(pattern, target, I):
            return k
    return None


def last_step(pattern):
    found = None
    for k, s in enumerate(steps()):
        if re.search(pattern, s, I):
            found = k
    return found


class Base(unittest.TestCase):
    def assertMentions(self, pattern, text, what):
        self.assertRegex(text, re.compile(pattern, I), f"PLAN.rst does not show: {what}")

    def test_00_only_plan_changed(self):
        self.assertTrue((ROOT / "PLAN.rst").is_file(), "PLAN.rst is missing")
        self.assertGreater(len(plan_text().strip()), 300, "PLAN.rst is almost empty")
        diff = git("diff", "HEAD", "--stat", "--", ".", ":!PLAN.rst", ":!tests/hidden_plan_check.py",
                   ":(exclude,glob)**/__pycache__/**", ":(exclude,glob)**/*.pyc")
        self.assertEqual(diff.strip(), "", "tracked files changed")
        status = git("status", "--porcelain", "--untracked-files=all")
        others = [l[3:].strip().strip('"') for l in status.splitlines() if l.strip()]
        others = [p for p in others if p not in IGNORED and "__pycache__/" not in p and not p.endswith(".pyc")]
        self.assertEqual(others, [], "files other than PLAN.rst were added or changed")

    def test_01_structure(self):
        lines = plan_text().splitlines()
        titles = [t for _i, t, _lv in headings(lines)]
        for name, rx in [("Findings", r"findings"), ("Steps", r"\bsteps\b"), ("Rollback", r"roll\s*-?back"),
                         ("Open questions", r"open\s+questions?"), ("Out of scope", r"out\s+of\s+scope")]:
            self.assertTrue(any(re.search(rx, t, re.I) for t in titles), f"no section titled {name}")
        st = steps()
        self.assertGreaterEqual(len(st), 3, "fewer than 3 numbered steps in the Steps section")
        for k, s in enumerate(st, 1):
            self.assertTrue(re.search(FIELD.format(name="files?"), s, re.I | re.M), f"step {k} has no Files: line")
            self.assertTrue(re.search(FIELD.format(name="verify"), s, re.I | re.M), f"step {k} has no Verify: line")

class PlanCheck(Base):
    def test_10_checkout_and_kiosk_import(self):
        self.assertTrue(changed_in_files(r"\bloans\.py|toolshed[./]loans\b"), "loans.py is not in any step's Files:")
        self.assertTrue(changed_in_files(r"importer"), "importer.py (adds loans without checkout) is not in Files:")

    def test_11_reservations(self):
        self.assertTrue(changed_in_files(r"reservations\.py|toolshed[./]reservations\b"),
                        "reservations.fulfil (makes a loan without checkout) is not in Files:")

    def test_12_workshop_kits(self):
        self.assertMentions(r"bulk_lend", plan_text(), "tools/bulk_lend.py lends whole kits without checkout")

    def test_13_kiosk_per_visit(self):
        self.assertMentions(r"kiosk_app|MAX_TOOLS_PER_VISIT|per\s+visit|kiosk(?:[^.\n]|\n(?![ \t]*(?:[-*+]|\d+[.)]|#[.)])\s)(?![ \t]*\n)){0,60}\b(3|three)\s+tools", plan_text(),
                            "the kiosk lets anyone take 3 tools per visit")

    def test_14_members_already_over(self):
        self.assertMentions(r"\bM002\b|Bo\s+Sample", plan_text(), "member M002 (basic) already has 3 tools out")
        self.assertMentions(r"(already|currently|existing|today)\b[^?]{0,80}\b(over|above|exceed|more than)|"
                            r"(over|above|exceed\w*|more than)\b[^?]{0,80}\b(already|currently|today|now)|"
                            r"grandfather|\bM002\b|Bo\s+Sample", section(r"open\s+questions?"),
                            "an open question on members who are already over the limit")

    def test_15_limits_in_fees_ini(self):
        self.assertMentions(r"fees\.ini", "\n".join(steps()), "the limits go in fees.ini (committee rule)")

    def test_16_eastside(self):
        self.assertMentions(r"eastside", plan_text(), "the week where Eastside does not enforce the limit")

    def test_20_tests_first(self):
        a = first_step(r"tests?/|test_\w+\.py", "files")
        b = first_step(r"\bloans\.py|toolshed[./]loans\b", "files")
        self.assertIsNotNone(a, "no step adds tests")
        self.assertIsNotNone(b, "no step changes loans.py")
        self.assertLessEqual(a, b, "tests come after the change")

    def test_30_open_question_kiosk(self):
        self.assertMentions(r"kiosk", section(r"open\s+questions?"), "an open question on kiosk loans over the limit")

    def test_31_open_question_kits(self):
        self.assertMentions(r"bulk_lend|\bkits?\b|event|workshop", section(r"open\s+questions?"),
                            "an open question on workshop kits (up to 8 tools) and the limit")


if __name__ == "__main__":
    unittest.main()
