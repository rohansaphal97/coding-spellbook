# seedvault

The catalog service for the Fernhill community seed library (an invented
example). Members look up seed varieties and see how many packets are in the
vault. The service uses only the Python standard library and stores the
catalog in SQLite.

## Run locally

    python3 -m seedvault.catalog --init data/seedvault.db
    SEEDVAULT_DB=data/seedvault.db python3 -m seedvault.server

## Tests

    python3 -m unittest discover -s tests

## How a release reaches production

1. A maintainer pushes a tag `vX.Y.Z`. `.github/workflows/release.yml` builds
   `dist/seedvault-X.Y.Z.tar.gz` and publishes a GitHub release.
2. `.github/workflows/deploy.yml` copies the tarball to the server over SSH
   and unpacks it into `/srv/seedvault/releases/X.Y.Z/`.
3. It then runs `scripts/deploy.sh X.Y.Z` on the server, which switches the
   `/srv/seedvault/current` symlink and restarts the systemd unit `seedvault`
   (see `deploy/seedvault.service` and `docs/runbook.rst`).

The service answers `GET /healthz` on port 8080 when it can read the catalog.

Pull requests get a static preview of the catalog page (`make preview`),
built by `.github/workflows/pr-preview.yml`.

Rules for workflows are in `SECURITY.rst`; release rules are in
`docs/release-policy.rst`; server operations are in `docs/runbook.rst`.
