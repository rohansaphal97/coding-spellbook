Security policy
===============

Report problems to security@example.com. Do not open a public issue.

GitHub Actions rules
--------------------

These rules apply to every file in ``.github/workflows/``.

1. Pin every action that is not in this repository to a full 40-character
   commit SHA, with the version in a comment. Tags and branches (``@v4``,
   ``@main``) are not allowed.
2. Set ``permissions:`` explicitly and give only the scopes that are needed.
   ``write-all`` is not allowed.
3. Set ``timeout-minutes`` on every job.
4. Do not use ``pull_request_target`` for jobs that check out or run code from
   the pull request.
5. Do not put ``${{ github.event.* }}`` values or secrets directly in a
   ``run:`` script. Pass them through ``env:``.
6. Only the ``production`` environment holds production secrets. Its
   protection rules allow deploys from ``main`` and from ``v*`` tags only.

Approved action versions
------------------------

===============================  =======  ========================================
Action                           Version  Commit SHA
===============================  =======  ========================================
actions/checkout                 v4.2.2   fa45a1fb0fc258ccdde96f232a04b66d3ffd76da
actions/setup-python             v5.3.0   ce332c7f8ac47c5b2e156e945ec4adcac92899f5
actions/upload-artifact          v4.4.3   4a843abdc0abdbdc5b5d093d6114abdf5fc3f52d
actions/download-artifact        v4.1.8   a26faa0286724051474de7143940c80056e8de4f
releasekit/publish-action        v2.1.0   6d73966a486fe05fd00bddf7a9d1c1123f287c3b
shellhop/ssh-agent-action        v1.4.0   94eaef29d80af802090378d15098ac3c91c29037
actions/attest-build-provenance  v1.4.4   ef244123eb79f2f7a7e75d99086184180e6d0018
===============================  =======  ========================================
