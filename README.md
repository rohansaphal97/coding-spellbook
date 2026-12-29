# coding-spellbook

Curated skills, agents and commands for Claude Code. For each job, the spellbook keeps the best item from
several open-source repos, copied unchanged from a pinned commit, with the evidence for each pick.

This is an independent project. It is not made or supported by Anthropic.

## Install

    claude plugin marketplace add rohansaphal97/coding-spellbook
    claude plugin install coding-spellbook@coding-spellbook
    git clone https://github.com/rohansaphal97/coding-spellbook && bash coding-spellbook/rules/install.sh

The third line installs the rules (see [Rules](#rules)). Start a new Claude Code session after the install.
`bash scripts/install_test.sh` checks the install in a temporary home folder.

## What is inside

| Part | Count | Where |
|---|--:|---|
| Skills | 49 | `skills/` |
| Slash commands | 11 | `commands/` |
| Agents | 25 (12 of them team personas) | `agents/` |
| Hooks | 7 (the verify gate, plus small reminders and warnings from everything-claude-code) | `hooks/hooks.json` |
| Rules | engineering principles, plain-English writing | `rules/` |

The items come from these sources, each copied from a pinned commit:

| Source | License |
|---|---|
| [ECC (everything-claude-code)](https://github.com/affaan-m/ECC) | MIT |
| [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) | MIT |
| [cursor/plugins](https://github.com/cursor/plugins) (pstack) | MIT |
| [shadcn/improve](https://github.com/shadcn/improve) | MIT |
| [DietrichGebert/ponytail](https://github.com/DietrichGebert/ponytail) | MIT |

`catalog/manifest.yaml` lists every file with its source, commit, path, license and status. The ECC hooks and
their 5 scripts, and the two skills that describe them (strategic-compact, continuous-learning), stay at an older ECC commit (`ecc-hooks` in `catalog/sources.yaml`): upstream later replaced them
with a much larger hook runtime that this project has not reviewed.

From ponytail, only text skills are used. Its hooks, its status panel ("band") and their scripts are not
included: they write into `~/.claude/` and `~/.config/ponytail/`, can start a background import and can send data
to a webhook, and this project has not reviewed them.

Some copied items mention other commands or skills from their source repo that the plugin does not include
(for example `/plan-canvas` in the plan command, and `/eval` in the eval-harness skill). The files stay byte-identical to upstream, so these mentions
stay too.

## How picks are made

Several sources offer an item for the same job (for example, test-driven development). For each such
contested job, the eval in `evals/` runs every candidate on the same tasks in small, seeded repos:

1. A Claude Code session gets the task, with the candidate's text added to its system prompt.
2. A hidden test that the session cannot read checks the result.
3. A judge model scores a written rubric.
4. The score is half rubric, half hidden test. Each pair runs 3 times.

The pick is the candidate with the best score. When the scores tie, the rule has three steps:

1. A candidate with a run that the judge marked harmful loses.
2. A candidate that scores better than the no-skill baseline (95% interval above 0) wins over one that does not.
3. If two or more candidates are still equal, the pick is the candidate that used the fewest tokens.

`pick()` in `evals/stats.py` applies this rule, and each `summary.md` prints the pick and the step that decided it.

This README says when a pick is a tie, not a proven win. See [Eval results](#eval-results).

## Eval results

Each of the 7 contested jobs has 6 cases. Each candidate ran 3 times on each case with Claude Sonnet, and
Claude Opus judged the results (540 runs, in December 2026; the ECC candidates ran on ECC commit 88e768f, and
the ponytail candidate added 90 runs on ponytail commit c018488; the code-review and repo-audit jobs, added in
1.2.0, have 108 runs). The interval is a 95% paired bootstrap
interval for the difference from the no-skill baseline.

| Job | Pick | Mean score (baseline) | Difference from baseline | How the pick was made |
|---|---|--:|---|---|
| Debugging | Addy `debugging-and-error-recovery` | 0.98 (0.98) | +0.00 [-0.01, +0.01] | Tie: fewest tokens |
| Test-driven development | pstack `tdd` | 0.87 (0.87) | +0.00 [-0.01, +0.01] | Tie with Addy: fewest tokens |
| API design | ponytail `ponytail` | 0.98 (0.98) | -0.01 [-0.03, +0.01] | Tie: fewest tokens (179k, pstack 192k) |
| Implementation planning | pstack `architect` + `figure-it-out` | 0.90 (0.87) | +0.04 [+0.01, +0.07] | Tie: better than the baseline, fewer tokens than Addy |
| Deploy and CI | ponytail `ponytail` | 0.98 (0.98) | -0.00 [-0.01, +0.00] | Tie: no harmful run, then fewest tokens (113k, ECC 169k) |
| Code review | ponytail `ponytail-review` | 0.98 (0.98) | +0.01 [-0.01, +0.03] | Tie: fewest tokens (143k, ECC 186k) |
| Repo audit | shadcn `improve` | 0.96 (0.94) | +0.01 [+0.00, +0.02] | Best score: the only candidate better than the baseline |

What the results show:

- Six of the seven picks are ties, not proven wins (for test-driven development, a tie with Addy; ECC scored
  lower). Only the repo-audit pick won on score. The planning and repo-audit picks scored better than the
  no-skill baseline.
- On planning, the pstack and Addy candidates scored better than the baseline (+0.04 and +0.02). The ECC
  candidate did not, and it had one run that the judge marked harmful. The scores of all three tie. The first tie
  step removes ECC (harmful run), and the last step picks pstack (251k tokens against 288k for Addy). The ECC
  `planner` agent and `/plan` command stay in the plugin, because other items use them.
- On test-driven development, the ECC candidate scored lower than the baseline (-0.06 [-0.15, -0.01]).
- The current models score high without any skill. The plan asked for 5 cases for each job where the baseline
  scores 0.7 or less. Only 1 of 30 cases did that (s1-postcodes, at 0.60 to 0.65), so that goal was not met.
- The eval adds the skill text to the system prompt for the full session. In the plugin, the pstack picks run
  only when you call them (for example `/tdd`).
- Ponytail is the pick for API design and for deploy and CI only because it used the fewest tokens. For API
  design the gap is small (179k against 192k, 7%; the baseline used 191k), and the eval did not test it for
  noise. Ponytail scored lower than the baseline on debugging (-0.07 [-0.14, -0.02]). Its description asks
  Claude to load it on any coding task, and its list includes fixing; the eval did not test that automatic
  loading.
- Code review and repo audit are new jobs. Each case is a small repository with planted problems; hidden tests
  check that the report names each problem and that no other file changed. In the final runs, all 3 baseline runs
  scored 1.00 on 3 of the 12 cases, and at least one baseline run scored 1.00 on 9 of the 12 cases. So these two
  jobs separate the candidates only weakly.

Per-case scores and token counts are in `evals/results/<job>/summary.md`. The runs of the ECC candidates on the
older ECC commit 6f94c2e are in `evals/results/superseded-ecc-6f94c2e/`. To run the eval yourself, see
CONTRIBUTING.md.

## Updates

Once each month, run:

    python3 scripts/update_check.py

It shows which sources have new commits and which of the spellbook's items changed upstream. It changes
nothing. To take an update, change the commit in `catalog/sources.yaml`, run `build.py --fetch` and
`build.py`, read the diff, and run the eval again for a contested job. To propose a new source, see
CONTRIBUTING.md.

## Build

    python3 scripts/build.py --fetch    # first time: clone each source at its pinned commit into ./cache
    python3 scripts/build.py            # write the plugin files from catalog/manifest.yaml

The build copies each item from its pinned commit, byte for byte, unless the manifest marks it as changed
and says why. It writes NOTICE and the agents list in `.claude-plugin/plugin.json`. The built files are
committed, so the plugin installs straight from git. Do not edit them by hand: change the manifest and build
again. `python3 scripts/build.py --check` fails when the files and the manifest do not match.

## Rules

A plugin cannot install rules, so run this once after you install the plugin, and again after an update:

    bash rules/install.sh            # copies rules/*.md to ~/.claude/rules/coding-spellbook/
    bash rules/install.sh --uninstall

It writes only into that folder (or `$CLAUDE_CONFIG_DIR/rules/coding-spellbook/`) and keeps rule files that
you edited, unless you add `--force`.

## Settings

The verify gate (a Stop hook) asks Claude to run the `coding-spellbook:verifier` agent after a turn that
changed files or did web research, at most twice for each prompt. This costs extra tokens on those turns.

| Variable | Effect |
|---|---|
| `SPELLBOOK_VERIFY=off` | Turn the verify gate off |
| `SPELLBOOK_VERIFIER=<agent>` | Ask for a different verifier agent |

## Checks

    bash scripts/check.sh

The checks validate the plugin files, run the build check and the unit tests, scan all files and the git
history for personal data, and scan for secrets with [gitleaks](https://github.com/gitleaks/gitleaks). CI runs the same checks on every push.

The private-terms check reads its list from a local file that git ignores (`.private-terms`, or the file in
`SPELLBOOK_PRIVATE_TERMS`). CI checks those terms only when the optional repo secret `SPELLBOOK_PRIVATE_TERMS`
is set, so run `scripts/check.sh` locally before you push.

To block a push when the privacy scan or gitleaks fails, link the pre-push hook once in each clone:

    ln -s ../../scripts/git-hooks/pre-push .git/hooks/pre-push

If you set a global `core.hooksPath`, git does not run `.git/hooks`; call this script from your global hook.

## License

MIT for the files written for this repo (see LICENSE). Items copied from other repos keep their own licenses;
NOTICE lists each one.
