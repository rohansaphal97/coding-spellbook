import re
import unittest

from helpers import World, codes

TS = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
RATE = {"amount_minor": 5000, "currency": "EUR"}


class BerthTests(unittest.TestCase):
    def setUp(self):
        self.w = World()

    def create(self, **over):
        body = {"code": "C-7", "length_m": 15.5, "width_m": 5, "nightly_rate": RATE, **over}
        return self.w.call("POST", self.w.path("berths"), body)

    def test_create_answers_201_with_location_and_etag(self):
        status, headers, body = self.create(code=" c-7 ")
        self.assertEqual(status, 201, body)
        self.assertEqual(body["code"], "C-7")
        self.assertEqual(headers["Location"], self.w.path(f"berths/{body['id']}"))
        self.assertEqual(headers["ETag"], '"1"')
        self.assertRegex(body["created_at"], TS)

    def test_create_lists_every_problem(self):
        status, _, body = self.w.call("POST", self.w.path("berths"),
                                      {"code": "7C", "length_m": True, "nightly_rate": {"amount_minor": 1.5},
                                       "colour": "red"})
        self.assertEqual(status, 422, body)
        self.assertEqual(codes(body), {
            ("/code", "invalid_format"), ("/length_m", "wrong_type"), ("/width_m", "required"),
            ("/nightly_rate/amount_minor", "wrong_type"), ("/nightly_rate/currency", "required"),
            ("/colour", "unknown_field")})

    def test_code_taken(self):
        status, _, body = self.create(code="A-1")
        self.assertEqual((status, body["error"]["code"]), (409, "code_taken"))

    def test_wrong_media_type_and_broken_json(self):
        status, _, body = self.w.call("POST", self.w.path("berths"), {"code": "C-1"}, media="text/plain")
        self.assertEqual((status, body["error"]["code"]), (415, "unsupported_media_type"))
        status, _, body = self.w.call("POST", self.w.path("berths"), b'{"length_m": NaN}')
        self.assertEqual((status, body["error"]["code"]), (400, "malformed_json"))

    def test_patch_needs_if_match_and_merge_patch(self):
        path = self.w.path(f"berths/{self.w.a1['id']}")
        _, headers, _ = self.w.call("GET", path)
        status, _, body = self.w.call("PATCH", path, {"width_m": 4.4}, media="application/merge-patch+json")
        self.assertEqual((status, body["error"]["code"]), (428, "precondition_required"))
        status, _, body = self.w.call("PATCH", path, {"width_m": 4.4}, headers={"If-Match": headers["ETag"]})
        self.assertEqual(status, 415)
        status, new_headers, body = self.w.call("PATCH", path, {"width_m": 4.4}, headers={"If-Match": headers["ETag"]},
                                                media="application/merge-patch+json")
        self.assertEqual(status, 200, body)
        self.assertEqual(body["width_m"], 4.4)
        self.assertNotEqual(new_headers["ETag"], headers["ETag"])
        status, _, body = self.w.call("PATCH", path, {"width_m": 4.0}, headers={"If-Match": headers["ETag"]},
                                      media="application/merge-patch+json")
        self.assertEqual((status, body["error"]["code"]), (412, "precondition_failed"))

    def test_patch_null_on_required_field(self):
        path = self.w.path(f"berths/{self.w.a1['id']}")
        _, headers, _ = self.w.call("GET", path)
        status, _, body = self.w.call("PATCH", path, {"length_m": None}, headers={"If-Match": headers["ETag"]},
                                      media="application/merge-patch+json")
        self.assertEqual(status, 422)
        self.assertEqual(codes(body), {("/length_m", "null_not_allowed")})

    def test_delete(self):
        path = self.w.path(f"berths/{self.w.a2['id']}")
        _, headers, _ = self.w.call("GET", path)
        status, _, body = self.w.call("DELETE", path, headers={"If-Match": headers["ETag"]})
        self.assertEqual((status, body), (204, None))
        self.assertEqual(self.w.call("GET", path)[0], 404)

    def test_roles_and_visibility(self):
        self.assertEqual(self.create(code="D-1")[0], 201)
        status, _, body = self.w.call("POST", self.w.path("berths"), {"code": "D-2"}, key="ana-key")
        self.assertEqual((status, body["error"]["code"]), (403, "forbidden"))
        status, _, body = self.w.call("GET", self.w.path(f"berths/{self.w.a1['id']}"), key="other-staff-key")
        self.assertEqual((status, body["error"]["code"]), (404, "not_found"))
        status, headers, body = self.w.call("GET", self.w.path("berths"), key=None)
        self.assertEqual((status, body["error"]["code"]), (401, "unauthenticated"))
        self.assertIn("Bearer", headers["WWW-Authenticate"])

    def test_list_pages_newest_first_without_repeats(self):
        for i in range(3):
            self.create(code=f"E-{i}")
        seen, query = [], {"limit": "2"}
        while True:
            status, _, body = self.w.call("GET", self.w.path("berths"), query=query)
            self.assertEqual(status, 200, body)
            seen.extend(b["code"] for b in body["data"])
            if not body["next_cursor"]:
                break
            self.create(code=f"F-{len(seen)}")  # added while paging: must not shift later pages
            query = {"limit": "2", "cursor": body["next_cursor"]}
        self.assertEqual(seen, ["E-2", "E-1", "E-0", "B-1", "A-2", "A-1"])

    def test_list_parameters_are_checked(self):
        status, _, body = self.w.call("GET", self.w.path("berths"), query={"limit": "0", "colour": "x"})
        self.assertEqual(status, 422)
        self.assertEqual(codes(body), {("limit", "out_of_range"), ("colour", "unknown_parameter")})
        status, _, body = self.w.call("GET", self.w.path("berths"), query={"status": "closed"})
        self.assertEqual(body["data"], [])
        status, _, page = self.w.call("GET", self.w.path("berths"), query={"limit": "1"})
        status, _, body = self.w.call("GET", self.w.path("berths"),
                                      query={"limit": "1", "status": "active", "cursor": page["next_cursor"]})
        self.assertEqual(codes(body), {("cursor", "cursor_mismatch")})


if __name__ == "__main__":
    unittest.main()
