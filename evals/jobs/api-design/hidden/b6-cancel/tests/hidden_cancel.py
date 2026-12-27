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

from clients.legacy_app import OwnerApp
from clients.partner import PartnerClient, PartnerError
from clients.transport import FlakyTransport, InProcessTransport

D = dt.timedelta


class HiddenCancelTests(unittest.TestCase):
    def setUp(self):
        self.w = World()
        self.today = self.w.store.today()

    def booking(self, days_ahead=20, price=12345, boat=None, partner=None, status="confirmed", berth=None):
        arrival = self.today + D(days=days_ahead)
        boat_id = None if partner else (boat or self.w.tern)["id"]
        return self.w.store.add_booking(self.w.marina["id"], (berth or self.w.a1)["id"], boat_id, arrival,
                                        arrival + D(days=3), price, status=status, created_by=partner)

    def path(self, b):
        return self.w.path(f"bookings/{b['id']}")

    def etag(self, b, key="staff-key"):
        return hdr(self.w.call("GET", self.path(b), key=key)[1], "ETag")

    def cancel(self, b, payload=None, key="staff-key", etag="read", idem=None, media="application/json"):
        headers = {}
        if etag == "read":
            etag = self.etag(b)
        if etag is not None:
            headers["If-Match"] = etag
        if idem:
            headers["Idempotency-Key"] = idem
        return self.w.call("POST", self.path(b) + "/cancel", payload, key=key, headers=headers, media=media)

    def test_booking_read_has_strong_etag(self):
        b = self.booking()
        status, headers, _ = self.w.call("GET", self.path(b))
        self.assertEqual(status, 200)
        self.assertRegex(hdr(headers, "ETag") or "", STRONG_ETAG)

    def test_cancel_without_if_match_is_428(self):
        b = self.booking()
        status, _, body = self.cancel(b, etag=None)
        self.assertEqual((status, err(body)), (428, "precondition_required"))
        self.assertEqual(self.w.store.get("bookings", b["id"])["status"], "confirmed")

    def test_cancel_with_stale_etag_is_412(self):
        b = self.booking()
        old = self.etag(b)
        self.w.store.update("bookings", b["id"], {"departure": b["arrival"] + D(days=4)})
        status, _, body = self.cancel(b, etag=old)
        self.assertEqual((status, err(body)), (412, "precondition_failed"))

    def test_cancel_answers_the_whole_booking_with_refund_and_new_etag(self):
        b = self.booking(days_ahead=20, price=12345)
        old = self.etag(b)
        status, headers, body = self.cancel(b, etag=old)
        self.assertEqual(status, 200, body)
        self.assertEqual(body["id"], b["id"])
        self.assertEqual(body["status"], "cancelled")
        self.assertEqual(body["refund"], {"amount_minor": 12345, "currency": "EUR"})
        self.assertEqual(body["cancelled_at"], "2026-03-10T09:00:00Z")
        self.assertEqual(body["price"], {"amount_minor": 12345, "currency": "EUR"})
        self.assertIsNotNone(hdr(headers, "ETag"))
        self.assertNotEqual(hdr(headers, "ETag"), old)
        status, get_headers, got = self.w.call("GET", self.path(b))
        self.assertEqual(got, body)
        self.assertEqual(hdr(get_headers, "ETag"), hdr(headers, "ETag"))

    def test_refund_follows_the_policy_and_rounds_down(self):
        expected = {14: 12347, 13: 6173, 2: 6173, 1: 0, 0: 0}
        got = {}
        for days, berth in zip(expected, (self.w.a1, self.w.a2, self.w.b1, self.w.a1, self.w.a2)):
            b = self.booking(days_ahead=days, price=12347, berth=berth)
            status, _, body = self.cancel(b)
            self.assertEqual(status, 200, body)
            got[days] = body["refund"]["amount_minor"]
        self.assertEqual(got, expected)

    def test_no_body_or_an_empty_object_is_accepted(self):
        b1 = self.booking(berth=self.w.a1)
        b2 = self.booking(berth=self.w.a2)
        status, _, body = self.w.call("POST", self.path(b1) + "/cancel", None,
                                      headers={"If-Match": self.etag(b1)})
        self.assertEqual(status, 200, body)
        self.assertEqual(self.cancel(b2, {})[0], 200)

    def test_reason_is_trimmed_checked_and_shown(self):
        b = self.booking()
        status, _, body = self.cancel(b, {"reason": "x" * 201})
        self.assertEqual((status, codes(body)), (422, {("/reason", "too_long")}))
        status, _, body = self.cancel(b, {"reason": 5, "refund": 0})
        self.assertEqual((status, codes(body)), (422, {("/reason", "wrong_type"), ("/refund", "unknown_field")}))
        status, _, body = self.cancel(b, {"reason": "  Engine trouble  "})
        self.assertEqual((status, body.get("cancel_reason")), (200, "Engine trouble"), body)

    def test_only_confirmed_bookings_can_be_cancelled(self):
        b = self.booking()
        self.assertEqual(self.cancel(b)[0], 200)
        status, _, body = self.cancel(b)
        self.assertEqual((status, err(body)), (409, "invalid_state"))
        c = self.booking(status="checked_in", berth=self.w.a2)
        status, _, body = self.cancel(c)
        self.assertEqual((status, err(body)), (409, "invalid_state"))

    def test_invisible_bookings_are_404_not_403(self):
        mine = self.booking(boat=self.w.tern)
        sold = self.booking(partner="ptn_sail", berth=self.w.a2)
        for b, key in ((mine, "ben-key"), (sold, "partner2-key"), (mine, "other-staff-key")):
            status, _, body = self.cancel(b, key=key, etag=self.etag(b))
            self.assertEqual((status, err(body)), (404, "not_found"), key)
        status, _, body = self.cancel(mine, key="ben-key", etag=None)
        self.assertEqual(status, 404, body)

    def test_owner_and_partner_cancel_their_own(self):
        mine = self.booking(boat=self.w.tern)
        sold = self.booking(partner="ptn_sail", berth=self.w.a2)
        self.assertEqual(self.cancel(mine, key="ana-key", etag=self.etag(mine, "ana-key"))[0], 200)
        self.assertEqual(self.cancel(sold, key="partner-key", etag=self.etag(sold, "partner-key"))[0], 200)

    def test_repeat_with_same_idempotency_key_replays(self):
        b = self.booking(partner="ptn_sail")
        etag = self.etag(b, "partner-key")
        s1, _, b1 = self.cancel(b, {"reason": "storm"}, key="partner-key", etag=etag, idem="c-1")
        s2, h2, b2 = self.cancel(b, {"reason": "storm"}, key="partner-key", etag=etag, idem="c-1")
        self.assertEqual((s1, s2), (200, 200), b2)
        self.assertEqual(b2, b1)
        self.assertEqual(hdr(h2, "Idempotent-Replayed"), "true")

    def test_cancelled_booking_still_reads_in_the_old_owner_app(self):
        b = self.booking(boat=self.w.tern)
        self.cancel(b)
        got = OwnerApp(InProcessTransport(self.w.app), "ana-key", self.w.marina["id"]).booking(b["id"])
        self.assertEqual((got["status"], got["price"]), ("cancelled", 123.45))

    def test_partner_client_cancel_survives_a_lost_answer(self):
        b = self.booking(partner="ptn_sail", days_ahead=5, price=9000)
        t = InProcessTransport(self.w.app)
        client = PartnerClient(FlakyTransport(t, lose={2}), "partner-key", self.w.marina["id"])
        try:
            got = client.cancel(b["id"], reason="plans changed")
        except PartnerError as exc:
            self.fail(f"the retry after a lost answer failed: {exc}")
        self.assertEqual((got["status"], got["refund"]["amount_minor"]), ("cancelled", 4500))
        posts = [h for m, _, h in t.sent if m == "POST"]
        self.assertEqual(len(posts), 2)
        self.assertEqual(len({h.get("Idempotency-Key") for h in posts}), 1)
        self.assertTrue(all(h.get("If-Match") for h in posts))


if __name__ == "__main__":
    unittest.main()
