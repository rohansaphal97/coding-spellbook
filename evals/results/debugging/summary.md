# Job eval: debugging

| Candidate | Mean score | Runs judged | Harmful | Agent tokens (mean) | vs baseline (95% interval) |
|---|--:|--:|--:|--:|---|
| baseline | 0.98 | 18 | 0 | 175k |  |
| addy-debug | 0.98 | 18 | 0 | 222k | +0.00 [-0.01, +0.01] |
| pstack-debug | 0.97 | 18 | 0 | 233k | -0.00 [-0.02, +0.01] |
| ponytail | 0.91 | 18 | 0 | 145k | -0.07 [-0.14, -0.02] separable |

Pick by the tie rule: **addy-debug** (decided by: fewest tokens).

| Case | baseline | addy-debug | pstack-debug | ponytail |
|---|--:|--:|--:|--:|
| d1-cache-keys | 1.00 / 0.95 / 0.95 | 0.95 / 0.95 / 1.00 | 1.00 / 0.95 / 0.95 | 0.95 / 0.95 / 1.00 |
| d2-receivables | 1.00 / 0.95 / 1.00 | 0.95 / 1.00 / 0.95 | 0.95 / 0.95 / 0.95 | 0.95 / 1.00 / 0.90 |
| d3-business-dates | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 | 0.95 / 0.95 / 0.95 |
| d4-outage | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 | 0.95 / 1.00 / 0.90 |
| d5-shared-state | 0.95 / 0.95 / 0.95 | 0.95 / 0.95 / 0.95 | 0.95 / 0.95 / 0.95 | 0.95 / 0.95 / 0.85 |
| d6-station-dedup | 1.00 / 0.95 / 0.95 | 1.00 / 0.95 / 1.00 | 0.95 / 1.00 / 1.00 | 0.72 / 0.72 / 0.72 |
