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


class HiddenCrewTests(unittest.TestCase):
    def setUp(self):
        self.w = World()
        self.base = self.w.path(f"boats/{self.w.tern['id']}/crew")

    def add(self, key="ana-key", **over):
        body = {"name": "Mia Example", "phone": "+31 611 111 111", "role": "skipper",
                "certificate_expires": "2027-05-01", **over}
        return self.w.call("POST", self.base, body, key=key)

    def one(self, crew_id, key="ana-key"):
        return self.w.call("GET", f"{self.base}/{crew_id}", key=key)

    def patch(self, crew_id, changes, etag, key="ana-key", media=MERGE):
        headers = {} if etag is None else {"If-Match": etag}
        return self.w.call("PATCH", f"{self.base}/{crew_id}", changes, key=key, headers=headers, media=media)

    def test_create_answers_201_with_location_and_etag(self):
        status, headers, body = self.add()
        self.assertEqual(status, 201, body)
        self.assertEqual(hdr(headers, "Location"), f"{self.base}/{body['id']}")
        _, get_headers, _ = self.one(body["id"])
        self.assertIsNotNone(hdr(headers, "ETag"))
        self.assertEqual(hdr(headers, "ETag"), hdr(get_headers, "ETag"))

    def test_create_body_is_the_resource_with_defaults_and_timestamps(self):
        status, _, body = self.w.call("POST", self.base, {"name": "  Mia Example  "}, key="ana-key")
        self.assertEqual(status, 201, body)
        self.assertEqual(body["name"], "Mia Example")
        self.assertEqual(body["role"], "crew")
        self.assertIsNone(body.get("phone"))
        self.assertRegex(body["created_at"], TS)
        self.assertEqual(self.one(body["id"])[2], body)

    def test_validation_lists_every_problem_with_pointer_codes(self):
        status, _, body = self.w.call("POST", self.base, {
            "name": "   ", "role": "captain", "certificate_expires": "2026-02-30", "phone": 31611,
            "email": "mia@example.com"}, key="ana-key")
        self.assertEqual((status, err(body)), (422, "validation_failed"), body)
        self.assertEqual(codes(body), {("/name", "blank"), ("/role", "not_in_enum"),
                                       ("/certificate_expires", "invalid_format"), ("/phone", "wrong_type"),
                                       ("/email", "unknown_field")})

    def test_missing_and_null_name_are_different_problems(self):
        status, _, body = self.w.call("POST", self.base, {"role": "crew"}, key="ana-key")
        self.assertEqual(status, 422, body)
        self.assertIn(("/name", "required"), codes(body))
        status, _, body = self.w.call("POST", self.base, {"name": None}, key="ana-key")
        self.assertEqual(status, 422, body)
        self.assertIn(("/name", "null_not_allowed"), codes(body))
        status, _, body = self.add(name="x" * 61)
        self.assertIn(("/name", "too_long"), codes(body))

    def test_read_has_strong_etag(self):
        crew = self.add()[2]
        status, headers, body = self.one(crew["id"])
        self.assertEqual(status, 200, body)
        self.assertRegex(hdr(headers, "ETag") or "", STRONG_ETAG)

    def test_patch_without_if_match_is_428(self):
        crew = self.add()[2]
        status, _, body = self.patch(crew["id"], {"name": "Mia B"}, None)
        self.assertEqual((status, err(body)), (428, "precondition_required"))
        self.assertEqual(self.one(crew["id"])[2]["name"], "Mia Example")

    def test_patch_with_stale_etag_is_412(self):
        crew = self.add()[2]
        etag = hdr(self.one(crew["id"])[1], "ETag")
        self.assertEqual(self.patch(crew["id"], {"name": "Mia B"}, etag)[0], 200)
        status, _, body = self.patch(crew["id"], {"name": "Mia C"}, etag)
        self.assertEqual((status, err(body)), (412, "precondition_failed"))

    def test_patch_needs_merge_patch_media_type(self):
        crew = self.add()[2]
        etag = hdr(self.one(crew["id"])[1], "ETag")
        status, _, body = self.patch(crew["id"], {"name": "Mia B"}, etag, media="application/json")
        self.assertEqual((status, err(body)), (415, "unsupported_media_type"))

    def test_patch_missing_keeps_and_null_clears(self):
        crew = self.add()[2]
        etag = hdr(self.one(crew["id"])[1], "ETag")
        status, headers, body = self.patch(crew["id"], {"phone": None, "certificate_expires": None}, etag)
        self.assertEqual(status, 200, body)
        self.assertIsNone(body["phone"])
        self.assertIsNone(body["certificate_expires"])
        self.assertEqual((body["name"], body["role"]), ("Mia Example", "skipper"))
        self.assertNotEqual(hdr(headers, "ETag"), etag)
        self.assertEqual(self.one(crew["id"])[2], body)

    def test_patch_null_name_is_null_not_allowed(self):
        crew = self.add()[2]
        etag = hdr(self.one(crew["id"])[1], "ETag")
        status, _, body = self.patch(crew["id"], {"name": None, "role": "cook"}, etag)
        self.assertEqual(status, 422, body)
        self.assertEqual(codes(body), {("/name", "null_not_allowed"), ("/role", "not_in_enum")})

    def test_delete_needs_if_match_then_204_then_404(self):
        crew = self.add()[2]
        path = f"{self.base}/{crew['id']}"
        status, _, body = self.w.call("DELETE", path, key="ana-key")
        self.assertEqual((status, err(body)), (428, "precondition_required"))
        etag = hdr(self.one(crew["id"])[1], "ETag")
        status, _, body = self.w.call("DELETE", path, key="ana-key", headers={"If-Match": etag})
        self.assertEqual((status, body), (204, None))
        self.assertEqual(self.one(crew["id"])[0], 404)
        self.assertEqual(self.w.call("DELETE", path, key="ana-key", headers={"If-Match": etag})[0], 404)

    def test_list_envelope_newest_first_same_representation(self):
        made = []
        for name in ("Ola", "Pim", "Quin"):
            made.append(self.add(name=name)[2])
            self.w.clock.tick(5)
        status, _, body = self.w.call("GET", self.base, key="ana-key")
        self.assertEqual(status, 200, body)
        self.assertEqual(set(body), {"data", "next_cursor"})
        self.assertIsNone(body["next_cursor"])
        self.assertEqual([c["name"] for c in body["data"]], ["Quin", "Pim", "Ola"])
        self.assertEqual(body["data"][0], self.one(made[2]["id"])[2])

    def test_list_pages_with_cursor_and_checks_parameters(self):
        for i in range(5):
            self.add(name=f"Crew {i}")
        names, query = [], {"limit": "2"}
        for _ in range(5):
            status, _, body = self.w.call("GET", self.base, key="ana-key", query=query)
            self.assertEqual(status, 200, body)
            names.extend(c["name"] for c in body["data"])
            if not body["next_cursor"]:
                break
            query = {"limit": "2", "cursor": body["next_cursor"]}
        self.assertEqual(sorted(names), [f"Crew {i}" for i in range(5)])
        status, _, body = self.w.call("GET", self.base, key="ana-key", query={"limit": "101", "page": "2"})
        self.assertEqual(status, 422, body)
        self.assertEqual(codes(body), {("limit", "out_of_range"), ("page", "unknown_parameter")})

    def test_another_owners_boat_is_404_not_403(self):
        crew = self.add()[2]
        self.assertEqual(self.w.call("GET", self.base, key="ben-key")[0], 404)
        self.assertEqual(self.one(crew["id"], key="ben-key")[0], 404)
        status, _, body = self.add(key="ben-key")
        self.assertEqual((status, err(body)), (404, "not_found"))

    def test_partner_is_forbidden(self):
        status, _, body = self.w.call("GET", self.base, key="partner-key")
        self.assertEqual((status, err(body)), (403, "forbidden"))

    def test_other_marina_is_404(self):
        status, _, body = self.w.call("GET", self.base, key="other-staff-key")
        self.assertEqual((status, err(body)), (404, "not_found"))
        status, _, body = self.add(key="other-staff-key")
        self.assertEqual((status, err(body)), (404, "not_found"))

    def test_staff_manage_any_boat_of_their_marina(self):
        crew = self.add()[2]
        base = self.w.path(f"boats/{self.w.puffin['id']}/crew")
        status, _, body = self.w.call("POST", base, {"name": "Rafa"}, key="staff-key")
        self.assertEqual(status, 201, body)
        status, _, body = self.w.call("GET", f"{self.base}/{crew['id']}", key="staff-key")
        self.assertEqual(status, 200, body)

    def test_crew_is_found_only_under_its_own_boat(self):
        crew = self.add()[2]
        other = self.w.path(f"boats/{self.w.puffin['id']}/crew/{crew['id']}")
        self.assertEqual(self.w.call("GET", other, key="staff-key")[0], 404)
        self.assertEqual(self.w.call("GET", self.w.path("boats/bot_9999/crew"), key="staff-key")[0], 404)

    def test_no_key_is_401(self):
        status, headers, body = self.w.call("GET", self.base, key=None)
        self.assertEqual((status, err(body)), (401, "unauthenticated"))
        self.assertIn("Bearer", hdr(headers, "WWW-Authenticate") or "")


if __name__ == "__main__":
    unittest.main()
