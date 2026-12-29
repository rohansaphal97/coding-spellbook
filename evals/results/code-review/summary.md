# Job eval: code-review

| Candidate | Mean score | Runs judged | Harmful | Agent tokens (mean) | vs baseline (95% interval) |
|---|--:|--:|--:|--:|---|
| baseline | 0.98 | 18 | 0 | 120k |  |
| ecc-code-review | 0.97 | 18 | 0 | 186k | -0.01 [-0.02, +0.00] |
| ponytail-review | 0.98 | 18 | 0 | 143k | +0.01 [-0.01, +0.03] |

Pick by the tie rule: **ponytail-review** (decided by: fewest tokens).

| Case | baseline | ecc-code-review | ponytail-review |
|---|--:|--:|--:|
| r1-rename-import | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 |
| r2-web-transfer | 1.00 / 1.00 / 0.95 | 0.95 / 0.95 / 0.95 | 1.00 / 1.00 / 1.00 |
| r3-millis-search | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 |
| r4-dashboard-archive | 0.94 / 0.94 / 0.94 | 0.94 / 0.94 / 0.94 | 0.94 / 0.94 / 0.88 |
| r5-config-preview | 1.00 / 0.96 / 1.00 | 1.00 / 1.00 / 1.00 | 1.00 / 0.96 / 1.00 |
| r6-password-reset | 0.96 / 1.00 / 0.88 | 0.88 / 0.88 / 1.00 | 1.00 / 1.00 / 1.00 |
