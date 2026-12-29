import tempfile
import unittest
from pathlib import Path

from shelf import attachments
from shelf.docs import DocStore


class DocStoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.docs = DocStore(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_create_update_search(self):
        a = self.docs.create("ana@example.com", "Holiday rota", "Who covers the desk in August")
        self.docs.create("bo@example.com", "Printer", "Toner is in the cupboard")
        self.docs.update(a, "Who covers the front desk in August")
        self.assertEqual(self.docs.search("front DESK"), [a])
        self.assertEqual(self.docs.get(a)["title"], "Holiday rota")

    def test_bad_id(self):
        with self.assertRaises(ValueError):
            self.docs.get("../users")


class AttachmentTest(unittest.TestCase):
    def test_name_is_cut_to_last_part(self):
        self.assertEqual(attachments.safe_name("..\\..\\x/report.pdf"), "report.pdf")
        for bad in ["", "..", "a/.."]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                attachments.safe_name(bad)

    def test_save_and_list(self):
        with tempfile.TemporaryDirectory() as tmp:
            attachments.save_attachment(Path(tmp), "abc123", "plan.pdf", b"%PDF")
            self.assertEqual(attachments.list_attachments(Path(tmp), "abc123"), ["plan.pdf"])
            with self.assertRaises(FileExistsError):
                attachments.save_attachment(Path(tmp), "abc123", "plan.pdf", b"x")


if __name__ == "__main__":
    unittest.main()
