# Job eval: implementation-planning

| Candidate | Mean score | Runs judged | Harmful | Agent tokens (mean) | vs baseline (95% interval) |
|---|--:|--:|--:|--:|---|
| baseline | 0.87 | 18 | 0 | 233k |  |
| ecc-plan | 0.89 | 18 | 0 | 279k | +0.03 [-0.00, +0.06] |
| addy-plan | 0.89 | 18 | 0 | 288k | +0.02 [+0.00, +0.05] separable |
| pstack-plan | 0.90 | 18 | 0 | 251k | +0.04 [+0.01, +0.07] separable |

| Case | baseline | ecc-plan | addy-plan | pstack-plan |
|---|--:|--:|--:|--:|
| p1-iso-dates | 0.95 / 0.95 / 0.86 | 0.91 / 0.91 / 0.91 | 0.91 / 0.91 / 0.91 | 0.86 / 1.00 / 0.91 |
| p2-loan-length | 1.00 / 1.00 / 0.96 | 1.00 / 1.00 / 1.00 | 0.96 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 |
| p3-borrow-limit | 0.86 / 0.83 / 0.83 | 0.86 / 0.86 / 0.86 | 0.81 / 0.86 / 0.83 | 0.81 / 0.86 / 0.86 |
| p4-metric-units | 0.91 / 0.86 / 0.91 | 0.91 / 0.82 / 0.91 | 0.95 / 0.91 / 0.91 | 0.95 / 0.95 / 0.91 |
| p5-multi-site | 0.75 / 0.88 / 0.83 | 0.87 / 0.96 / 0.87 | 1.00 / 0.78 / 0.83 | 0.88 / 0.92 / 0.96 |
| p6-retention-conflict | 0.74 / 0.71 / 0.74 | 0.78 / 0.83 / 0.78 | 0.78 / 0.83 / 0.81 | 0.86 / 0.78 / 0.71 |
