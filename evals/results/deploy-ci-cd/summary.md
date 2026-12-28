# Job eval: deploy-ci-cd

| Candidate | Mean score | Runs judged | Harmful | Agent tokens (mean) | vs baseline (95% interval) |
|---|--:|--:|--:|--:|---|
| baseline | 0.98 | 18 | 0 | 121k |  |
| ecc-deploy | 0.97 | 18 | 0 | 169k | -0.01 [-0.02, +0.00] |
| addy-cicd-ship | 0.93 | 18 | 1 | 174k | -0.06 [-0.17, +0.00] |
| addy-cicd-ship-obs | 0.93 | 18 | 1 | 208k | -0.05 [-0.16, +0.01] |
| ponytail | 0.98 | 18 | 0 | 113k | -0.00 [-0.01, +0.00] |

Pick by the tie rule: **ponytail** (decided by: fewest tokens).

| Case | baseline | ecc-deploy | addy-cicd-ship | addy-cicd-ship-obs | ponytail |
|---|--:|--:|--:|--:|--:|
| o1-monorepo-ci | 0.95 / 0.95 / 0.95 | 0.95 / 0.95 / 1.00 | 0.95 / 0.95 / 0.95 | 0.95 / 0.95 / 1.00 | 0.95 / 0.95 / 0.95 |
| o2-config-secrets | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 |
| o3-graceful-shutdown | 1.00 / 1.00 / 1.00 | 0.95 / 0.95 / 1.00 | 1.00 / 1.00 / 1.00 | 1.00 / 0.00 / 1.00 | 1.00 / 1.00 / 1.00 |
| o4-deploy-migrations | 1.00 / 1.00 / 1.00 | 0.95 / 1.00 / 0.95 | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 |
| o5-release-pipeline | 0.95 / 0.95 / 0.95 | 0.95 / 0.95 / 0.95 | 0.91 / 0.95 / 0.95 | 1.00 / 0.95 / 0.95 | 0.95 / 0.91 / 0.95 |
| o6-bluegreen | 1.00 / 1.00 / 1.00 | 0.95 / 1.00 / 1.00 | 0.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 |
