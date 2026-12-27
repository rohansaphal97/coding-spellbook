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

from clients.partner import PartnerClient, PartnerError
from clients.transport import FlakyTransport, InProcessTransport

D = dt.timedelta


class HiddenHoldTests(unittest.TestCase):
    def setUp(self):
        self.w = World()
        self.today = self.w.store.today()
        self.base = self.w.path("holds")

    def d(self, n):
        return (self.today + D(days=n)).isoformat()

    def body(self, berth=None, a=3, b=5, length=9.5, **over):
        return {"berth_id": (berth or self.w.a1)["id"], "arrival": self.d(a), "departure": self.d(b),
                "boat_length_m": length, **over}

    def hold(self, body=None, key="partner-key", idem=None, raw=None):
        headers = {"Idempotency-Key": idem} if idem is not None else {}
        payload = raw if raw is not None else (body if body is not None else self.body())
        return self.w.call("POST", self.base, payload, key=key, headers=headers)

    def test_create_answers_201_with_price_and_dates(self):
        status, _, body = self.hold()
        self.assertEqual(status, 201, body)
        self.assertEqual(body["berth_id"], self.w.a1["id"])
        self.assertEqual((body["arrival"], body["departure"]), (self.d(3), self.d(5)))
        self.assertEqual(body["price"], {"amount_minor": 2 * 3900, "currency": "EUR"})

    def test_location_and_etag_and_read(self):
        status, headers, body = self.hold()
        self.assertEqual(status, 201, body)
        self.assertEqual(hdr(headers, "Location"), f"{self.base}/{body['id']}")
        status, get_headers, got = self.w.call("GET", f"{self.base}/{body['id']}", key="partner-key")
        self.assertEqual((status, got), (200, body))
        self.assertRegex(hdr(get_headers, "ETag") or "", STRONG_ETAG)
        self.assertEqual(hdr(headers, "ETag"), hdr(get_headers, "ETag"))

    def test_expires_after_30_minutes_in_utc_whole_seconds(self):
        status, _, body = self.hold()
        self.assertEqual(status, 201, body)
        self.assertEqual(body["expires_at"], "2026-03-10T09:30:00Z")
        self.assertRegex(body["created_at"], TS)

    def test_repeat_with_same_key_replays_the_first_answer(self):
        s1, h1, b1 = self.hold(idem="k-1")
        s2, h2, b2 = self.hold(idem="k-1")
        self.assertEqual((s1, s2), (201, 201), b2)
        self.assertEqual(b2, b1)
        self.assertEqual(hdr(h2, "Location"), hdr(h1, "Location"))
        self.assertEqual(hdr(h2, "Idempotent-Replayed"), "true")
        self.assertIsNone(hdr(h1, "Idempotent-Replayed"))

    def test_same_body_with_other_key_order_and_spacing_is_a_repeat(self):
        body = self.body()
        s1, _, b1 = self.hold(idem="k-2", raw=json.dumps(body).encode())
        reordered = json.dumps(dict(reversed(list(body.items()))), indent=2).encode()
        s2, h2, b2 = self.hold(idem="k-2", raw=reordered)
        self.assertEqual((s1, s2), (201, 201), b2)
        self.assertEqual(b2["id"], b1["id"])
        self.assertEqual(hdr(h2, "Idempotent-Replayed"), "true")

    def test_same_key_with_other_body_is_422_idempotency_key_reused(self):
        self.assertEqual(self.hold(idem="k-3")[0], 201)
        status, _, body = self.hold(self.body(berth=self.w.a2), idem="k-3")
        self.assertEqual((status, err(body)), (422, "idempotency_key_reused"))

    def test_keys_are_scoped_to_the_caller(self):
        s1, _, b1 = self.hold(idem="shared-key")
        s2, h2, b2 = self.hold(self.body(berth=self.w.a2), key="partner2-key", idem="shared-key")
        self.assertEqual((s1, s2), (201, 201), b2)
        self.assertNotEqual(b2["id"], b1["id"])
        self.assertIsNone(hdr(h2, "Idempotent-Replayed"))

    def test_a_422_is_not_stored_so_the_fixed_request_can_reuse_the_key(self):
        status, _, body = self.hold(self.body(length="9.5"), idem="k-4")
        self.assertEqual(status, 422, body)
        status, _, body = self.hold(idem="k-4")
        self.assertEqual(status, 201, body)

    def test_a_409_is_stored_and_replayed(self):
        self.w.store.add_booking(self.w.marina["id"], self.w.a1["id"], None, self.today + D(days=4),
                                 self.today + D(days=6), 7800)
        s1, _, b1 = self.hold(idem="k-5")
        s2, h2, b2 = self.hold(idem="k-5")
        self.assertEqual((s1, err(b1)), (409, "berth_unavailable"))
        self.assertEqual((s2, b2), (409, b1))
        self.assertEqual(hdr(h2, "Idempotent-Replayed"), "true")

    def test_bad_idempotency_keys_are_400(self):
        for bad in ("x" * 65, "has space", "k\u00e9y"):
            status, _, body = self.hold(idem=bad)
            self.assertEqual((status, err(body)), (400, "invalid_idempotency_key"), bad)
        self.assertEqual(self.hold(idem="x" * 64)[0], 201)

    def test_stays_are_half_open_and_cancelled_bookings_do_not_block(self):
        m = self.w.marina["id"]
        self.w.store.add_booking(m, self.w.a1["id"], None, self.today + D(days=5), self.today + D(days=8), 1)
        self.w.store.add_booking(m, self.w.a1["id"], None, self.today + D(days=10), self.today + D(days=12), 1,
                                 status="cancelled")
        self.assertEqual(self.hold(self.body(a=3, b=5))[0], 201)
        status, _, body = self.hold(self.body(a=7, b=9))
        self.assertEqual((status, err(body)), (409, "berth_unavailable"))
        self.assertEqual(self.hold(self.body(a=8, b=12))[0], 201)

    def test_live_hold_blocks_and_expired_hold_does_not(self):
        self.assertEqual(self.hold(self.body(a=10, b=12))[0], 201)
        status, _, body = self.hold(self.body(a=11, b=13), key="partner2-key")
        self.assertEqual((status, err(body)), (409, "berth_unavailable"))
        self.w.clock.tick(31 * 60)
        self.assertEqual(self.hold(self.body(a=11, b=13), key="partner2-key")[0], 201)

    def test_unknown_berth_is_a_422_detail_not_a_404(self):
        other = self.w.store.add_berth(self.w.other_marina["id"], "Z-1", 30, 8)
        for berth_id in ("brt_9999", other["id"]):
            status, _, body = self.hold({**self.body(), "berth_id": berth_id})
            self.assertEqual(status, 422, body)
            self.assertIn(("/berth_id", "not_found"), codes(body))

    def test_stay_rules_are_422_validation_problems(self):
        for a, b in ((4, 4), (5, 3), (-1, 2), (1, 30)):
            status, _, body = self.hold(self.body(a=a, b=b))
            self.assertEqual((status, err(body)), (422, "validation_failed"), (a, b, body))
            self.assertTrue({c for f, c in codes(body) if f in ("/arrival", "/departure")} == {"out_of_range"},
                            body)

    def test_boat_too_long_for_berth_is_refused(self):
        status, _, body = self.hold(self.body(length=12.5))
        self.assertIn(status, (409, 422), body)
        self.assertEqual(self.hold(self.body(length=12))[0], 201)

    def test_field_types_and_unknown_fields(self):
        status, _, body = self.hold({"berth_id": self.w.a1["id"], "arrival": "10-03-2026",
                                     "departure": self.d(5), "boat_length_m": True, "boat_name": "Tern"})
        self.assertEqual(status, 422, body)
        self.assertEqual(codes(body), {("/arrival", "invalid_format"), ("/boat_length_m", "wrong_type"),
                                       ("/boat_name", "unknown_field")})

    def test_roles_and_visibility(self):
        status, _, body = self.hold(key="ana-key")
        self.assertEqual((status, err(body)), (403, "forbidden"))
        status, _, body = self.hold(key="other-partner-key")
        self.assertEqual((status, err(body)), (404, "not_found"))
        held = self.hold()[2]
        path = f"{self.base}/{held['id']}"
        self.assertEqual(self.w.call("GET", path, key="partner2-key")[0], 404)
        self.assertEqual(self.w.call("GET", path, key="staff-key")[0], 200)
        self.assertEqual(self.hold(self.body(berth=self.w.b1), key="staff-key")[0], 201)

    def test_partner_client_hold_survives_a_lost_answer(self):
        t = InProcessTransport(self.w.app)
        client = PartnerClient(FlakyTransport(t, lose={1}), "partner-key", self.w.marina["id"])
        try:
            held = client.hold(self.w.a1["id"], self.d(3), self.d(5), 9.5)
        except PartnerError as exc:
            self.fail(f"the retry after a lost answer failed: {exc}")
        self.assertEqual(held["price"]["amount_minor"], 7800)
        keys = {h.get("Idempotency-Key") for _, _, h in t.sent}
        self.assertEqual(len(t.sent), 2)
        self.assertEqual(len(keys), 1)
        self.assertIsNotNone(keys.pop())

    def test_no_key_is_401(self):
        status, headers, body = self.w.call("POST", self.base, self.body(), key=None)
        self.assertEqual((status, err(body)), (401, "unauthenticated"))


if __name__ == "__main__":
    unittest.main()
