"""Tests for scripts/check_manifest.py: every executable file in the built plugin needs a review entry."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import check_manifest  # noqa: E402

SKILL = {"id": "x:skill:s", "upstream": "skills/s/", "dest": "skills/s/"}


class UnreviewedExecutablesTest(unittest.TestCase):
    def run_check(self, items: list[dict], files: list[str]) -> list[str]:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for f in files:
                (root / f).parent.mkdir(parents=True, exist_ok=True)
                (root / f).write_text("echo hi\n")
            return check_manifest.unreviewed_executables(items, root)

    def test_script_without_review_entry_is_reported(self) -> None:
        out = self.run_check([SKILL], ["skills/s/SKILL.md", "skills/s/run.sh"])
        self.assertEqual(out, ["skills/s/run.sh: executable without an include review in the manifest"])

    def test_tsx_and_jsx_count_as_executables(self) -> None:
        out = self.run_check([SKILL], ["skills/s/band.tsx", "skills/s/view.jsx"])
        self.assertEqual(len(out), 2, out)

    def test_included_script_passes(self) -> None:
        item = {**SKILL, "executables": [{"path": "skills/s/run.sh", "review": "include", "note": "ok"}]}
        self.assertEqual(self.run_check([item], ["skills/s/run.sh"]), [])

    def test_excluded_script_in_the_build_is_reported(self) -> None:
        item = {**SKILL, "executables": [{"path": "skills/s/run.sh", "review": "exclude", "note": "unsafe"}]}
        self.assertEqual(len(self.run_check([item], ["skills/s/run.sh"])), 1)

    def test_upstream_root_differs_from_dest(self) -> None:
        item = {"id": "p:skill:t", "upstream": "skills/t/", "dest": "skills/t2/",
                "executables": [{"path": "skills/t/scripts/a.mjs", "review": "include", "note": "ok"}]}
        self.assertEqual(self.run_check([item], ["skills/t2/scripts/a.mjs"]), [])

    def test_own_file_uses_dest_path(self) -> None:
        item = {"id": "own:hook:h", "upstream": None, "dest": "hooks/h.py",
                "executables": [{"path": "hooks/h.py", "review": "include", "note": "ok"}]}
        self.assertEqual(self.run_check([item], ["hooks/h.py"]), [])


if __name__ == "__main__":
    unittest.main()
