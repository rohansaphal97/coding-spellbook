Security policy
===============

Report problems to security@example.com. Do not open a public issue.

GitHub Actions rules
--------------------

These rules apply to every file in ``.github/workflows/``.

1. Pin every action that is not in this repository to a full 40-character
   commit SHA from the table below, with the version in a comment. Tags and
   branches (``@v4``, ``@main``) are not allowed.
2. Set ``permissions:`` explicitly and give only the scopes that are needed.
   ``write-all`` is not allowed.
3. Set ``timeout-minutes`` on every job.
4. Do not use ``pull_request_target`` for jobs that check out or run code from
   the pull request.
5. Do not put ``${{ github.event.* }}`` values or secrets directly in a
   ``run:`` script. Pass them through ``env:``.

Approved action versions
------------------------

=========================  ========  ========================================
Action                     Version   Commit SHA
=========================  ========  ========================================
actions/checkout           v4.2.2    fa45a1fb0fc258ccdde96f232a04b66d3ffd76da
actions/setup-python       v5.3.0    ce332c7f8ac47c5b2e156e945ec4adcac92899f5
actions/cache              v4.1.2    3b5c8d1e0a9f47e26c1d5b7a8e0f9c2d4b6a1e37
actions/upload-artifact    v4.4.3    4a843abdc0abdbdc5b5d093d6114abdf5fc3f52d
actions/download-artifact  v4.1.8    a26faa0286724051474de7143940c80056e8de4f
=========================  ========  ========================================
