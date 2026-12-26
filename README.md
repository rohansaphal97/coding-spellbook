# coding-spellbook

Curated skills, agents and commands for Claude Code. For each job, the spellbook keeps the best item from
several open-source repos, copied unchanged from a pinned commit, with the evidence for each pick.

**Status:** work in progress, not ready for use. This repo is private until the v1 checks pass.

This is an independent project. It is not made or supported by Anthropic.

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
