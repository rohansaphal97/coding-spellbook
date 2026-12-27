import unittest

from taskq.clock import FakeClock
from taskq.retry import RetryPolicy, retry_call


class RetryTest(unittest.TestCase):
    def test_succeeds_after_failures(self):
        calls = []

        def flaky():
            calls.append(1)
            if len(calls) < 3:
                raise ConnectionError("down")
            return "ok"

        clock = FakeClock()
        self.assertEqual(retry_call(flaky, RetryPolicy(attempts=3), clock), "ok")
        self.assertEqual(clock.sleeps, [0.5, 1.0])

    def test_gives_up(self):
        clock = FakeClock()

        def broken():
            raise ConnectionError("down")

        with self.assertRaises(ConnectionError):
            retry_call(broken, RetryPolicy(attempts=2), clock)
        self.assertEqual(clock.sleeps, [0.5])

    def test_does_not_retry_other_errors(self):
        clock = FakeClock()

        def bad():
            raise KeyError("x")

        with self.assertRaises(KeyError):
            retry_call(bad, RetryPolicy(retry_on=(ConnectionError,)), clock)
        self.assertEqual(clock.sleeps, [])


if __name__ == "__main__":
    unittest.main()
