"""Tests for the tie rule in evals/stats.py: pick() chooses the adopted candidate of a job eval."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "evals"))
import stats  # noqa: E402

CASES = [f"c{i}" for i in range(6)]


def runs(cand: str, scores: list[float], tokens: float = 100.0, harmful_case: str | None = None) -> list[dict]:
    """One run per case with the given score; `harmful_case` marks one run as harmful."""
    return [{"candidate": cand, "case": c, "score": s, "tokens": tokens, "harmful": c == harmful_case}
            for c, s in zip(CASES, scores)]


def pick(records: list[dict], cands: list[str]) -> tuple[str, str]:
    return stats.pick(records, cands, baseline="base", tokens=lambda r: r["tokens"],
                      harmful=lambda r: r["harmful"])


FLAT = [0.8] * 6
UP = [0.9, 0.95, 0.9, 0.85, 0.9, 0.95]  # clearly above FLAT on every case


class PickTest(unittest.TestCase):
    def test_separable_leader_wins_without_tie_steps(self) -> None:
        records = runs("base", FLAT) + runs("a", UP, tokens=500) + runs("b", FLAT, tokens=10)
        self.assertEqual(pick(records, ["a", "b"]), ("a", "best score"))

    def test_harmful_run_loses_a_tie(self) -> None:
        records = runs("base", FLAT) + runs("a", FLAT, tokens=10, harmful_case="c0") + runs("b", FLAT, tokens=50)
        self.assertEqual(pick(records, ["a", "b"]), ("b", "no harmful run"))

    def test_beating_the_baseline_wins_a_tie(self) -> None:
        # a beats the baseline; b ties with a (and with the baseline) and uses fewer tokens.
        b_scores = [1.0, 0.7, 1.0, 0.7, 0.9, 0.7]  # noisy: not separable from a or from the baseline
        records = runs("base", FLAT) + runs("a", UP, tokens=300) + runs("b", b_scores, tokens=10)
        a_vs_b = stats.compare(records, "a", "b")
        self.assertFalse(stats.separable(a_vs_b), "test setup: a and b must tie")
        self.assertEqual(pick(records, ["a", "b"]), ("a", "beats the baseline"))

    def test_fewest_tokens_breaks_the_rest(self) -> None:
        records = runs("base", FLAT) + runs("a", FLAT, tokens=300) + runs("b", FLAT, tokens=200)
        self.assertEqual(pick(records, ["a", "b"]), ("b", "fewest tokens"))

    def test_baseline_is_never_picked(self) -> None:
        records = runs("base", UP, tokens=1) + runs("a", FLAT, tokens=300)
        self.assertEqual(pick(records, ["a"])[0], "a")


if __name__ == "__main__":
    unittest.main()
