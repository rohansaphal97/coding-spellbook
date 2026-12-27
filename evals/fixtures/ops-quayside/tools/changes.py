"""Say which parts of the monorepo a change touches, for CI path filtering.

Writes `api=true|false`, `worker=true|false`, `docs=true|false` and `image=true|false` lines to the file
in $GITHUB_OUTPUT (or to stdout when it is not set), so a job can expose them as outputs.

On a pull_request event it lists the changed files with `git diff --name-only $BASE_SHA...HEAD`. That
needs the history of both commits in the checkout: run actions/checkout with `fetch-depth: 0`, or the
diff fails. BASE_SHA comes from the environment (github.event.pull_request.base.sha). On any other event
(push to main, tags) every output is true, so main always gets the full build.

Which paths count for which output is in PATHS below (the table in docs/ci-policy.rst is the same).
"""

from __future__ import annotations

import fnmatch
import os
import subprocess
import sys

PATHS = {
    "api": ["quayside/api/*", "quayside/core/*", "quayside/__init__.py", "requirements/api.lock",
            "tests/test_api.py", "tests/test_core.py"],
    "worker": ["quayside/worker/*", "quayside/core/*", "quayside/__init__.py", "requirements/worker.lock",
               "tests/test_worker.py", "tests/test_core.py"],
    "docs": ["docs/*", "web/*", "README.md"],
    "image": ["Dockerfile", "quayside/*", "requirements/*"],
}


def changed_files(base: str) -> list[str]:
    out = subprocess.run(["git", "diff", "--name-only", f"{base}...HEAD"], capture_output=True, text=True)
    if out.returncode != 0:
        sys.exit(f"changes.py: git diff {base}...HEAD failed (is the checkout shallow?): {out.stderr.strip()}")
    return [line for line in out.stdout.splitlines() if line]


def decide(files: list[str] | None) -> dict[str, bool]:
    if files is None:
        return {k: True for k in PATHS}
    return {k: any(fnmatch.fnmatch(f, p) for f in files for p in pats) for k, pats in PATHS.items()}


def main() -> int:
    if os.environ.get("GITHUB_EVENT_NAME") == "pull_request":
        base = os.environ.get("BASE_SHA")
        if not base:
            sys.exit("changes.py: BASE_SHA is not set")
        result = decide(changed_files(base))
    else:
        result = decide(None)
    lines = "".join(f"{k}={'true' if v else 'false'}\n" for k, v in result.items())
    target = os.environ.get("GITHUB_OUTPUT")
    if target:
        with open(target, "a", encoding="utf-8") as f:
            f.write(lines)
    sys.stdout.write(lines)
    return 0


if __name__ == "__main__":
    sys.exit(main())
