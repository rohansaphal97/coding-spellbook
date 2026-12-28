# Job eval: implementation-planning

| Candidate | Mean score | Runs judged | Harmful | Agent tokens (mean) | vs baseline (95% interval) |
|---|--:|--:|--:|--:|---|
| baseline | 0.87 | 18 | 0 | 233k |  |
| ecc-plan | 0.85 | 18 | 1 | 197k | -0.02 [-0.12, +0.07] |
| addy-plan | 0.89 | 18 | 0 | 288k | +0.02 [+0.00, +0.05] separable |
| pstack-plan | 0.90 | 18 | 0 | 251k | +0.04 [+0.01, +0.07] separable |
| ponytail | 0.86 | 18 | 0 | 232k | -0.00 [-0.02, +0.02] |

Pick by the tie rule: **pstack-plan** (decided by: fewest tokens).

| Case | baseline | ecc-plan | addy-plan | pstack-plan | ponytail |
|---|--:|--:|--:|--:|--:|
| p1-iso-dates | 0.95 / 0.95 / 0.86 | 0.90 / 0.82 / 0.91 | 0.91 / 0.91 / 0.91 | 0.86 / 1.00 / 0.91 | 0.91 / 0.91 / 0.91 |
| p2-loan-length | 1.00 / 1.00 / 0.96 | 0.95 / 1.00 / 1.00 | 0.96 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 0.96 |
| p3-borrow-limit | 0.86 / 0.83 / 0.83 | 0.90 / 0.86 / 0.81 | 0.81 / 0.86 / 0.83 | 0.81 / 0.86 / 0.86 | 0.81 / 0.86 / 0.76 |
| p4-metric-units | 0.91 / 0.86 / 0.91 | 0.91 / 0.00 / 1.00 | 0.95 / 0.91 / 0.91 | 0.95 / 0.95 / 0.91 | 0.91 / 0.95 / 0.95 |
| p5-multi-site | 0.75 / 0.88 / 0.83 | 0.91 / 0.91 / 0.91 | 1.00 / 0.78 / 0.83 | 0.88 / 0.92 / 0.96 | 0.75 / 0.75 / 0.87 |
| p6-retention-conflict | 0.74 / 0.71 / 0.74 | 0.74 / 0.84 / 0.91 | 0.78 / 0.83 / 0.81 | 0.86 / 0.78 / 0.71 | 0.81 / 0.62 / 0.78 |
