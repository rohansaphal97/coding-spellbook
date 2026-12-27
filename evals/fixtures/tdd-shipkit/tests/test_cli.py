import contextlib
import io
import unittest

from shipkit.cli import main


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = main(list(argv))
    return code, out.getvalue()


class CliTest(unittest.TestCase):
    def test_country(self):
        self.assertEqual(run("country", "united states"), (0, "US\n"))

    def test_quote_prints_billable_weight(self):
        code, out = run("quote", "--size", "40x30x20cm", "--weight", "3.1 kg", "--to", "NL")
        self.assertEqual(code, 0)
        self.assertIn("billable: 5.0 kg", out)

    def test_days(self):
        self.assertEqual(run("days", "2024-05-01", "2024-05-31"), (0, "22\n"))


if __name__ == "__main__":
    unittest.main()
