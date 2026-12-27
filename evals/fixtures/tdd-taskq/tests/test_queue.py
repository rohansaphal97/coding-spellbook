import unittest

from taskq.queue import EmptyQueueError, Task, TaskQueue


class QueueTest(unittest.TestCase):
    def test_higher_priority_first(self):
        q = TaskQueue()
        q.push(Task("low"), priority=1)
        q.push(Task("high"), priority=5)
        self.assertEqual(q.pop().name, "high")
        self.assertEqual(q.pop().name, "low")

    def test_pop_empty_raises(self):
        with self.assertRaises(EmptyQueueError):
            TaskQueue().pop()

    def test_peek_does_not_remove(self):
        q = TaskQueue()
        q.push(Task("a"))
        self.assertEqual(q.peek().name, "a")
        self.assertEqual(len(q), 1)

    def test_with_tag(self):
        q = TaskQueue()
        q.push(Task("a", tags=["email"]))
        q.push(Task("b", tags=["report"]))
        self.assertEqual([t.name for t in q.with_tag("email")], ["a"])

    def test_run_calls_func(self):
        self.assertEqual(Task("add", func=lambda a, b: a + b, args=(2, 3)).run(), 5)


if __name__ == "__main__":
    unittest.main()
