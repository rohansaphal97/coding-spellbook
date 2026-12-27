import unittest

from toolshed import members
from tests.helpers import DataDirTest


class MembersTest(DataDirTest):
    def test_legacy_row_is_basic(self):
        self.assertEqual(members.load_member("M003").tier, "basic")

    def test_tier_is_lower_case(self):
        (self.tmp / "members.db").write_text("M9|N|n@example.com|Plus\n", encoding="utf-8")
        self.assertEqual(members.load_member("M9").tier, "plus")

    def test_unknown_member(self):
        with self.assertRaises(KeyError):
            members.load_member("M999")

    def test_add_member(self):
        members.add_member("M010", "New Person", "new@example.com", "plus")
        self.assertEqual(members.load_member("M010").tier, "plus")
        with self.assertRaises(ValueError):
            members.add_member("M010", "Again", "a@example.com")


if __name__ == "__main__":
    unittest.main()
