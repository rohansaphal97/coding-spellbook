# quayside

Berth occupancy for the Kestrel Bay harbour (an invented example). Sensors on
each berth report whether a boat is moored; the harbour office and the public
berth board read the results.

The repository holds two services that share one package:

- `quayside.api` - the HTTP api (WSGI, standard library server).
- `quayside.worker` - imports sensor files from a spool folder into SQLite.
- `quayside.core` - settings and database code that both use.

Both use only the Python standard library.

## Run locally

    QUAYSIDE_DB_PATH=data/q.db QUAYSIDE_API_TOKEN=dev-only python3 -m quayside.api
    QUAYSIDE_DB_PATH=data/q.db QUAYSIDE_SPOOL_DIR=data/spool QUAYSIDE_UPSTREAM_TOKEN=dev-only \
        python3 -m quayside.worker --once

Or the whole stack in containers: `make dist image && docker compose up`.

## Tests

    python3 -m unittest discover -s tests

`make test-api` and `make test-worker` run one service with the shared core tests.

## Documents

- `docs/runbook.rst` - how the services are configured, deployed and stopped.
- `docs/ci-policy.rst` - rules for the CI workflow.
- `SECURITY.rst` - rules for all GitHub Actions workflows.
- `deploy/` - systemd units, the env file example and the nginx config.
