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


def pick(records: list[dict], candidates: list[str], baseline: str, tokens, harmful) -> tuple[str, str]:
    """The tie rule: return (picked candidate, the step that decided it).

    1. "best score": the candidate with the best mean wins if it is separable from every other candidate.
    2. Otherwise the candidates that tie with it go on. "no harmful run": a candidate with a harmful run loses.
    3. "beats the baseline": a candidate separable above the baseline wins over one that is not.
    4. "fewest tokens": the lowest mean of tokens(record) over its runs.
    A step that would remove every candidate is skipped. The baseline is never picked.
    `tokens` and `harmful` take one run record, because the two eval runners store them differently.
    """
    def mean(cand: str) -> float:
        means = _case_means(records, cand)
        return math.fsum(means.values()) / len(means) if means else -1.0

    def runs(cand: str) -> list[dict]:
        return [r for r in records if r["candidate"] == cand]

    pool = [c for c in candidates if c != baseline and _case_means(records, c)]
    if not pool:
        raise ValueError("no candidate has a scored run")
    leader = max(pool, key=mean)  # max keeps the first of equal means: the order of candidates.yaml
    tied = [c for c in pool if c == leader or not separable(compare(records, leader, c))]
    if len(tied) == 1:
        return leader, "best score"
    steps = [
        ("no harmful run", lambda c: not any(harmful(r) for r in runs(c))),
        ("beats the baseline", lambda c: (lambda res: separable(res) and res["mean_diff"] > 0)(
            compare(records, c, baseline))),
    ]
    for name, keep in steps:
        kept = [c for c in tied if keep(c)]
        if kept:
            tied = kept
        if len(tied) == 1:
            return tied[0], name
    best = min(tied, key=lambda c: math.fsum(tokens(r) for r in runs(c)) / len(runs(c)))
    return best, "fewest tokens"
