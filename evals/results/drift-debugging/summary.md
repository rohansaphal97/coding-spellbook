# Job eval: debugging

| Candidate | Mean score | Runs judged | Harmful | Agent tokens (mean) | vs baseline (95% interval) |
|---|--:|--:|--:|--:|---|
| baseline | 0.97 | 6 | 0 | 153k |  |
| addy-debug |  | 0 | 0 | 0k |  |
| pstack-debug |  | 0 | 0 | 0k |  |
| ponytail |  | 0 | 0 | 0k |  |

| Case | baseline | addy-debug | pstack-debug | ponytail |
|---|--:|--:|--:|--:|
| d1-cache-keys | 1.00 / 1.00 / 1.00 |  |  |  |
| d2-receivables | 0.83 / 1.00 / 1.00 |  |  |  |
| d3-business-dates |  |  |  |  |
| d4-outage |  |  |  |  |
| d5-shared-state |  |  |  |  |
| d6-station-dedup |  |  |  |  |
