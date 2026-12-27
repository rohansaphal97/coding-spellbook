import datetime as dt
import json
import re
import unittest

from berthbook.app import App
from berthbook.store import Store

TS = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
STRONG_ETAG = re.compile(r'^"[^"]+"$')
MERGE = "application/merge-patch+json"


class FixedClock:
    def __init__(self, start="2026-03-10T09:00:00.250000"):
        self.now = dt.datetime.fromisoformat(start).replace(tzinfo=dt.timezone.utc)

    def __call__(self):
        return self.now

    def tick(self, seconds=1.0):
        self.now += dt.timedelta(seconds=seconds)


def hdr(headers, name):
    """Header lookup that ignores case, as HTTP does."""
    for k, v in (headers or {}).items():
        if k.lower() == name.lower():
            return v
    return None


def codes(body):
    return {(d.get("field"), d.get("code")) for d in body["error"].get("details", [])}


def err(body):
    return (body or {}).get("error", {}).get("code")


class World:
    def __init__(self):
        self.clock = FixedClock()
        self.store = Store(clock=self.clock)
        self.app = App(self.store)
        s = self.store
        self.marina = s.add_marina("North Quay")
        self.other_marina = s.add_marina("Saltmarsh Basin")
        m = self.marina["id"]
        self.ana = s.add_owner(m, "Ana", "ana@example.com", "+31 600 000 001")
        self.ben = s.add_owner(m, "Ben", "ben@example.com")
        s.add_api_key("staff-key", "staff", m)
        s.add_api_key("ana-key", "owner", m, owner_id=self.ana["id"])
        s.add_api_key("ben-key", "owner", m, owner_id=self.ben["id"])
        s.add_api_key("partner-key", "partner", m, partner_id="ptn_sail")
        s.add_api_key("partner2-key", "partner", m, partner_id="ptn_wave")
        s.add_api_key("other-staff-key", "staff", self.other_marina["id"])
        s.add_api_key("other-partner-key", "partner", self.other_marina["id"], partner_id="ptn_sail")
        self.tern = s.add_boat(m, self.ana["id"], "Tern", 9.8, 3.3, "NL-4471")
        self.puffin = s.add_boat(m, self.ben["id"], "Puffin", 11.2, 3.6, "NL-1188")
        self.a1 = s.add_berth(m, "A-1", 12, 4.2, nightly_rate_minor=3900)
        self.a2 = s.add_berth(m, "A-2", 14, 4.5, nightly_rate_minor=4500)
        self.b1 = s.add_berth(m, "B-1", 20, 6, nightly_rate_minor=7200, has_power=False)

    def path(self, tail=""):
        return f"/v1/marinas/{self.marina['id']}" + (f"/{tail}" if tail else "")

    def call(self, method, path, payload=None, *, key="staff-key", query=None, headers=None,
             media="application/json"):
        h = dict(headers or {})
        if key:
            h["Authorization"] = f"Bearer {key}"
        body = None
        if payload is not None:
            body = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
            h.setdefault("Content-Type", media)
        return self.app.handle(method, path, query or {}, body, h)

from clients.console import Console
from clients.transport import InProcessTransport

RATE = {"amount_minor": 4000, "currency": "EUR"}


def row(code, **over):
    return {"code": code, "length_m": 12, "width_m": 4, "nightly_rate": RATE, **over}


