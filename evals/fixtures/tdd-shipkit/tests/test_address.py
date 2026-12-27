import unittest

from shipkit.address import check_address, label_lines, normalize_country
from shipkit.errors import InvalidAddress
from shipkit.models import Address


def addr(**kw):
    base = dict(name="Ann Example", line1="1 Main St", city="Springfield", postcode="12345",
                country="US")
    base.update(kw)
    return Address(**base)


class CountryTest(unittest.TestCase):
    def test_codes_and_aliases(self):
        self.assertEqual(normalize_country("us"), "US")
        self.assertEqual(normalize_country("  united   states "), "US")
        self.assertEqual(normalize_country("UK"), "GB")
        self.assertEqual(normalize_country("Holland"), "NL")

    def test_unknown_country(self):
        with self.assertRaises(InvalidAddress):
            normalize_country("Atlantis")


class CheckAddressTest(unittest.TestCase):
    def test_cleans_spaces_and_country(self):
        a = check_address(addr(name="  Ann   Example ", country="usa"))
        self.assertEqual(a.name, "Ann Example")
        self.assertEqual(a.country, "US")

    def test_required_fields(self):
        for field in ("name", "line1", "city", "postcode", "country"):
            with self.subTest(field=field):
                with self.assertRaises(InvalidAddress):
                    check_address(addr(**{field: "  "}))

    def test_line_too_long(self):
        with self.assertRaises(InvalidAddress):
            check_address(addr(line1="x" * 36))


class LabelLinesTest(unittest.TestCase):
    def test_us_city_then_postcode(self):
        self.assertEqual(label_lines(addr()),
                         ["Ann Example", "1 Main St", "Springfield 12345", "UNITED STATES"])

    def test_nl_postcode_then_city(self):
        lines = label_lines(addr(city="Amsterdam", postcode="1012 AB", country="NL"))
        self.assertEqual(lines[2], "1012 AB Amsterdam")
        self.assertEqual(lines[-1], "NETHERLANDS")

    def test_gb_city_in_capitals_on_own_line(self):
        lines = label_lines(addr(city="London", postcode="SW1A 1AA", country="GB"))
        self.assertEqual(lines[2:], ["LONDON", "SW1A 1AA", "UNITED KINGDOM"])


if __name__ == "__main__":
    unittest.main()
