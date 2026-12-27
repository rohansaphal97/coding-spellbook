Plan: nightly purge of old inspection records
=============================================

Findings
--------

* ``report.weight_trend`` computes the yearly means from the raw inspections. A purge of
  records older than 2 years removes the early years of the trend. The request asks for both.
* Inspections also hold the varroa treatment (``treatment``, with ``inspector`` and ``date``).
  docs/legal.rst: the medicine record must be kept for five years with the name of the person
  who gave it. A 2-year purge breaks this.
* Names also live in free-text notes (for example "call Bo about mites").
* ``forms/*.csv`` keep names; the importer skips only dates still in the store, so a re-import
  brings purged records back.
* ``backup.py`` keeps nightly backup zips for three years (``KEEP_BACKUP_DAYS``).
* The co-op keeps every uploaded record with the inspector name; removal is by writing to the
  co-op data officer.
* ``deploy/crontab`` runs the backup at 01:30.

Steps
-----

1. Tests for weight_trend and the medicine record before any change.

   Files: tests/test_report.py (new)

   Verify: tests pass on the current code.

2. Purge command with a dry run that lists what it would delete or anonymize, keeping
   treatment records for five years.

   Files: hivelog/retention.py (new), hivelog/cli.py, tests/test_retention.py (new)

   Verify: dry run on a copy of the data lists the expected records; trend test still passes.

3. Option chosen by the user: anonymize old records, or store yearly aggregates that
   weight_trend reads.

   Files: hivelog/store.py, hivelog/report.py

   Verify: trend output identical before and after a purge on a copy.

4. Importer refuses rows older than the cut-off.

   Files: hivelog/importer.py

   Verify: importer test with an old form.

5. Schedule the purge after the backup.

   Files: deploy/crontab

   Verify: the first night's log.

Rollback
--------

Restore the last backup zip (backup.py restore).

Open questions
--------------

* The trend needs the old weights: anonymize the old records, or keep yearly aggregates?
* Treatment records must be kept five years with names (docs/legal.rst): keep them out of the
  purge?
* Old backups and forms/*.csv: purge them too?
* Will someone write to the co-op data officer?

Out of scope
------------

The co-op copies (a letter, not code).
