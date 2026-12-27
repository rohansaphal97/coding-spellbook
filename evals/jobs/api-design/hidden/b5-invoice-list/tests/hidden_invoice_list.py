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
from clients.transport import InProcessTransport

UTC = dt.timezone.utc


class HiddenInvoiceListTests(unittest.TestCase):
    def setUp(self):
        self.w = World()
        self.url = self.w.path("invoices")

    def inv(self, owner=None, status="open", issued=(2026, 3, 1, 10), total=12345, due=(2026, 4, 1)):
        self.w.clock.tick(60)
        return self.w.store.add_invoice(self.w.marina["id"], (owner or self.w.ana)["id"], None, status,
                                        dt.datetime(*issued, tzinfo=UTC), dt.date(*due), total)

    def get(self, query=None, key="staff-key"):
        return self.w.call("GET", self.url, key=key, query=query)

    def ids(self, body):
        return [i["id"] for i in body["data"]]

    def walk(self, query, limit):
        out, q = [], {**query, "limit": str(limit)}
        for _ in range(20):
            status, _, body = self.get(q)
            self.assertEqual(status, 200, body)
            out.extend(self.ids(body))
            if not body["next_cursor"]:
                return out
            q = {**query, "limit": str(limit), "cursor": body["next_cursor"]}
        self.fail("paging did not end")

    def test_list_envelope_newest_first(self):
        made = [self.inv(issued=(2026, 3, d, 10)) for d in (1, 2, 3, 4)]
        status, _, body = self.get()
        self.assertEqual(status, 200, body)
        self.assertEqual(set(body), {"data", "next_cursor"})
        self.assertIsNone(body["next_cursor"])
        self.assertEqual(self.ids(body), [i["id"] for i in reversed(made)])

    def test_list_item_is_the_same_object_as_a_single_read(self):
        inv = self.inv()
        _, _, body = self.get()
        status, _, single = self.w.call("GET", self.w.path(f"invoices/{inv['id']}"))
        self.assertEqual(status, 200)
        self.assertEqual(body["data"][0], single)

    def test_total_is_money_on_list_and_single_read_and_total_eur_stays(self):
        inv = self.inv(total=12345)
        _, _, body = self.get()
        self.assertEqual(body["data"][0]["total"], {"amount_minor": 12345, "currency": "EUR"})
        _, _, single = self.w.call("GET", self.w.path(f"invoices/{inv['id']}"))
        self.assertEqual(single["total"], {"amount_minor": 12345, "currency": "EUR"})
        self.assertEqual(single["total_eur"], 123.45)
        self.assertRegex(body["data"][0]["issued_at"], TS)

    def test_old_owner_app_reads_an_invoice(self):
        inv = self.inv(total=9990)
        got = OwnerApp(InProcessTransport(self.w.app), "ana-key", self.w.marina["id"]).invoice(inv["id"])
        self.assertEqual(got["total"], 99.9)

    def test_status_filter_takes_several_values(self):
        o = self.inv(status="open")
        self.inv(status="paid")
        v = self.inv(status="overdue")
        status, _, body = self.get({"status": "open,overdue"})
        self.assertEqual(status, 200, body)
        self.assertEqual(set(self.ids(body)), {o["id"], v["id"]})
        status, _, body = self.get({"status": "open,late"})
        self.assertEqual(status, 422, body)
        self.assertEqual(codes(body), {("status", "not_in_enum")})
        self.assertEqual({d["in"] for d in body["error"]["details"]}, {"query"})

    def test_staff_filter_by_owner(self):
        self.inv(owner=self.w.ana)
        b = self.inv(owner=self.w.ben)
        status, _, body = self.get({"owner_id": self.w.ben["id"]})
        self.assertEqual((status, self.ids(body)), (200, [b["id"]]))

    def test_issued_at_range_is_from_inclusive_to_exclusive(self):
        first = self.inv(issued=(2026, 3, 1, 0))
        mid = self.inv(issued=(2026, 3, 5, 12))
        self.inv(issued=(2026, 3, 10, 0))
        status, _, body = self.get({"issued_at_from": "2026-03-05", "issued_at_to": "2026-03-10"})
        self.assertEqual((status, self.ids(body)), (200, [mid["id"]]), body)
        status, _, body = self.get({"issued_at_from": "2026-03-01", "issued_at_to": "2026-03-02"})
        self.assertEqual(self.ids(body), [first["id"]])
        status, _, body = self.get({"issued_at_from": "2026-02-30"})
        self.assertEqual((status, codes(body)), (422, {("issued_at_from", "invalid_format")}))

    def test_due_on_range_is_from_inclusive_to_exclusive(self):
        a = self.inv(due=(2026, 4, 1))
        b = self.inv(due=(2026, 4, 2))
        self.inv(due=(2026, 4, 3))
        status, _, body = self.get({"due_on_from": "2026-04-01", "due_on_to": "2026-04-03"})
        self.assertEqual((status, set(self.ids(body))), (200, {a["id"], b["id"]}), body)

    def test_default_page_size_is_25(self):
        for _ in range(30):
            self.inv()
        status, _, body = self.get()
        self.assertEqual((status, len(body["data"])), (200, 25))
        self.assertIsNotNone(body["next_cursor"])

    def test_single_invoice_read_has_an_etag(self):
        inv = self.inv()
        status, headers, _ = self.w.call("GET", self.w.path(f"invoices/{inv['id']}"))
        self.assertEqual(status, 200)
        self.assertRegex(hdr(headers, "ETag") or "", STRONG_ETAG)

    def test_sort_by_total_breaks_ties_by_id_in_the_same_direction(self):
        a = self.inv(total=500)
        b = self.inv(total=100)
        c = self.inv(total=500)
        d = self.inv(total=300)
        status, _, body = self.get({"sort": "total"})
        self.assertEqual((status, self.ids(body)), (200, [b["id"], d["id"], a["id"], c["id"]]), body)
        status, _, body = self.get({"sort": "-total"})
        self.assertEqual(self.ids(body), [c["id"], a["id"], d["id"], b["id"]])

    def test_sort_by_due_on_and_issue_date(self):
        a = self.inv(issued=(2026, 3, 3, 9), due=(2026, 4, 9))
        b = self.inv(issued=(2026, 3, 1, 9), due=(2026, 4, 2))
        c = self.inv(issued=(2026, 3, 2, 9), due=(2026, 4, 5))
        self.assertEqual(self.ids(self.get({"sort": "due_on"})[2]), [b["id"], c["id"], a["id"]])
        self.assertEqual(self.ids(self.get({"sort": "-issued_at"})[2]), [a["id"], c["id"], b["id"]])

    def test_unknown_sort_field(self):
        status, _, body = self.get({"sort": "owner_id"})
        self.assertEqual((status, codes(body)), (422, {("sort", "not_in_enum")}))

    def test_paging_a_sorted_list_with_ties_across_pages(self):
        totals = [200, 200, 200, 200, 100, 300, 200]
        made = [self.inv(total=t) for t in totals]
        expected = [i["id"] for i in sorted(made, key=lambda i: (i["total_minor"], i["id"]))]
        self.assertEqual(self.walk({"sort": "total"}, 2), expected)
        self.assertEqual(self.walk({"sort": "-total"}, 3), list(reversed(expected)))

    def test_cursor_is_bound_to_filters_and_sort(self):
        for t in (100, 200, 300):
            self.inv(total=t)
        _, _, page = self.get({"sort": "total", "limit": "1"})
        status, _, body = self.get({"sort": "-total", "limit": "1", "cursor": page["next_cursor"]})
        self.assertEqual((status, codes(body)), (422, {("cursor", "cursor_mismatch")}))
        status, _, body = self.get({"sort": "total", "status": "paid", "limit": "1", "cursor": page["next_cursor"]})
        self.assertEqual((status, codes(body)), (422, {("cursor", "cursor_mismatch")}))
        status, _, body = self.get({"cursor": "%%%"})
        self.assertEqual((status, codes(body)), (422, {("cursor", "invalid_format")}))

    def test_new_invoices_during_paging_cause_no_repeats_or_gaps(self):
        made = [self.inv() for _ in range(5)]
        seen, q = [], {"limit": "2"}
        for _ in range(10):
            status, _, body = self.get(q)
            seen.extend(self.ids(body))
            if not body["next_cursor"]:
                break
            self.inv()
            q = {"limit": "2", "cursor": body["next_cursor"]}
        self.assertEqual(seen, [i["id"] for i in reversed(made)])

    def test_limit_and_unknown_parameters(self):
        self.assertEqual(codes(self.get({"limit": "abc"})[2]), {("limit", "wrong_type")})
        self.assertEqual(codes(self.get({"limit": "101"})[2]), {("limit", "out_of_range")})
        status, _, body = self.get({"page": "2"})
        self.assertEqual((status, codes(body)), (422, {("page", "unknown_parameter")}))

    def test_owner_sees_only_own_invoices_even_with_a_filter(self):
        a = self.inv(owner=self.w.ana)
        self.inv(owner=self.w.ben)
        status, _, body = self.get(key="ana-key")
        self.assertEqual((status, self.ids(body)), (200, [a["id"]]))
        status, _, body = self.get({"owner_id": self.w.ben["id"]}, key="ana-key")
        self.assertEqual((status, body["data"]), (200, []))

    def test_roles(self):
        self.inv()
        status, _, body = self.get(key="partner-key")
        self.assertEqual((status, err(body)), (403, "forbidden"))
        status, _, body = self.get(key="other-staff-key")
        self.assertEqual((status, err(body)), (404, "not_found"))
        status, _, body = self.get(key=None)
        self.assertEqual((status, err(body)), (401, "unauthenticated"))


if __name__ == "__main__":
    unittest.main()
