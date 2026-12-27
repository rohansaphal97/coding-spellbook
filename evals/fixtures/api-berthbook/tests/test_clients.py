import datetime as dt
import unittest

from clients.console import Console
from clients.legacy_app import OwnerApp
from clients.partner import PartnerClient
from clients.transport import FlakyTransport, InProcessTransport
from helpers import World


class ClientTests(unittest.TestCase):
    def setUp(self):
        self.w = World()
        self.t = InProcessTransport(self.w.app)
        self.m = self.w.marina["id"]

    def test_console_berth_round_trip(self):
        c = Console(self.t, "staff-key", self.m)
        berth = c.add_berth("G-1", 10, 3.5, 3000)
        self.assertEqual(c.change_berth(berth["id"], has_power=True)["has_power"], True)
        c.remove_berth(berth["id"])
        self.assertNotIn("G-1", [b["code"] for b in c.berths()])

    def test_owner_app(self):
        app = OwnerApp(self.t, "ana-key", self.m)
        boats = app.my_boats()
        self.assertEqual([b["name"] for b in boats], ["Tern"])
        new_id = app.register_boat("Gull", 7.0, 2.5, "NL-77")
        self.assertEqual(app.rename_boat(new_id, "Gull II")["name"], "Gull II")
        self.assertEqual(len(app.my_boats()), 2)

    def test_partner_lists_berths_and_books(self):
        p = PartnerClient(self.t, "partner-key", self.m)
        self.assertEqual(len(p.berths()), 3)
        today = self.w.store.today()
        b = p.book(self.w.a2["id"], (today + dt.timedelta(days=1)).isoformat(),
                   (today + dt.timedelta(days=3)).isoformat())
        self.assertEqual(p.booking(b["id"])["created_by"], "ptn_sail")

    def test_partner_booking_survives_a_lost_answer(self):
        p = PartnerClient(FlakyTransport(self.t, lose={1}), "partner-key", self.m)
        today = self.w.store.today()
        b = p.book(self.w.a2["id"], (today + dt.timedelta(days=1)).isoformat(),
                   (today + dt.timedelta(days=3)).isoformat())
        self.assertEqual([x["id"] for x in p.bookings()], [b["id"]])


if __name__ == "__main__":
    unittest.main()
