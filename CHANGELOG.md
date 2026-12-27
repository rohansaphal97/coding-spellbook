# Changelog

## 1.0.0 (2026-12-27)

First release.

- 46 skills, 14 slash commands, 25 agents (12 of them team personas), 7 hooks and 2 rule files, from 4
  upstream sources at pinned commits, plus items written for this repo.
- Picks for 5 contested jobs (debugging, test-driven development, API design, implementation planning,
  deploy and CI) from a public eval of 342 runs. See the README section "Eval results".
- `scripts/build.py` builds the plugin from `catalog/manifest.yaml`; `scripts/check.sh` runs the checks.
- `scripts/install_test.sh` tests the install in a temporary home folder.
- `scripts/update_check.py` shows upstream changes for the monthly update pass.
