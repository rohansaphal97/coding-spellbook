import unittest
from decimal import Decimal

from shipkit import manifest as M
from shipkit.errors import ManifestError

HEADER = "order_id,name,line1,city,postcode,country,weight_kg,service,price"


def row(**kw):
    base = {"order_id": "A1", "name": "Ann Example", "line1": "1 Main St", "city": "Springfield",
            "postcode": "12345", "country": "US", "weight_kg": Decimal("1.5"),
            "service": "standard", "price": Decimal("19")}
    base.update(kw)
    return base


def fields(text):
    """The fields of the single data row (the second line), split on commas (no quoting)."""
    return text.split("\r\n")[1]


class RowsTest(unittest.TestCase):
    def test_m1_header_only_without_rows(self):
        self.assertEqual(M.to_csv([]), HEADER + "\r\n")

    def test_m1_m4_full_text(self):
        self.assertEqual(M.to_csv([row()]),
                         HEADER + "\r\n" + "A1,Ann Example,1 Main St,Springfield,12345,US,1.500,standard,19.00\r\n")

    def test_m2_order_missing_and_none(self):
        r2 = row(order_id="A2", postcode=None)
        del r2["city"]
        lines = M.to_csv([row(), r2]).split("\r\n")
        self.assertEqual(lines[1].split(",")[0], "A1")
        self.assertEqual(lines[2], "A2,Ann Example,1 Main St,,,US,1.500,standard,19.00")
        self.assertEqual(lines[3], "")

    def test_m3_unknown_key(self):
        with self.assertRaises(ManifestError) as ctx:
            M.to_csv([row(postal_code="12345")])
        self.assertIn("postal_code", str(ctx.exception))
        self.assertIsInstance(ctx.exception, ValueError)

    def test_m4_crlf_on_every_line(self):
        text = M.to_csv([row(), row(order_id="A2")])
        self.assertTrue(text.endswith("\r\n"))
        self.assertEqual(text.count("\r\n"), 3)
        self.assertNotIn("\n", text.replace("\r\n", ""))


class ValuesTest(unittest.TestCase):
    def test_m5_decimal_places(self):
        line = fields(M.to_csv([row(weight_kg=Decimal("2"), price=Decimal("7.5"))]))
        self.assertTrue(line.endswith(",2.000,standard,7.50"), line)

    def test_m5_round_half_up(self):
        line = fields(M.to_csv([row(weight_kg=Decimal("1.0005"), price=Decimal("2.345"))]))
        self.assertTrue(line.endswith(",1.001,standard,2.35"), line)
        line = fields(M.to_csv([row(weight_kg=Decimal("0.0125"), price=Decimal("0.125"))]))
        self.assertTrue(line.endswith(",0.013,standard,0.13"), line)

    def test_m5_floats_refused(self):
        for key in ("weight_kg", "price", "name"):
            with self.assertRaises(TypeError, msg=key):
                M.to_csv([row(**{key: 1.5})])

    def test_m6_other_values_use_str(self):
        self.assertTrue(fields(M.to_csv([row(order_id=42)])).startswith("42,"))


class QuotingTest(unittest.TestCase):
    def test_m7_comma_and_quote(self):
        line = fields(M.to_csv([row(name='Ann "Annie" Example', line1="1 Main St, Apt 2")]))
        self.assertIn(',"Ann ""Annie"" Example","1 Main St, Apt 2",', line)

    def test_m7_line_breaks(self):
        text = M.to_csv([row(line1="1 Main St\nApt 2", city="Spring\rfield")])
        self.assertIn(',"1 Main St\nApt 2","Spring\rfield",', text)

    def test_m7_edge_spaces(self):
        line = fields(M.to_csv([row(name=" Ann", city="Springfield ")]))
        self.assertIn('," Ann",1 Main St,"Springfield ",', line)
        self.assertIn(",1 Main St,", line)  # a space inside a field is fine


class FormulaGuardTest(unittest.TestCase):
    def test_m8_guarded_starts(self):
        for value, expected in [("=SUM(A1)", "'=SUM(A1)"), ("+31 20", "'+31 20"), ("-x", "'-x"),
                                ("@cmd", "'@cmd")]:
            line = fields(M.to_csv([row(name=value)]))
            self.assertIn(f"A1,{expected},", line, value)

    def test_m8_tab_and_cr(self):
        self.assertIn("A1,'\tx,", fields(M.to_csv([row(name="\tx")])))
        self.assertIn('A1,"\'\rx",', M.to_csv([row(name="\rx")]))

    def test_m8_guard_then_quote(self):
        self.assertIn("""A1,"'=1,2",""", fields(M.to_csv([row(name="=1,2")])))
        self.assertIn('''A1,"'=""x""",''', fields(M.to_csv([row(name='="x"')])))

    def test_m8_decimals_not_guarded(self):
        line = fields(M.to_csv([row(price=Decimal("-3"))]))
        self.assertTrue(line.endswith(",standard,-3.00"), line)

    def test_m8_text_that_looks_numeric_is_guarded(self):
        self.assertIn("A1,'-5,", fields(M.to_csv([row(name="-5")])))


if __name__ == "__main__":
    unittest.main()
