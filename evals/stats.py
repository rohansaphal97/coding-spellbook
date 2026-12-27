"""Paired comparison of two arms of a job eval (percentile bootstrap over cases). Standard library only."""

from __future__ import annotations

import math
import random

SEED = 20261224
RESAMPLES = 10000
TOLERANCE = 1e-9  # scores are in [0, 1]; a smaller value is float rounding, not a difference


def _case_means(records: list[dict], candidate: str) -> dict[str, float]:
    """Mean score per case over the repeats. Runs without a score are left out."""
    by_case: dict[str, list[float]] = {}
    for r in records:
        if r["candidate"] == candidate and r.get("score") is not None:
            by_case.setdefault(r["case"], []).append(r["score"])
    return {case: math.fsum(v) / len(v) for case, v in by_case.items()}


def compare(records: list[dict], a: str, b: str, resamples: int = RESAMPLES, seed: int = SEED) -> dict:
    """Mean of (a - b) over the cases that both have, with a percentile bootstrap 95% interval over cases.

    Returns {"mean_diff", "low", "high", "cases"}. With no common case all but `cases` are None. With one
    case there is no spread to resample, so `low` and `high` are None.
    """
    ma, mb = _case_means(records, a), _case_means(records, b)
    diffs = [ma[c] - mb[c] for c in sorted(ma.keys() & mb.keys())]  # sorted: record order must not matter
    n = len(diffs)
    out = {"mean_diff": math.fsum(diffs) / n if n else None, "low": None, "high": None, "cases": n}
    if n >= 2:
        rng = random.Random(seed)
        means = sorted(math.fsum(rng.choices(diffs, k=n)) / n for _ in range(resamples))
        tail = int(0.025 * resamples)
        out["low"], out["high"] = means[tail], means[resamples - 1 - tail]
    return out


def separable(result: dict) -> bool:
    """True only if there is an interval and it does not contain 0."""
    if result["low"] is None:
        return False
    return result["low"] > TOLERANCE or result["high"] < -TOLERANCE
