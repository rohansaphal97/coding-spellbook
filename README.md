# coding-spellbook

Curated skills, agents and commands for Claude Code. For each job, the spellbook keeps the best item from
several open-source repos, copied unchanged from a pinned commit, with the evidence for each pick.

**Status:** work in progress, not ready for use. This repo is private until the v1 checks pass.

This is an independent project. It is not made or supported by Anthropic.

## Checks

    bash scripts/check.sh

The checks validate the plugin files, scan all files and the git history for personal data, and scan for
secrets with [gitleaks](https://github.com/gitleaks/gitleaks). CI runs the same checks on every push.

The private-terms check reads its list from a local file that git ignores (`.private-terms`, or the file in
`SPELLBOOK_PRIVATE_TERMS`). CI checks those terms only when the optional repo secret `SPELLBOOK_PRIVATE_TERMS`
is set, so run `scripts/check.sh` locally before you push.

## License

MIT for the files written for this repo (see LICENSE). Items copied from other repos keep their own licenses;
NOTICE will list each one.
