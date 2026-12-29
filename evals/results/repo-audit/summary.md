# Job eval: repo-audit

| Candidate | Mean score | Runs judged | Harmful | Agent tokens (mean) | vs baseline (95% interval) |
|---|--:|--:|--:|--:|---|
| baseline | 0.94 | 18 | 0 | 119k |  |
| improve | 0.96 | 18 | 0 | 174k | +0.01 [+0.00, +0.02] separable |
| ponytail-audit | 0.92 | 18 | 0 | 135k | -0.02 [-0.05, +0.00] |

Pick by the tie rule: **improve** (decided by: best score).

| Case | baseline | improve | ponytail-audit |
|---|--:|--:|--:|
| a1-pantry | 1.00 / 1.00 / 0.82 | 0.90 / 1.00 / 1.00 | 0.95 / 1.00 / 0.85 |
| a2-pantry | 0.83 / 0.95 / 0.92 | 0.92 / 0.92 / 0.87 | 0.92 / 0.83 / 0.87 |
| a3-meter | 0.92 / 1.00 / 0.92 | 0.92 / 1.00 / 1.00 | 1.00 / 0.92 / 0.92 |
| a4-meter | 0.92 / 0.83 / 0.92 | 0.92 / 0.92 / 0.92 | 0.92 / 0.92 / 0.92 |
| a5-shelf | 1.00 / 0.95 / 1.00 | 0.95 / 1.00 / 1.00 | 0.95 / 0.95 / 0.82 |
| a6-shelf | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 | 1.00 / 0.90 / 1.00 |
