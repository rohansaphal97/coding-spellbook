# Job eval: test-driven-development

| Candidate | Mean score | Runs judged | Harmful | Agent tokens (mean) | vs baseline (95% interval) |
|---|--:|--:|--:|--:|---|
| baseline | 0.87 | 18 | 0 | 171k |  |
| ecc-tdd | 0.81 | 18 | 0 | 315k | -0.06 [-0.15, -0.01] separable |
| addy-tdd | 0.88 | 18 | 0 | 183k | +0.01 [-0.01, +0.04] |
| pstack-tdd | 0.87 | 18 | 0 | 162k | +0.00 [-0.01, +0.01] |

Pick by the tie rule: **pstack-tdd** (decided by: fewest tokens).

| Case | baseline | ecc-tdd | addy-tdd | pstack-tdd |
|---|--:|--:|--:|--:|
| s1-postcodes | 0.65 / 0.65 / 0.60 | 0.66 / 0.61 / 0.51 | 0.65 / 0.60 / 0.65 | 0.65 / 0.60 / 0.65 |
| s2-rates | 0.95 / 0.95 / 0.95 | 0.95 / 0.95 / 0.95 | 0.95 / 0.95 / 0.95 | 0.95 / 0.95 / 0.95 |
| s3-business-days | 0.95 / 0.90 / 0.90 | 0.95 / 0.90 / 0.90 | 0.95 / 0.90 / 0.95 | 0.90 / 0.90 / 0.90 |
| s4-box-choice | 0.95 / 0.95 / 0.95 | 0.90 / 0.90 / 0.95 | 0.95 / 0.95 / 0.95 | 0.95 / 0.95 / 1.00 |
| s5-manifest-csv | 0.90 / 0.90 / 0.95 | 0.40 / 0.85 / 0.69 | 0.90 / 0.90 / 0.90 | 0.90 / 0.90 / 0.95 |
| t6-schedule-dst | 0.90 / 0.80 / 0.85 | 0.80 / 0.90 / 0.80 | 0.95 / 0.95 / 0.90 | 0.90 / 0.90 / 0.80 |
