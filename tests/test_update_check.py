"""Tests for scripts/update_check.py: which upstream paths an item uses, and the diff between two commits."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import update_check  # noqa: E402
from build import BuildError  # noqa: E402


def git(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", "-c", "user.email=t@example.com", "-c", "user.name=t", *args], cwd=cwd,
                          capture_output=True, text=True, check=True).stdout.strip()


class ItemPathsTest(unittest.TestCase):
    def test_string_list_and_extra_paths_get_the_root(self) -> None:
        self.assertEqual(update_check.item_paths({"upstream": "skills/tdd/"}, "pstack/"), ["pstack/skills/tdd"])
        self.assertEqual(update_check.item_paths({"upstream": ["a.md", "b.md"], "upstream_extra": ["c.md"]}, ""),
                         ["a.md", "b.md", "c.md"])
        self.assertEqual(update_check.item_paths({"id": "own:x"}, ""), [])

    def test_unsafe_paths_are_refused(self) -> None:
        with self.assertRaises(BuildError):
            update_check.item_paths({"upstream": "../outside"}, "")


class ChangedItemsTest(unittest.TestCase):
    def test_only_items_whose_files_changed_are_listed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            git(repo, "init", "-q")
            (repo / "skills" / "a").mkdir(parents=True)
            (repo / "skills" / "b").mkdir(parents=True)
            (repo / "skills" / "a" / "SKILL.md").write_text("one\n")
            (repo / "skills" / "b" / "SKILL.md").write_text("one\n")
            git(repo, "add", "-A")
            git(repo, "commit", "-qm", "pin")
            pin = git(repo, "rev-parse", "HEAD")
            (repo / "skills" / "b" / "SKILL.md").write_text("two\n")
            git(repo, "commit", "-qam", "new")
            new = git(repo, "rev-parse", "HEAD")
            items = [{"id": "x:a", "upstream": "skills/a/"}, {"id": "x:b", "upstream": "skills/b/", "status": "adopted"}]
            out = update_check.changed_items(repo, pin, new, "", items)
        self.assertEqual([o["id"] for o in out], ["x:b"])
        self.assertIn("1 file changed", out[0]["diff"])


if __name__ == "__main__":
    unittest.main()
