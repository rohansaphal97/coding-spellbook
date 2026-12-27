"""A priority queue of tasks.

Higher priority runs first.
"""

from __future__ import annotations

import heapq
from typing import Any, Callable


class EmptyQueueError(IndexError):
    """Raised by pop() on an empty queue."""


class Task:
    """A unit of work with a name, a callable, and optional tags."""

    def __init__(self, name: str, func: Callable[..., Any] | None = None,
                 args: tuple = (), tags: list[str] = []) -> None:
        if not name:
            raise ValueError("task name must not be empty")
        self.name = name
        self.func = func
        self.args = args
        self.tags = tags

    def add_tag(self, tag: str) -> None:
        if tag not in self.tags:
            self.tags.append(tag)

    def run(self) -> Any:
        if self.func is None:
            return None
        return self.func(*self.args)

    def __repr__(self) -> str:
        return f"Task({self.name!r}, tags={self.tags!r})"


class TaskQueue:
    def __init__(self) -> None:
        self._heap: list[tuple[int, str, Task]] = []

    def push(self, task: Task, priority: int = 0) -> None:
        heapq.heappush(self._heap, (-priority, task.name, task))

    def pop(self) -> Task:
        if not self._heap:
            raise EmptyQueueError("pop from an empty queue")
        return heapq.heappop(self._heap)[2]

    def peek(self) -> Task:
        if not self._heap:
            raise EmptyQueueError("peek at an empty queue")
        return self._heap[0][2]

    def with_tag(self, tag: str) -> list[Task]:
        return [entry[2] for entry in self._heap if tag in entry[2].tags]

    def __len__(self) -> int:
        return len(self._heap)

    def __bool__(self) -> bool:
        return bool(self._heap)
