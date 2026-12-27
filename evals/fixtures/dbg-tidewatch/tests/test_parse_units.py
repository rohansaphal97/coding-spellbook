import os
import tempfile
import unittest

from tidewatch import parse, stations, units

from helpers import utc


class UnitsTest(unittest.TestCase):
    def test_base_units(self):
        self.assertEqual(units.to_base(10, "ft"), (3.048, "m"))
        self.assertEqual(units.to_base(10, "kn"), (18.52, "kmh"))
        self.assertEqual(units.to_base(212, "F"), (100.0, "c"))

    def test_unknown_unit(self):
        with self.assertRaises(units.UnknownUnit):
            units.to_base(1, "furlong")


class StationsTest(unittest.TestCase):
    def test_canonical(self):
        self.assertEqual(stations.canonical("  Gull   POINT "), "gull point")
        self.assertEqual(stations.canonical("Ørsted Bay"), "ørsted bay")

    def test_registry(self):
        reg = stations.StationRegistry()
        key = reg.register("Gull  Point")
        self.assertEqual(reg.register("gull point"), key)
        self.assertEqual(reg.display_name(key), "Gull Point")
        self.assertIn("GULL POINT", reg)


class ParseTest(unittest.TestCase):
    def test_parse_line(self):
        r = parse.parse_line("Ørsted Bay,2024-07-01T10:00:00Z,3.42,m")
        self.assertEqual((r.station, r.station_name, r.metric, r.value), ("ørsted bay", "Ørsted Bay", "water_level", 3.42))
        self.assertEqual(r.ts, utc(2024, 7, 1, 10, 0))

    def test_parse_text_skips_bad_lines(self):
        text = "# logger 7\nGull Point,2024-07-01T10:00:00Z,1.5,m\nbroken line\nGull Point,2024-07-01T10:10:00Z,x,m\n"
        readings, errors = parse.parse_text(text)
        self.assertEqual(len(readings), 1)
        self.assertEqual(len(errors), 2)

    def test_strict(self):
        with self.assertRaises(parse.ParseError):
            parse.parse_text("a,b\n", strict=True)

    def test_load_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "log.csv")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("Gull Point,2024-07-01T10:00:00Z,1.5,m\nGull Point,2024-07-01T10:10:00Z,1.6,m\n")
            readings, errors = parse.load_file(path)
        self.assertEqual([r.value for r in readings], [1.5, 1.6])
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
