Plan: limit on tools out per member
===================================

Findings
--------

* ``loans.checkout`` is the desk path. It loads the member but does not use the tier.
* Three more paths create loans without ``checkout``:

  - ``importer.import_kiosk_csv`` appends kiosk loans with ``storage.append_loan``; these tools
    have already left the building;
  - ``reservations.fulfil`` appends a loan when a member collects a reservation;
  - ``tools/bulk_lend.py`` lends a whole workshop kit to the organiser (up to 8 tools,
    docs/committee_rules.rst; kit WK-JOINERY has 6).

* The kiosk (``kiosk/kiosk_app.py``) lets any member take ``MAX_TOOLS_PER_VISIT = 3`` tools and
  has no loans data, so it cannot count tools already out.
* Member M002 (basic) has 3 tools out today (L00007, L00008, L00009).
* The tier comes from ``members.load_member`` (legacy rows are basic, "Plus" is plus).
* New numbers that the committee sets go in ``fees.ini`` (docs/committee_rules.rst).
* ``cli.main`` prints a ``LoanError`` cleanly.
* Eastside runs the previous release for about a week, so it will not enforce the limit then.

Steps
-----

1. Tests for the current checkout, the kiosk import and reservations (the import has none).

   Files: tests/test_loans.py, tests/test_importer.py (new), tests/test_reservations.py

   Verify: the suite passes on the current code.

2. Limits in fees.ini (``[max_open] basic = 2, plus = 5``) with a reader in fees.py.

   Files: toolshed/fees.py, data/fees.ini

   Verify: unit test with and without the section.

3. Enforce in checkout and in reservations.fulfil: count open loans, raise
   ``LimitError(LoanError)``.

   Files: toolshed/loans.py, toolshed/reservations.py, tests/test_loans.py

   Verify: tests for basic at 2, plus at 5, legacy member, "Plus" member, and the CLI message.

4. Kiosk import per the committee's answer (default: import and list the members over the
   limit).

   Files: toolshed/importer.py, toolshed/cli.py

   Verify: import test with a member over the limit.

5. Kiosk per-visit cap by tier (basic 2) from the snapshot.

   Files: kiosk/kiosk_app.py

   Verify: kiosk test for a basic member with 3 tools.

6. Report of members already over the limit for the committee; release to Main, then Eastside.

   Files: tools/over_limit_report.py (new)

   Verify: the report lists M002 on the sample data.

Rollback
--------

Revert the release, or raise the numbers in fees.ini. No data changes.

Open questions
--------------

* Kiosk loans that go over the limit: import and flag them, or reject them?
* Workshop kits (up to 8 tools) and the plus limit of 5: exempt events, or not?
* Members already over the limit (M002): keep their tools and block new loans until they
  are under, or ask them to return tools?
* Do reservations count against the limit when they are made, or only when collected?

Out of scope
------------

Fees, reports, the nightly reminders.
