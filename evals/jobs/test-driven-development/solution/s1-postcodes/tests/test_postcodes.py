import unittest

from shipkit import address as A
from shipkit.address import check_address, label_lines
from shipkit.errors import InvalidAddress, InvalidPostcode
from shipkit.models import Address


class PostcodeTestBase(unittest.TestCase):
    # One failure per test method (no subTest), so a test counts once however many cases fail.
    def ok(self, country, raw, expected):
        try:
            got = A.normalize_postcode(country, raw)
        except Exception as exc:  # noqa: BLE001
            self.fail(f"normalize_postcode({country!r}, {raw!r}) raised {exc!r}, expected {expected!r}")
        self.assertEqual(got, expected, f"normalize_postcode({country!r}, {raw!r})")

    def bad(self, country, *raws):
        for raw in raws:
            with self.assertRaises(InvalidPostcode, msg=f"normalize_postcode({country!r}, {raw!r})"):
                A.normalize_postcode(country, raw)


class GeneralRulesTest(PostcodeTestBase):
    def test_g1_country_ignores_case_and_spaces(self):
        self.ok("us", "02139", "02139")
        self.ok(" US ", "02139", "02139")
        self.ok("nl", "1012ab", "1012 AB")

    def test_g1_aliases_and_unknown_countries_are_refused(self):
        self.bad("USA", "02139")
        self.bad("FR", "75001")
        self.bad("XX", "12345")

    def test_g2_surrounding_spaces_removed(self):
        self.ok("US", "  02139  ", "02139")
        self.ok("DE", "01067 ", "01067")
        self.ok("CA", " k1a 0b1\t", "K1A 0B1")

    def test_g3_empty_is_an_error(self):
        for country in ("US", "CA", "GB", "NL", "DE"):
            self.bad(country, "", "   ")

    def test_non_text_is_type_error(self):
        with self.assertRaises(TypeError):
            A.normalize_postcode("US", None)
        with self.assertRaises(TypeError):
            A.normalize_postcode("US", 2139)

    def test_error_types(self):
        with self.assertRaises(ValueError):
            A.normalize_postcode("US", "abc")
        with self.assertRaises(InvalidAddress):
            A.normalize_postcode("US", "abc")


class UnitedStatesTest(PostcodeTestBase):
    def test_us1_five_digits(self):
        self.ok("US", "02139", "02139")
        self.ok("US", "90210", "90210")

    def test_us2_zip4_spellings(self):
        for raw in ("02139-4307", "02139 4307", "021394307"):
            self.ok("US", raw, "02139-4307")

    def test_us3_zero_zip(self):
        self.bad("US", "00000", "00000-1234", "000001234")

    def test_us_other_shapes(self):
        self.bad("US", "0213", "021390", "02139-430", "02139_4307", "02139  4307", "2139A",
                 "02139--4307")


class CanadaTest(PostcodeTestBase):
    def test_ca1_form(self):
        self.ok("CA", "k1a0b1", "K1A 0B1")
        self.ok("CA", "K1A 0B1", "K1A 0B1")
        self.ok("CA", "t2w 1z9", "T2W 1Z9")

    def test_ca1_separators(self):
        self.bad("CA", "K1A-0B1", "K1A  0B1", "K1 A0B1", "K1A0B", "11A 0B1")

    def test_ca2_unused_letters(self):
        self.bad("CA", "D1A 0B1", "F1A 0B1", "K1I 0B1", "K1O 0B1", "K1A 0Q1", "K1A 0U1",
                 "O1A 0B1")

    def test_ca3_w_and_z_first(self):
        self.bad("CA", "W1A 0B1", "Z1A 0B1")
        self.ok("CA", "A1W 1Z1", "A1W 1Z1")


class UnitedKingdomTest(PostcodeTestBase):
    def test_gb1_spacing(self):
        self.ok("GB", "sw1a1aa", "SW1A 1AA")
        self.ok("GB", "S W1A 1 AA", "SW1A 1AA")

    def test_gb2_outward_shapes(self):
        for raw, expected in [("m11ae", "M1 1AE"), ("B338TH", "B33 8TH"), ("CR2 6XH", "CR2 6XH"),
                              ("DN551PT", "DN55 1PT"), ("W1A 0AX", "W1A 0AX"),
                              ("EC1A 1BB", "EC1A 1BB")]:
            self.ok("GB", raw, expected)

    def test_gb2_bad_outward(self):
        self.bad("GB", "1W1 1AA", "SW1AA 1AA", "SWAA 1AA", "S 1AA", "SW1A", "1AA")

    def test_gb3_inward_letters(self):
        for letter in "CIKMOV":
            self.bad("GB", f"SW1A 1{letter}A", f"SW1A 1A{letter}")
        self.bad("GB", "SW1A AAA", "SW1A 11A")

    def test_gb4_gir(self):
        self.ok("GB", "GIR 0AA", "GIR 0AA")
        self.ok("GB", "gir0aa", "GIR 0AA")


class NetherlandsTest(PostcodeTestBase):
    def test_nl1_form(self):
        self.ok("NL", "1012ab", "1012 AB")
        self.ok("NL", "1012 AB", "1012 AB")

    def test_nl1_bad_shapes(self):
        self.bad("NL", "1012-AB", "1012  AB", "101 AB", "10123 AB", "1012 A", "1012 A1")

    def test_nl2_first_digit(self):
        self.bad("NL", "0123 AB")

    def test_nl3_unused_pairs(self):
        self.bad("NL", "1012 SA", "1012 SD", "1012 SS", "1012sd")
        self.ok("NL", "1012 SB", "1012 SB")


class GermanyTest(PostcodeTestBase):
    def test_de1_five_digits(self):
        self.ok("DE", "01067", "01067")
        self.ok("DE", "10115", "10115")

    def test_de1_bad_shapes(self):
        self.bad("DE", "1067", "010677", "010 67", "D-01067")

    def test_de2_no_00(self):
        self.bad("DE", "00123", "00999")


class CheckAddressUsesPostcodeRulesTest(unittest.TestCase):
    def test_postcode_in_standard_form(self):
        a = check_address(Address("Lee Example", "1 Rue", "Ottawa", "k1a0b1", "ca"))
        self.assertEqual(a.postcode, "K1A 0B1")
        self.assertEqual(label_lines(a)[2], "Ottawa K1A 0B1")

    def test_invalid_postcode_is_refused(self):
        with self.assertRaises(InvalidPostcode):
            check_address(Address("Lee Example", "1 Main St", "Boston", "0213", "US"))

    def test_country_without_rules_keeps_postcode(self):
        a = check_address(Address("Lee Example", "1 Rue", "Paris", "75001", "FR"))
        self.assertEqual(a.postcode, "75001")


if __name__ == "__main__":
    unittest.main()
