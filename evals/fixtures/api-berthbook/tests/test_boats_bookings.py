import datetime as dt
import unittest

from helpers import World


class BoatTests(unittest.TestCase):
    def setUp(self):
        self.w = World()

    def test_owner_sees_own_boats(self):
        status, _, body = self.w.call("GET", self.w.path("boats"), key="ana-key")
        self.assertEqual(status, 200, body)
        self.assertEqual([b["name"] for b in body["boats"]], ["Tern"])
        self.assertEqual((body["page"], body["total"]), (1, 1))

    def test_owner_registers_boat(self):
        status, _, body = self.w.call("POST", self.w.path("boats"),
                                      {"name": "Kittiwake", "length": 8.5, "beam": 2.9, "registration": "nl-9"},
                                      key="ana-key")
        self.assertEqual(status, 201, body)
        self.assertEqual((body["owner_id"], body["registration"]), (self.w.ana["id"], "NL-9"))

    def test_replace_boat(self):
        path = self.w.path(f"boats/{self.w.tern['id']}")
        status, _, body = self.w.call("PUT", path, {"name": "Tern II", "length": 9.8, "beam": 3.3,
                                                    "registration": "NL-4471"}, key="ana-key")
        self.assertEqual((status, body["name"]), (200, "Tern II"))


class BookingTests(unittest.TestCase):
    def setUp(self):
        self.w = World()
        self.today = self.w.store.today()

    def book(self, berth, arrival, departure, key="staff-key", boat=None, headers=None):
        body = {"berth_id": berth["id"], "arrival": arrival.isoformat(), "departure": departure.isoformat()}
        body["boat_id"] = (boat or self.w.tern)["id"]
        return self.w.call("POST", self.w.path("bookings"), body, key=key, headers=headers)

    def test_book_and_price(self):
        status, _, body = self.book(self.w.a1, self.today + dt.timedelta(days=2), self.today + dt.timedelta(days=5))
        self.assertEqual(status, 201, body)
        self.assertEqual(body["price"], {"amount_minor": 3 * 3900, "currency": "EUR"})
        self.assertEqual(body["nights"], 3)

    def test_overlap_is_refused_but_back_to_back_is_fine(self):
        d = lambda n: self.today + dt.timedelta(days=n)  # noqa: E731
        self.assertEqual(self.book(self.w.a1, d(2), d(5))[0], 201)
        status, _, body = self.book(self.w.a1, d(4), d(6))
        self.assertEqual((status, body["error"]["code"]), (409, "berth_unavailable"))
        self.assertEqual(self.book(self.w.a1, d(5), d(7))[0], 201)

    def test_owner_sees_own_bookings_and_staff_checks_in(self):
        d = lambda n: self.today + dt.timedelta(days=n)  # noqa: E731
        _, _, mine = self.book(self.w.a1, d(0), d(2), key="ana-key")
        self.book(self.w.a2, d(0), d(2), boat=self.w.puffin)
        status, _, body = self.w.call("GET", self.w.path("bookings"), key="ana-key")
        self.assertEqual([b["id"] for b in body["bookings"]], [mine["id"]])
        status, _, body = self.w.call("POST", self.w.path(f"bookings/{mine['id']}/check-in"))
        self.assertEqual((status, body["status"]), (200, "checked_in"))
        status, _, body = self.w.call("POST", self.w.path(f"bookings/{mine['id']}/check-in"))
        self.assertEqual((status, body["error"]["code"]), (409, "invalid_state"))


class InvoiceTests(unittest.TestCase):
    def test_owner_reads_own_invoice(self):
        w = World()
        inv = w.store.add_invoice(w.marina["id"], w.ana["id"], None, "open", w.store.now(),
                                  w.store.today() + dt.timedelta(days=30), 12345)
        status, _, body = w.call("GET", w.path(f"invoices/{inv['id']}"), key="ana-key")
        self.assertEqual((status, body["total_eur"]), (200, 123.45))


if __name__ == "__main__":
    unittest.main()
