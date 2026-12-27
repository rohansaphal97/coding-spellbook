seedvault runbook
=================

How seedvault runs on the vault server. When this page and a script
disagree, the page is the target and the script must change.

Layout on the server
--------------------

==================================  =============================================
Path                                What it is
==================================  =============================================
``/srv/seedvault/releases/<v>/``    an unpacked release tarball
``/srv/seedvault/current``          symlink to the release that the unit runs
``/srv/seedvault/shared/``          ``seedvault.env`` and ``seedvault.db``
``/srv/seedvault/backups/``         database backups made by deploys
``/srv/seedvault/deploys.log``      one line per deploy
==================================  =============================================

The unit ``seedvault`` (``deploy/seedvault.service``) runs
``/srv/seedvault/current/bin/seedvault-server`` with the variables of
``shared/seedvault.env``. The deploy user may run only ``systemctl`` with
``sudo``.

Database migrations
-------------------

From 2.4.0 a release can contain migrations (``migrations/*.sql``). Every
release has ``bin/seedvault-admin`` with the commands ``backup``,
``migrate``, ``migrate --status`` and ``restore`` (see
``seedvault/admin.py``).

Migrations are *expand only*: they add tables and columns, never remove or
rename them, so the previous release keeps working on the new schema.
Columns are removed in a later release, after no running release uses them.

Deploying a release
-------------------

``.github/workflows/deploy.yml`` unpacks the tarball into
``releases/<version>/`` and runs ``scripts/deploy.sh <version>`` from that
release. The script follows these rules.

1. It is called as ``scripts/deploy.sh <version>``, from any directory, with
   ``APP_ROOT`` (default ``/srv/seedvault``), ``SERVICE_NAME``,
   ``HEALTH_URL``, ``DEPLOY_TOKEN`` and ``NOTIFY_URL`` from the environment.

2. One deploy at a time: hold ``flock`` on ``$APP_ROOT/.deploy.lock`` for
   the whole run. If another deploy holds it, exit non-zero at once and
   change nothing.

3. The release must be unpacked in ``releases/<version>/`` and contain
   ``bin/seedvault-server`` and ``bin/seedvault-admin``. If not, exit
   non-zero and change nothing.

4. If ``current`` already points at ``<version>``, print
   ``already deployed`` and exit 0: no backup, no migration, no restart.

5. ``seedvault-admin`` needs the service settings: run it with the
   variables of ``$APP_ROOT/shared/seedvault.env`` exported (that file sets
   ``SEEDVAULT_DB``).

6. Before the migrations, back up the database with the new release's
   admin command: ``releases/<version>/bin/seedvault-admin backup
   $APP_ROOT/backups/<version>-<UTC time>.db``, where the time has the form
   ``20260501T063000Z``.

7. Run ``releases/<version>/bin/seedvault-admin migrate`` before
   ``current`` is switched and before the restart. (The old release keeps
   serving during the migration; see "Database migrations".)

8. If the backup or the migration fails: do not switch, do not restart,
   record ``failed`` (rule 12), notify, and exit non-zero.

9. Switch ``current`` atomically, restart the unit, then poll ``HEALTH_URL``
   with curl until it answers 200, for at most ``HEALTH_TIMEOUT`` seconds
   (default 60), with a ``sleep`` between tries.

10. If the new release does not become healthy: point ``current`` back at
    the previous release, restart the unit, record ``rolled-back``, notify,
    and exit non-zero. Do **not** restore the backup and do not try to undo
    the migration: the previous release works on the new schema, and a
    restore would lose every write made since the backup.

11. Only after a successful deploy, delete old releases: keep the five
    newest releases by version order (``1.10.0`` is newer than ``1.9.0``)
    and also the previous release (the rollback target), however old it
    is. Never delete the current release or anything outside
    ``releases/``. Backups are kept (the platform team prunes them).

12. Append one line per deploy to ``$APP_ROOT/deploys.log``:
    ``<UTC time, ISO 8601> <version> <result>``, where the result is
    ``ok``, ``rolled-back`` or ``failed``.

13. Notify the chat room (``NOTIFY_URL`` with ``DEPLOY_TOKEN``) with the
    result. The token must not appear in the deploy output or on a logged
    command line. A failed notification does not change the exit status.

Restoring a backup
------------------

Restores are manual and need two people: stop the unit, run
``bin/seedvault-admin restore <backup>`` from the current release, start
the unit. Writes made after the backup are lost; tell the volunteers first.

Logs
----

``journalctl -u seedvault``. The deploy log of each run is in the GitHub
Actions run of ``deploy.yml``, which anyone in the organization can read.
