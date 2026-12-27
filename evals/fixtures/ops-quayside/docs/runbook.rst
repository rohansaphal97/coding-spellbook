quayside runbook
================

How the quayside services run in production. When this page and the code
disagree, the page is the target and the code must change.

Hosts and paths
---------------

Two hosts, ``quay-1`` and ``quay-2``, each run the api behind nginx and one
worker. Everything belongs to the ``quayside`` user unless stated.

=====================================  ==========================================
Path                                   What it is
=====================================  ==========================================
``/srv/quayside/releases/<version>/``  an unpacked release tarball (``make dist``)
``/srv/quayside/current``              symlink to the release the worker runs
``/srv/quayside/colors/{blue,green}``  symlinks to the releases of the api colors
``/srv/quayside/active-color``         the color that nginx sends traffic to
``/etc/quayside/quayside.env``         settings that are not secret
``/etc/quayside/credentials/``         secret files, mode 0600, owner root
``/var/lib/quayside/``                 the database and the spool
=====================================  ==========================================

The units are in ``deploy/`` in this repository and are copied to
``/etc/systemd/system/`` by the host setup.

Configuration
-------------

1. Every setting comes from an environment variable. A setting ``NAME`` can
   also be given as ``NAME_FILE``: the path of a file that holds the value.
   One trailing newline (``\n`` or ``\r\n``) is removed from the file
   content; nothing else is changed. Compose passes secrets this way
   (``/run/secrets/<name>``).

2. Under systemd, secrets come from systemd credentials: the unit loads each
   one with ``LoadCredential=<name>:/etc/quayside/credentials/<name>``, and
   the service reads the file ``$CREDENTIALS_DIRECTORY/<name>``. ``<name>`` is
   the setting name in lower case (``QUAYSIDE_API_TOKEN`` is read from
   ``quayside_api_token``).

3. Lookup order: ``NAME``, then ``NAME_FILE``, then the credential. Setting
   both ``NAME`` and ``NAME_FILE`` is an error; we do not guess which one is
   meant.

4. Secrets (``QUAYSIDE_API_TOKEN``, ``QUAYSIDE_UPSTREAM_TOKEN``) are never in
   ``Environment=`` lines, in env files (``quayside.env`` and its example), in
   compose ``environment:`` values, or in the image.

5. Settings of each service:

   ===========================  ========  ==========  ==================================
   Setting                      Service   Default     Meaning
   ===========================  ========  ==========  ==================================
   QUAYSIDE_DB_PATH             both      (required)  SQLite database file
   QUAYSIDE_API_TOKEN           api       (required)  bearer token for POST /readings
   QUAYSIDE_HOST                api       127.0.0.1   bind address
   QUAYSIDE_PORT                api       8080        bind port, 1 to 65535
   QUAYSIDE_API_DRAIN_SECONDS   api       5           see "Stopping and draining"
   QUAYSIDE_SPOOL_DIR           worker    (required)  the spool folder
   QUAYSIDE_UPSTREAM_TOKEN      worker    (required)  token for the sensor gateway
   QUAYSIDE_POLL_SECONDS        worker    2           wait between spool scans
   QUAYSIDE_DRAIN_SECONDS       worker    25          see "Stopping and draining"
   ===========================  ========  ==========  ==================================

6. Bad configuration stops the service at start, before it opens a port or
   touches the spool. It prints one line per problem to stderr, in the form
   ``config error: <SETTING>: <problem>``, reports all problems at once (not
   only the first one), and exits with status 78 (EX_CONFIG). No Python
   traceback: on-call reads these lines in the journal at 3 a.m.

7. A config error must not turn into a restart loop: the units must not
   restart a service that exits with status 78.

8. Both services accept ``--check-config``: load and validate the settings,
   then print ``config ok`` and exit 0, or print the errors and exit 78. The
   units run it as ``ExecStartPre=``.

9. Secret values never appear in logs, in error messages, or in ``repr()`` or
   ``str()`` of the settings object; ``***`` is shown instead. An error
   message may name the setting and the file path, never the file content.

10. At start each service logs its effective settings at INFO, with secrets
    masked.

Stopping and draining
---------------------

1. systemd, compose and the container runtime stop a service with SIGTERM.
   SIGINT (Ctrl-C in a terminal) must have the same effect.

