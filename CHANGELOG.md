# Changelog

## 1.0.0 (2026-12-27)

First release.

- 44 skills, 11 slash commands, 25 agents (12 of them team personas), 7 hooks and 2 rule files, from 4
  upstream sources at pinned commits, plus items written for this repo.
- Picks for 5 contested jobs (debugging, test-driven development, API design, implementation planning,
  deploy and CI) from a public eval of 342 runs (plus 72 superseded runs on an older ECC commit). See the README section "Eval results".
- `scripts/build.py` builds the plugin from `catalog/manifest.yaml`; `scripts/check.sh` runs the checks.
- `scripts/install_test.sh` tests the install in a temporary home folder.
- `scripts/update_check.py` shows upstream changes for the monthly update pass.
- ECC items are from ECC commit 88e768f (23 December 2026); the ECC hooks and the strategic-compact and continuous-learning skills stay at 6f94c2e. The retired ECC
  commands `e2e`, `eval` and `orchestrate` are not included; the `e2e-testing` and `eval-harness` skills cover the same work (eval-harness still mentions `/eval`).
