"""Tests for the email and home-path patterns in scripts/privacy_scan.py."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import privacy_scan  # noqa: E402


def found(text: str) -> list[str]:
    return [v for _, v in privacy_scan.hits_in(text, {"valid@email.com"}, [])]


class PatternTest(unittest.TestCase):
    def test_real_addresses_and_paths_are_caught(self) -> None:
        at, home, users = "@", "/ho" + "me/", "/Us" + "ers/"  # split, so that this file passes the scan itself
        for text in (f"jane{at}gmail.com", f"x.y+z{at}co.io", f"_{at}corp.com", f"__{at}corp.com",
                     f"_valid{at}email.com", f".valid{at}email.com", f"{home}alice", f"{users}bob",
                     f"me{at}example.co", f"me{at}notexample.com"):
            with self.subTest(text=text):
                self.assertTrue(found(text), text)

    def test_placeholders_and_diff_marks_pass(self) -> None:
        for text in ("+@pytest.fixture", "+valid@email.com", "user@example.com", "a@example.org",
                     "x@users.noreply.github.com", "/home/ and /Users/"):
            with self.subTest(text=text):
                self.assertEqual(found(text), [], text)


if __name__ == "__main__":
    unittest.main()
