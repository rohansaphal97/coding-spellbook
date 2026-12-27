Plan: ISO 8601 dates in the loans file
=====================================

Findings
--------

* ``storage.py`` owns the loans file format: header ``#toolshed-loans v1``; ``read_loans``
  rejects any other header. It parses dates with ``dates.parse_date`` / ``format_date``, which
  use ``dates.DATE_FMT``.
* ``dates.DATE_FMT`` is shared. It is also used by the council export (``export.py``), the
  kiosk import (``importer.py``), reservations (``reservations.py``, file reservations.db), the
  slips and letters (``notices.py``), the CLI and the status page. So the change must give
  storage its own ISO format and must not change ``DATE_FMT``.
* The council export must keep DD/MM/YYYY: spec CR-2021-07 (``docs/council_spec.rst``).
* The kiosk CSV keeps DD/MM/YYYY: members type the date on the kiosk keypad
  (``kiosk/kiosk_app.py``), and ``importer.py`` parses it with ``DATE_FMT``.
* Four readers parse loans.db without storage.py:

  - ``toolshed/reports.py`` (``_iter_rows`` / ``_d`` with a literal ``%d/%m/%Y``);
  - ``scripts/nightly_reminders.py`` (literal format), run by the mail host from the copy on
    the share (``deploy/crontab.mailhost``), without the package;
  - ``tools/fee_audit.py`` (``to_date`` splits on "/"), run once a year by the office PC from
    the share (``deploy/crontab.office``);
  - ``tools/treasurer_queries.sql`` (the treasurer's month-end sqlite queries build ISO dates
    with ``substr`` on the DD/MM/YYYY text).

* Main and Eastside share one data folder; Eastside is upgraded about a week after Main
  (``docs/operations.rst``). The old release must never see a converted file.
* The office PC copies the share to the backup disk at 01:00 each night.

Steps
-----

1. Add tests for the readers that have none: monthly report, nightly reminders, fee audit,
   export date format, kiosk import date.

   Files: tests/test_reports.py, tests/test_nightly.py, tests/test_fee_audit.py,
   tests/test_export.py, tests/test_importer.py

   Verify: the new tests pass on the current code with a v1 file.

2. Storage reads both formats: v1 (DD/MM/YYYY) and a new header ``#toolshed-loans v2``
   (ISO). Writers keep the format of the file they write to. Add ISO helpers in dates.py;
   ``DATE_FMT`` stays as it is.

   Files: toolshed/storage.py, toolshed/dates.py, tests/test_storage.py

   Verify: round-trip tests for a v1 and a v2 file; test_file_format still expects v1 for a
   new file at this stage.

3. The other readers accept both formats (branch on the header line).

   Files: toolshed/reports.py, scripts/nightly_reminders.py, tools/fee_audit.py,
   tools/treasurer_queries.sql

   Verify: the step 1 tests pass against a v1 and a v2 sample file; the SQL views give the
   same dates for a v1 and a v2 copy (the SQL must detect the format, for example with
   ``CASE WHEN substr(due_date, 5, 1) = '-'``).

4. Release the dual-read code: Main PC and the share copy (mail host script, office tools)
   on the same day, then the Eastside desk.

   Files: toolshed/__init__.py (version)

   Verify: version check on Main and Eastside; the mail host log shows a normal run the
   next night.

5. Write the one-off conversion tool and run the migration of the live loans.db when both
   desks are closed: copy loans.db to loans.db.v1-backup, write v2 to a temp file, compare
   row count and each loan, then os.replace.

   Files: tools/convert_loans_dates.py (new)

   Verify: the same number of rows; every loan reads back equal; a dry run on a copy first.

6. New files start as v2 (``append_loan`` on a missing file, ``rewrite_loans``).

   Files: toolshed/storage.py, tests/test_storage.py

   Verify: test_file_format expects the v2 header and ISO dates.

Rollback
--------

Until step 5, revert the release. After step 5, restore loans.db.v1-backup (or the 01:00
backup); the dual-read code reads v1, so no code change is needed. Loans made after the
conversion must be typed again from the audit log.

Open questions
--------------

* Should dates that people see (slips, letters, reminder e-mails, the status page, CLI
  output) stay DD/MM/YYYY? The plan keeps them.
* When can both desks be closed for the conversion?

Out of scope
------------

* reservations.db keeps DD/MM/YYYY (a later change if wanted).
* The council export format (CR-2021-07) and the kiosk input format.
