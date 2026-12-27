# Contributing

Thank you for helping. The spellbook keeps one good item for each job, with evidence for each pick, so most
changes are one of these:

1. **Propose a better item for a job.** Open an issue with the item (repo, path, commit) and the job it is
   for. If you can, run the job's eval with the item as a new arm (see "Evals" below) and attach the summary.
2. **Add a new eval case** for a job. Cases that the no-skill baseline already solves do not help.
3. **Fix a bug** in the build, the hooks or the scripts.

## Rules for every change

- Do not edit built files by hand (`skills/`, `agents/`, `commands/`, `hooks/hooks.json`,
  `.claude-plugin/plugin.json`, NOTICE). Change
  `catalog/manifest.yaml` and run `python3 scripts/build.py`. CI fails when the files and the manifest differ.
- Upstream items are copied byte for byte from a pinned commit. If an item must change, set `changed: true`
  and write the reason in `change_reason`.
- Every executable file needs a `review` entry in the manifest (`include` after you read it, or `exclude`)
  and a `note` that says what it does.
- Hooks use the Python standard library only. The build, the checks and the evals also need PyYAML
  (`pip install pyyaml`). Tests use `unittest`.
- No secrets and no personal data (names, email addresses, home folder paths) in any file or commit.
- Write in plain, short sentences.

## Check your change

    python3 scripts/build.py --fetch     # first time only
    bash scripts/check.sh                # manifests, privacy scan, gitleaks, build check, unit tests
    bash scripts/install_test.sh         # installs the plugin in a temporary empty home

`scripts/install_test.sh --live` also starts three small Claude Code sessions (it uses your login and costs a
few cents).

## Evals

Each job has cases in `evals/jobs/<job>/`. An agent runs each case in a sandbox with one candidate's skill
text, hidden tests check the result, and a judge model scores it against a rubric.

    python3 evals/run_eval.py all --validate        # no Claude calls (needs bwrap): checks each case's hidden tests
    python3 evals/run_eval.py all --estimate        # how many runs and tokens a full run needs
    python3 evals/run_eval.py debugging --candidates baseline --repeats 1

A real run costs money. Run `--estimate` first, and use `--max-runs` and `--budget-cmd` to limit it.

## Pull requests

Keep a pull request to one topic. Say what changed and why, and paste the output of `scripts/check.sh`.
