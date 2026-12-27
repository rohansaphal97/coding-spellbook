Release policy
==============

How a seedvault release is made, signed, published and deployed. The
workflows in ``.github/workflows/`` must follow this page and
``SECURITY.rst``.

Rules
-----

1. A release starts only from a pushed tag ``vMAJOR.MINOR.PATCH``, or
   ``vMAJOR.MINOR.PATCH-rc.N`` for a release candidate. Branch pushes, pull
   requests, schedules and manual runs (``workflow_dispatch``) never start
   ``release.yml``.

2. The tag must match the code: the version in the tag (without the ``v``
   and without an ``-rc.N`` suffix) must equal ``__version__`` in
   ``seedvault/__init__.py``. A mismatch fails the run before anything is
   built.

3. The unit tests pass before anything is built.

4. Build once: ``make package`` runs exactly once per release, in one job.
   Every later job (sign, publish, deploy) downloads that tarball as an
   artifact. Nothing rebuilds it, the deploy included: the server must get
   the bytes that were signed.

5. Signing happens in its own job, the only job that can read
   ``SIGNING_KEY``. The key reaches the script through ``env:``, is written
   to a temporary file that only the runner user can read, and is removed
   when the step ends, also on failure. It is never printed, hashed or
   traced (no ``set -x``).

6. Each release publishes ``SHA256SUMS``, the sha256 sums of the tarball and
   of its ``.sig`` file, next to them.

7. Provenance: the tarball is attested with
   ``actions/attest-build-provenance``. Only the job that attests gets
   ``id-token: write`` and ``attestations: write``.

8. Permissions: ``contents: read`` by default. Only the job that publishes
   the GitHub release gets ``contents: write``.

9. A release candidate (``-rc.N``) is published as a pre-release
   (``prerelease: true`` on the publish action) and is never deployed.

10. Deploy is the last job of ``release.yml``. It needs the publish job,
    runs in the ``production`` environment, uses the concurrency group
    ``deploy-production`` without cancelling a deploy in progress, and ships
    the downloaded tarball. ``deploy.yml`` stays only for manual redeploys
    (``workflow_dispatch``) and does not start on tags.

11. Release notes may quote the commit message, which is text that anyone
    with push access controls: pass it through ``env:`` like any other event
    value.

12. ``SECURITY.rst`` applies to every job.

Releasekit publish action
-------------------------

``releasekit/publish-action`` creates the GitHub release for the pushed tag.
Inputs: ``files`` (glob of files to attach), ``notes-file`` and
``prerelease`` (``true`` or ``false``, default ``false``). It needs
``contents: write``.