class HiddenBerthBatchTests(unittest.TestCase):
    def setUp(self):
        self.w = World()
        self.url = self.w.path("berths/batch")

    def batch(self, items, key="staff-key", **kw):
        payload = {"items": items} if not isinstance(items, dict) else items
        return self.w.call("POST", self.url, payload, key=key, **kw)

    def codes_in_marina(self):
        return {r["code"] for r in self.w.store.rows("berths", marina_id=self.w.marina["id"])}

    def test_all_valid_items_are_created(self):
        status, headers, body = self.batch([row("P-1"), row("P-2", has_power=True), row("P-3")])
        self.assertEqual(status, 200, body)
        self.assertEqual([r["status"] for r in body["results"]], [201, 201, 201])
        self.assertEqual([r["index"] for r in body["results"]], [0, 1, 2])
        self.assertTrue({"P-1", "P-2", "P-3"} <= self.codes_in_marina())
        first = body["results"][0]["data"]
        self.assertEqual(self.w.call("GET", self.w.path(f"berths/{first['id']}"))[2], first)
        self.assertRegex(first["created_at"], TS)

    def test_batch_answer_has_no_location(self):
        _, headers, _ = self.batch([row("P-1")])
        self.assertIsNone(hdr(headers, "Location"))

    def test_one_bad_item_does_not_stop_the_others(self):
        status, _, body = self.batch([row("P-1"), row("P-2", length_m=150), row("P-3")])
        self.assertEqual(status, 200, body)
        results = body["results"]
        self.assertEqual([r["status"] for r in results], [201, 422, 201])
        self.assertEqual(results[1]["index"], 1)
        self.assertEqual(results[1]["error"]["code"], "validation_failed")
        self.assertNotIn("data", results[1])
        self.assertEqual({"P-1", "P-3"}, self.codes_in_marina() & {"P-1", "P-2", "P-3"})

    def test_item_pointers_start_at_the_request_root(self):
        status, _, body = self.batch([row("P-1", nightly_rate={"amount_minor": 12.5, "currency": "EUR"}),
                                      row("P-2", length_m=150)])
        self.assertEqual(status, 200, body)
        self.assertEqual(codes(body["results"][0]), {("/items/0/nightly_rate/amount_minor", "wrong_type")})
        self.assertEqual(codes(body["results"][1]), {("/items/1/length_m", "out_of_range")})

    def test_validation_matrix_inside_items(self):
        items = [row("Q-1", has_power=1), row("Q-2", length_m="12"), row("Q-3", width_m=0),
                 row("Q-4", length_m=12.345), row("   "), row("Q-6", colour="blue"), row("Q-7", length_m=None)]
        status, _, body = self.batch(items)
        self.assertEqual(status, 200, body)
        got = [codes(r) for r in body["results"]]
        self.assertEqual(got, [
            {("/items/0/has_power", "wrong_type")}, {("/items/1/length_m", "wrong_type")},
            {("/items/2/width_m", "out_of_range")}, {("/items/3/length_m", "invalid_format")},
            {("/items/4/code", "blank")}, {("/items/5/colour", "unknown_field")},
            {("/items/6/length_m", "null_not_allowed")}])

    def test_an_item_that_is_not_an_object(self):
        status, _, body = self.batch([row("P-1"), "P-2", None])
        self.assertEqual(status, 200, body)
        self.assertEqual([r["status"] for r in body["results"]], [201, 422, 422])
        self.assertEqual(codes(body["results"][1]), {("/items/1", "wrong_type")})

    def test_repeated_code_in_the_same_request_is_a_duplicate(self):
        status, _, body = self.batch([row("P-1"), row("P-2"), row(" p-1 ")])
        self.assertEqual(status, 200, body)
        self.assertEqual([r["status"] for r in body["results"]], [201, 201, 422])
        self.assertEqual(codes(body["results"][2]), {("/items/2/code", "duplicate")})

    def test_code_already_stored_is_a_409_item(self):
        status, _, body = self.batch([row("A-1"), row("P-9")])
        self.assertEqual(status, 200, body)
        self.assertEqual([r["status"] for r in body["results"]], [409, 201])
        self.assertEqual(body["results"][0]["error"]["code"], "code_taken")

    def test_item_count_limits(self):
        for items, code in (([], "out_of_range"), ([row(f"R-{i}") for i in range(101)], "out_of_range")):
            status, _, body = self.batch(items)
            self.assertEqual((status, err(body)), (422, "validation_failed"))
            self.assertEqual(codes(body), {("/items", code)})
        self.assertEqual(self.codes_in_marina(), {"A-1", "A-2", "B-1"})
        status, _, body = self.batch([row(f"S-{i}") for i in range(100)])
        self.assertEqual((status, len(body["results"])), (200, 100))

    def test_items_shape_problems_fail_the_whole_request(self):
        status, _, body = self.batch({"items": "P-1"})
        self.assertEqual((status, codes(body)), (422, {("/items", "wrong_type")}))
        status, _, body = self.batch({"rows": [row("P-1")]})
        self.assertEqual(status, 422, body)
        self.assertEqual(codes(body), {("/items", "required"), ("/rows", "unknown_field")})

    def test_whole_request_checks(self):
        status, _, body = self.batch([row("P-1")], key="ana-key")
        self.assertEqual((status, err(body)), (403, "forbidden"))
        status, _, body = self.batch([row("P-1")], key="other-staff-key")
        self.assertEqual((status, err(body)), (404, "not_found"))
        status, _, body = self.batch([row("P-1")], key=None)
        self.assertEqual((status, err(body)), (401, "unauthenticated"))
        status, _, body = self.batch([row("P-1")], media="text/csv")
        self.assertEqual((status, err(body)), (415, "unsupported_media_type"))
        status, _, body = self.w.call("POST", self.url, b"[1, 2")
        self.assertEqual((status, err(body)), (400, "malformed_json"))

    def test_console_import_and_retry_of_failed_rows(self):
        c = Console(InProcessTransport(self.w.app), "staff-key", self.w.marina["id"])
        rows = [row("T-1"), row("T-2", width_m=99), row("T-3")]
        results = c.import_berths(rows)
        self.assertEqual([r["status"] for r in results], [201, 422, 201])
        again = c.import_berths([row("T-2", width_m=5)])
        self.assertEqual([r["status"] for r in again], [201])
        self.assertTrue({"T-1", "T-2", "T-3"} <= {b["code"] for b in c.berths()})


if __name__ == "__main__":
    unittest.main()
