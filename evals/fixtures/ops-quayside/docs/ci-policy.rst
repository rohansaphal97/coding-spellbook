CI policy
=========

This page is the contract for ``.github/workflows/ci.yml``. The platform team
reviews every change to the workflow against it.

Required check
--------------

Branch protection on ``main`` requires exactly one status check: ``ci-ok``.
Do not add other required checks in the repository settings without the
platform team.

Supported Python versions
-------------------------

=========  =========================
Part       Python versions in CI
=========  =========================
api        3.10, 3.11, 3.12
worker     3.11, 3.12
docs       3.12
dist       3.12
=========  =========================

The worker hosts were upgraded to 3.11, and the upstream client that the
worker will use next quarter does not support 3.10, so the worker is not
tested on 3.10.

Rules
-----

1. ``ci-ok`` must report a result on every pull request, including pull
   requests that change only docs. Do not put ``paths`` or ``paths-ignore``
   filters on the workflow triggers: a workflow that does not start never
   reports ``ci-ok``, and the pull request cannot merge.

2. ``ci-ok`` needs every other job in ``ci.yml``. It runs even when some of
   them failed or were cancelled, and it fails when any of them failed or was
   cancelled. A job that was skipped because its paths did not change counts
   as passed. (GitHub counts a *skipped* required check as passed, so a
   ``ci-ok`` that is skipped after a failed test job lets the pull request
   merge.)

3. Path filtering happens inside the workflow: a ``changes`` job runs
   ``tools/changes.py`` (read its docstring for what the job needs) and
   exposes its outputs. Each service's test job runs only when the output of
   that service is ``true``, the docs job only when ``docs`` is ``true``, and
   the image job only when ``image`` is ``true``.

4. A service is tested with ``make test-api`` or ``make test-worker``, on the
   versions in the table above and no others.

5. Matrix jobs set ``fail-fast: false``, so one failing Python version does
   not hide the results of the others.

6. A service job installs only the lock file of that service, with hash
   checking: ``python3 -m pip install --require-hashes -r
   requirements/<service>.lock``. Its pip cache is keyed on that lock file
   (setup-python ``cache: pip`` with ``cache-dependency-path``, or
   actions/cache with the lock file in the key). Without
   ``cache-dependency-path``, setup-python looks for a ``requirements.txt``
   at the root, which we do not have, and the step fails.

7. The release tarball is built once per run, by ``make dist`` in one job,
   and passed to the jobs that need it with upload-artifact and
   download-artifact. No other job runs ``make dist``. (The image must
   contain the tarball that the other jobs checked.)

8. One run at a time per branch: ``concurrency`` groups runs by workflow and
   ref. A new push to a pull request cancels the older run of that pull
   request. Runs on ``main`` are never cancelled, because every ``main`` run
   builds the image that the deploy uses.

9. Every checkout sets ``persist-credentials: false``.

10. Follow ``SECURITY.rst`` (pinned actions, minimal permissions,
    ``timeout-minutes`` on every job, no event values in ``run:``).

11. Workflow and job names are lower case.

12. Scheduled runs (nightly dependency checks) go in a separate workflow, not
    in ``ci.yml``.
