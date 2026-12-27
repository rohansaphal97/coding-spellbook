import unittest

from toolshed import catalog
from tests.helpers import DataDirTest

TOOLS = """# tool_id|name|category|status|kit
T1|Drill|power|ok|
T2|Clamp|hand|ok|WK-A
T3|Plane|hand|repair|WK-A
T4|Old saw|hand
"""


class CatalogTest(DataDirTest):
    def setUp(self):
        super().setUp()
        (self.tmp / "tools.db").write_text(TOOLS, encoding="utf-8")

    def test_parse(self):
        tools = catalog.list_tools()
        self.assertEqual([t.tool_id for t in tools], ["T1", "T2", "T3", "T4"])
        self.assertEqual(catalog.get_tool("T4").status, "ok")
        self.assertFalse(catalog.get_tool("T3").lendable)

    def test_kit(self):
        self.assertEqual([t.tool_id for t in catalog.kit_tools("WK-A")], ["T2", "T3"])

    def test_set_status(self):
        catalog.set_status("T1", "retired")
        self.assertEqual(catalog.get_tool("T1").status, "retired")
        with self.assertRaises(ValueError):
            catalog.set_status("T1", "lost")


if __name__ == "__main__":
    unittest.main()
