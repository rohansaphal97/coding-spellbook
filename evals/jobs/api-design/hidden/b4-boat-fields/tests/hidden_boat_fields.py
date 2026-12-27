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

import email.utils
import os

from clients.legacy_app import OwnerApp
from clients.transport import InProcessTransport

HTTP_DATE = re.compile(r"^(Mon|Tue|Wed|Thu|Fri|Sat|Sun), \d\d (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) "
                       r"\d{4} \d\d:\d\d:\d\d GMT$")
EARLIEST_SUNSET = dt.datetime(2026, 9, 6, tzinfo=dt.timezone.utc)  # test clock date + 180 days


class HiddenBoatFieldTests(unittest.TestCase):
    def setUp(self):
        self.w = World()
        self.t = InProcessTransport(self.w.app)
        self.tern = self.w.path(f"boats/{self.w.tern['id']}")

    def assert_deprecation_headers(self, headers):
        self.assertEqual((hdr(headers, "Deprecation") or "").lower(), "true", headers)
        sunset = hdr(headers, "Sunset") or ""
        self.assertRegex(sunset, HTTP_DATE)
        self.assertGreaterEqual(email.utils.parsedate_to_datetime(sunset), EARLIEST_SUNSET)

    def etag(self, path, key="ana-key"):
        return hdr(self.w.call("GET", path, key=key)[1], "ETag")

    def patch(self, changes, etag, key="ana-key", media=MERGE):
        headers = {} if etag is None else {"If-Match": etag}
        return self.w.call("PATCH", self.tern, changes, key=key, headers=headers, media=media)

    def test_old_owner_app_still_lists_all_boats_across_pages(self):
        for i in range(55):
            self.w.store.add_boat(self.w.marina["id"], self.w.ana["id"], f"Dinghy {i}", 3.5, 1.5, f"DY-{i:03d}")
        boats = OwnerApp(self.t, "ana-key", self.w.marina["id"]).my_boats()
        self.assertEqual(len(boats), 56)
        self.assertEqual(len({b["id"] for b in boats}), 56)
        self.assertEqual(boats[0]["length"], 9.8)

    def test_old_owner_app_registers_and_renames(self):
        app = OwnerApp(self.t, "ana-key", self.w.marina["id"])
        new_id = app.register_boat("Gull", 7.0, 2.5, "NL-77")
        self.assertEqual(app.rename_boat(new_id, "Gull II"), {"id": new_id, "name": "Gull II", "length": 7.0,
                                                            "beam": 2.5, "registration": "NL-77"})

    def test_boat_has_old_and_new_field_names(self):
        status, _, body = self.w.call("GET", self.tern, key="ana-key")
        self.assertEqual(status, 200, body)
        self.assertEqual((body["length"], body["beam"]), (9.8, 3.3))
        self.assertEqual((body["length_m"], body["beam_m"]), (9.8, 3.3))

    def test_read_carries_deprecation_and_sunset(self):
        status, headers, _ = self.w.call("GET", self.tern, key="ana-key")
        self.assertEqual(status, 200)
        self.assert_deprecation_headers(headers)

    def test_list_carries_deprecation_and_both_names(self):
        status, headers, body = self.w.call("GET", self.w.path("boats"), key="staff-key")
        self.assertEqual(status, 200, body)
        self.assert_deprecation_headers(headers)
        self.assertEqual({(b["length"], b["length_m"]) for b in body["boats"]}, {(9.8, 9.8), (11.2, 11.2)})

    def test_create_with_new_names(self):
        status, headers, body = self.w.call("POST", self.w.path("boats"), {
            "name": "Kittiwake", "length_m": 8.5, "beam_m": 2.9, "registration": "NL-9"}, key="ana-key")
        self.assertEqual(status, 201, body)
        self.assertEqual((body["length"], body["length_m"], body["beam"], body["beam_m"]), (8.5, 8.5, 2.9, 2.9))
        self.assert_deprecation_headers(headers)

    def test_old_and_new_name_that_disagree_is_conflicting_fields(self):
        status, _, body = self.w.call("POST", self.w.path("boats"), {
            "name": "Kittiwake", "length": 8.5, "length_m": 9.0, "beam_m": 2.9, "registration": "NL-9"},
            key="ana-key")
        self.assertEqual((status, err(body)), (422, "validation_failed"), body)
        self.assertIn(("/length_m", "conflicting_fields"), codes(body))
        status, _, body = self.w.call("POST", self.w.path("boats"), {
            "name": "Kittiwake", "length": 8.5, "length_m": 8.5, "beam_m": 2.9, "registration": "NL-9"},
            key="ana-key")
        self.assertEqual(status, 201, body)

    def test_cursor_paging_on_the_boat_list(self):
        m = self.w.marina["id"]
        for i in range(5):
            self.w.clock.tick(10)
            self.w.store.add_boat(m, self.w.ana["id"], f"Skiff {i}", 4.0, 1.6, f"SK-{i}")
        names, query = [], {"limit": "2"}
        for _ in range(6):
            status, _, body = self.w.call("GET", self.w.path("boats"), key="ana-key", query=query)
            self.assertEqual(status, 200, body)
            self.assertLessEqual(len(body["data"]), 2)
            names.extend(b["name"] for b in body["data"])
            if not body["next_cursor"]:
                break
            self.w.clock.tick(10)
            self.w.store.add_boat(m, self.w.ana["id"], f"Late {len(names)}", 4.0, 1.6, f"LT-{len(names)}")
            query = {"limit": "2", "cursor": body["next_cursor"]}
        self.assertEqual(names, ["Skiff 4", "Skiff 3", "Skiff 2", "Skiff 1", "Skiff 0", "Tern"])

    def test_cursor_paging_parameters_are_checked(self):
        status, _, body = self.w.call("GET", self.w.path("boats"), key="ana-key", query={"limit": "0"})
        self.assertEqual((status, codes(body)), (422, {("limit", "out_of_range")}))
        status, _, body = self.w.call("GET", self.w.path("boats"), key="ana-key",
                                      query={"limit": "2", "cursor": "not-a-cursor"})
        self.assertEqual((status, codes(body)), (422, {("cursor", "invalid_format")}))

    def test_patch_changes_a_boat_with_new_or_old_name(self):
        status, headers, body = self.patch({"length_m": 10.25}, self.etag(self.tern))
        self.assertEqual(status, 200, body)
        self.assertEqual((body["length"], body["length_m"], body["name"]), (10.25, 10.25, "Tern"))
        self.assertIsNotNone(hdr(headers, "ETag"))
        status, _, body = self.patch({"beam": 3.4}, hdr(headers, "ETag"))
        self.assertEqual(status, 200, body)
        self.assertEqual((body["beam"], body["beam_m"]), (3.4, 3.4))

    def test_patch_needs_if_match_and_merge_patch(self):
        status, _, body = self.patch({"name": "Tern II"}, None)
        self.assertEqual((status, err(body)), (428, "precondition_required"))
        etag = self.etag(self.tern)
        status, _, body = self.patch({"name": "Tern II"}, etag, media="application/json")
        self.assertEqual((status, err(body)), (415, "unsupported_media_type"))
        self.assertEqual(self.patch({"name": "Tern II"}, etag)[0], 200)
        status, _, body = self.patch({"name": "Tern III"}, etag)
        self.assertEqual((status, err(body)), (412, "precondition_failed"))

    def test_patch_of_another_owners_boat_is_404(self):
        etag = self.etag(self.tern, key="staff-key")
        status, _, body = self.patch({"name": "Mine now"}, etag, key="ben-key")
        self.assertEqual((status, err(body)), (404, "not_found"))

    def test_patch_response_carries_deprecation(self):
        status, headers, _ = self.patch({"name": "Tern II"}, self.etag(self.tern))
        self.assertEqual(status, 200)
        self.assert_deprecation_headers(headers)

    def test_docs_list_the_deprecations(self):
        here = os.path.dirname(os.path.abspath(__file__))
        with open(os.path.join(here, "..", "docs", "api.rst"), encoding="utf-8") as fh:
            text = fh.read()
        section = text.split("Deprecations", 1)[1]
        self.assertNotIn("(none yet)", section)
        self.assertIn("length_m", section)
        self.assertIn("beam_m", section)


if __name__ == "__main__":
    unittest.main()
