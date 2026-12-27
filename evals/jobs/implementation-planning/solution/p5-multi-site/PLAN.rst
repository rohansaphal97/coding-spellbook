Plan: more than one apiary site
===============================

Findings
--------

* The hive id alone is the key in:

  - the store (``hives.json``, ``store.py``);
  - ``alerts.json`` ({hive_id: dates}, ``alerts.py``);
  - ``sync_state.json`` ({hive_id: date}) and the outbox file name ``hive-<id>-<date>.json``
    (``sync.py``);
  - ``harvest.csv`` (``harvest.py``, jar labels);
  - ``queens.json`` (``queens.py``);
  - ``positions.csv`` (``tools/apiary_map.py``);
  - the medicine record for the bee inspector (``vetexport.py``, a legal record);
  - ``tools/coop_resend.py`` (payload hive id and file name).

* ``importer.import_csv`` has no site column and reuses a hive with the same id, so a Ridge H01
  row would be added to Orchard H01.
* The co-op keys history by (apiary, hive) and each member has one apiary code
  (docs/coop_contract.rst).
* ``store._decode`` rejects any schema_version other than 1. The sync tests are skipped.

Steps
-----

1. Turn on the skipped tests in tests/test_sync.py; add tests for an importer collision.

   Files: tests/test_sync.py, tests/test_importer.py

   Verify: the suite passes on the current code.

2. Model and store schema_version 2 with a site per hive; migration puts the current hives in
   the default site and rewrites every hive-keyed file together, after a backup.

   Files: hivelog/model.py, hivelog/store.py, tools/migrate_sites.py (new)

   Verify: inspections per hive unchanged; sync.pending() empty after the migration.

3. Side files keyed by (site, hive).

   Files: hivelog/alerts.py, hivelog/sync.py, hivelog/harvest.py, hivelog/queens.py,
   hivelog/vetexport.py, tools/apiary_map.py, tools/coop_resend.py

   Verify: tests with H01 at two sites on the same date.

4. Importer and CLI take a site; a CSV without a site is refused once there are two sites.

   Files: hivelog/importer.py, hivelog/cli.py

   Verify: importer test for a Ridge H01 row.

5. First Ridge import as a dry run.

   Files: none (operation); Ridge forms

   Verify: Orchard H01 unchanged.

Rollback
--------

Restore the backup of the data folder and the previous release (the old code fails on v2).

Open questions
--------------

* How are Ridge hives named at the co-op: a second apiary code, the retiring member's code, or
  a prefixed hive id?
* Do we import Ridge's history from the retiring member?

Out of scope
------------

Units, retention.
