# Changelog

## 1.2.0 (2026-12-29)

- The tie rule has a first step: a candidate with a harmful run loses a tie. No pick changed. `pick()` in
  `evals/stats.py` applies the rule, and each job summary prints the pick and the deciding step.
- The manifest check also flags unreviewed `.tsx` and `.jsx` files.
- New source: ponytail (MIT), pinned at c018488. Added `ponytail-debt` (read-only list of deferred
  shortcuts). The ponytail hooks and status panel are not included.
- New eval arm: the `ponytail` skill ran in all 5 job evals (90 runs). It is now the pick for API design and
  for deploy and CI: all candidates tied with the no-skill baseline, and ponytail used the fewest tokens. The
  old picks (pstack `principle-boundary-discipline`, ECC `deployment-patterns` + `docker-patterns`) stay in
  the plugin. Ponytail scored lower than the baseline on debugging, so that pick did not change.
- Two new job evals: code review and repo audit (6 cases each, 108 runs). Code review: the pick is ponytail
  `ponytail-review` (all candidates tied, fewest tokens); the ECC code-reviewer agent and `/code-review` stay.
  Repo audit: `improve` scored better than the baseline and stays the pick.
- Four team personas have new prompts, from the persona eval with a one-line baseline arm: software engineer
  and devops engineer use `ponytail`, code reviewer uses `ponytail-review` (best score, fewer false alarms),
  and performance engineer uses Addy `web-performance-auditor`. Five personas keep their prompts: the design
  engineer, product manager and researcher picks come from a source that this plugin does not include or from a
  private prompt, and the qa engineer and tech writer picks were scored on an older ECC text than this plugin
  pins. The tie rule never picks the no-skill baseline, so some picks score at or below it (tech writer 0.80
  against 0.82 in the team eval). The security engineer, maintainer and ML engineer picks did not change.

## 1.1.0 (2026-12-28)

- The tie rule has a new first step. When scores tie, a candidate that scores better than the no-skill
  baseline wins over one that does not. The fewest-tokens step applies only after that.
- Implementation planning: the pick is now pstack `architect` + `figure-it-out` (2 skills added). They
  scored better than the baseline, and the ECC candidate did not. The ECC `planner` agent and `/plan`
  command stay in the plugin, because other items use them. No eval runs changed.

## 1.0.1 (2026-12-28)

- The 4 read-only personas (code reviewer, security engineer, product manager, researcher) cannot run
  commands. Their description now tells Claude to put the diff in the request when the work is about code
  changes. Their instructions tell them to review that diff, or to say that the request gave none.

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
