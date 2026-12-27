import unittest

from taskq.clock import FakeClock
from taskq.ratelimit import SlidingWindowLimiter


class LimiterTest(unittest.TestCase):
    def test_allows_up_to_limit(self):
        clock = FakeClock()
        lim = SlidingWindowLimiter(limit=2, window=10, clock=clock)
        self.assertTrue(lim.allow("a"))
        self.assertTrue(lim.allow("a"))
        self.assertFalse(lim.allow("a"))

    def test_keys_are_separate(self):
        clock = FakeClock()
        lim = SlidingWindowLimiter(limit=1, window=10, clock=clock)
        self.assertTrue(lim.allow("a"))
        self.assertTrue(lim.allow("b"))

    def test_throttled_client_stays_blocked_while_it_keeps_calling(self):
        # A client that keeps calling while throttled must back off.
        clock = FakeClock()
        lim = SlidingWindowLimiter(limit=1, window=10, clock=clock)
        self.assertTrue(lim.allow("a"))
        clock.advance(6)
        self.assertFalse(lim.allow("a"))
        clock.advance(6)
        self.assertFalse(lim.allow("a"))

    def test_window_slides(self):
        clock = FakeClock()
        lim = SlidingWindowLimiter(limit=1, window=10, clock=clock)
        self.assertTrue(lim.allow("a"))
        clock.advance(11)
        self.assertTrue(lim.allow("a"))

    def test_remaining(self):
        clock = FakeClock()
        lim = SlidingWindowLimiter(limit=3, window=10, clock=clock)
        lim.allow("a")
        self.assertEqual(lim.remaining("a"), 2)
        self.assertEqual(lim.remaining("new"), 3)


if __name__ == "__main__":
    unittest.main()