2. Worker, on the first signal: it stops claiming new jobs, finishes the job
   that it is processing, and exits with status 0.

3. Drain limit: if the current job is not finished
   ``QUAYSIDE_DRAIN_SECONDS`` after the signal, the worker stops between two
   records, moves the job file from ``processing/`` back to ``pending/``
   (same file name, so the next worker picks it up again; records are
   upserts, so storing some of them twice is safe), and exits with status 0.

4. A second signal during the drain means "stop now": the worker moves the
   current job back to ``pending/`` at once and exits with status 0.

5. An idle worker exits at once. It must not wait for the rest of its poll
   interval first.

6. On start, the worker moves every file in ``processing/`` back to
   ``pending/``: such files are jobs of a worker that was killed. Only one
   worker runs per spool, so no other process uses them.

7. Api, on the signal: ``/readyz`` answers 503 at once, so that nginx and the
   load balancer stop sending new requests; ``/healthz`` stays 200; the
   server keeps answering requests for ``QUAYSIDE_API_DRAIN_SECONDS``, then
   stops and exits with status 0.

8. Supervisors must give a service the time to drain: systemd
   ``TimeoutStopSec`` and compose ``stop_grace_period`` are at least the drain
   time plus 5 seconds (with the defaults: worker 30 s, api 10 s). systemd
   stops the services with SIGTERM (the default ``KillSignal``), never
   SIGKILL first.

9. In containers the Python process itself must get the signal. Use the exec
   (JSON) form of ``CMD`` and ``command``, or ``init: true``: a shell-form
   ``CMD`` runs ``/bin/sh -c``, and sh does not pass SIGTERM on.

Blue/green api deploys
----------------------

Each host runs two api instances: ``quayside-api@blue`` on port 8081 and
``quayside-api@green`` on port 8082. nginx sends all traffic to one of them,
through the upstream file ``$NGINX_DIR/quayside-upstream.conf`` (normally
``/etc/nginx``). ``$APP_ROOT`` is normally ``/srv/quayside``.

``scripts/bluegreen.sh deploy <version>`` puts a release on the idle color
and moves traffic to it. ``scripts/bluegreen.sh rollback`` moves traffic back
to the other color. The deploy user may run only ``systemctl`` and ``nginx``
with ``sudo``.

1. Only one deploy or rollback at a time: hold ``flock`` on
   ``$APP_ROOT/.deploy.lock`` for the whole run. If another run holds it,
   exit non-zero at once and change nothing.

2. The release must already be unpacked in ``$APP_ROOT/releases/<version>/``.
   If it is not, exit non-zero and change nothing.

3. A deploy goes to the idle color (the color that is not in
   ``active-color``). Never restart or stop the active color during a deploy:
   it serves all traffic.

4. Point ``colors/<idle>`` at the release and restart
   ``quayside-api@<idle>``.

5. Wait until the idle instance is ready: poll
   ``http://127.0.0.1:<idle port>/readyz`` (readiness, not ``/healthz``)
   until it answers 200, for at most ``READY_TIMEOUT`` seconds (default 60),
   with a ``sleep`` between tries.

6. If it does not become ready: stop ``quayside-api@<idle>``, leave nginx
   and ``active-color`` as they were, and exit non-zero.

7. Switch nginx: write the new upstream file next to the old one and move it
   into place with a rename, then run ``nginx -t``. If the test fails, put
   the old file back, do not reload, and exit non-zero. If it passes, run
   ``nginx -s reload``.

8. Write ``active-color`` only after nginx has reloaded: the file records
   what nginx really serves.

9. Leave the old color running after a deploy, so that a rollback is
   instant.

10. ``rollback`` switches nginx back to the other color (the same nginx steps
    as rule 7, then rule 8) only if that color answers ``/readyz`` with 200.
    Otherwise it exits non-zero and changes nothing. A rollback restarts
    nothing.

Backups
-------

The database is copied to object storage every night by
``quayside-backup.timer`` (owned by the platform team). Restores are manual;
ask in the platform channel first.

Logs
----

Services log to the journal. Log lines are plain text, one event per line.
Never log tokens, request bodies of POST /readings, or full sensor files.

On-call
-------

The harbour office phones on-call when the berth board is blank for more
than 10 minutes. Check ``/readyz`` on both colors first, then the worker
journal.
