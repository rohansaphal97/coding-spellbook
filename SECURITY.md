# Security

## Report a problem

Do not open a public issue for a security problem. Use GitHub's private report form: on the repository page,
open **Security**, then **Report a vulnerability**. You will get a first answer within 7 days.

## Scope

- The hooks in `hooks/` and `scripts/hooks/`, which run on your machine during Claude Code sessions.
- The scripts in `scripts/` and `rules/install.sh`.
- The build: an item that is not byte-identical to its pinned upstream commit without a recorded reason.
- Secrets or personal data in the repository or its history.

If the problem is in an upstream item, report it to the upstream project too. NOTICE and
`catalog/sources.yaml` list each source.

## What the repository does to stay safe

- Each upstream item is copied from a pinned commit. `scripts/build.py --check` fails when a file differs
  from what the manifest and the pinned commit give.
- Each executable file is reviewed and listed in the manifest. The hooks written for this repo use only the
  Python standard library.
- CI runs the build check, a privacy scan and the gitleaks secret scanner on each push and pull request.
