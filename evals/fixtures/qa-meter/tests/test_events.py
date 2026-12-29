import unittest

from meter.events import Event, ParseError, parse_line


class ParseLineTest(unittest.TestCase):
    def test_full_line(self):
        self.assertEqual(parse_line("1718000000 u-1 note.create size=812 app=web\n"),
                         Event(1718000000, "u-1", "note.create", (("app", "web"), ("size", "812"))))

    def test_no_attrs(self):
        self.assertEqual(parse_line("5 u-2 login"), Event(5, "u-2", "login"))

    def test_bad_lines(self):
        for line in ["", "12 u-1", "x u-1 login", "1 u-1 login size"]:
            with self.subTest(line=line), self.assertRaises(ParseError):
                parse_line(line)


if __name__ == "__main__":
    unittest.main()
