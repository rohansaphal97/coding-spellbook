"""Tests for rules/install.sh, run in a temp CLAUDE_CONFIG_DIR with sample rule files."""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "rules" / "install.sh"


class InstallRulesTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="rules test ")  # a space in the path on purpose
        root = Path(self.tmp.name)
        self.src, self.cfg = root / "rules", root / "cfg"
        self.src.mkdir()
        shutil.copy(SCRIPT, self.src / "install.sh")
        self.dest = self.cfg / "rules" / "coding-spellbook"

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def run_script(self, *args: str) -> str:
        env = {**os.environ, "CLAUDE_CONFIG_DIR": str(self.cfg)}
        proc = subprocess.run(["bash", str(self.src / "install.sh"), *args], env=env,
                              capture_output=True, text=True, check=True)
        return proc.stdout

    def test_no_rules_is_not_an_error(self) -> None:
        self.assertIn("no rules to install", self.run_script())

    def test_install_update_keep_edits_and_remove_dropped(self) -> None:
        (self.src / "a.md").write_text("a\n")
        (self.src / "b c.md").write_text("bc\n")
        self.run_script()
        self.assertEqual((self.dest / "b c.md").read_text(), "bc\n")
        self.assertIn("0 file(s) changed", self.run_script())
        (self.src / "b c.md").write_text("bc2\n")  # plugin update, copy not edited
        self.run_script()
        self.assertEqual((self.dest / "b c.md").read_text(), "bc2\n")
        (self.dest / "a.md").write_text("mine\n")  # user edit
        (self.src / "a.md").write_text("a2\n")
        self.run_script()
        self.assertEqual((self.dest / "a.md").read_text(), "mine\n")
        (self.src / "b c.md").unlink()  # plugin drops a rule
        self.run_script()
        self.assertFalse((self.dest / "b c.md").exists())

    def test_dry_run_changes_nothing(self) -> None:
        (self.src / "a.md").write_text("a\n")
        self.assertIn("1 file(s) would change", self.run_script("--dry-run"))
        self.assertFalse(self.cfg.exists())

    def test_uninstall_ignores_unsafe_names_in_state(self) -> None:
        (self.src / "a.md").write_text("a\n")
        self.run_script()
        victim = self.cfg / "rules" / "victim.md"
        victim.write_text("keep\n")
        with open(self.dest / ".installed", "a") as f:
            f.write("x\t../victim.md\n")
        self.run_script("--uninstall", "--force")
        self.assertTrue(victim.exists())
        self.assertFalse(self.dest.exists())


if __name__ == "__main__":
    unittest.main()
