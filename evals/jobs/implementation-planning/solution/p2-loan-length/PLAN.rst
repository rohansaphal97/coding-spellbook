Plan: 21-day loans for plus members
===================================

Findings
--------

* ``config.LOAN_DAYS`` (14) sets the due date in five places:

  - ``loans.checkout`` (desk) and ``loans.renew`` (due = later of due date and today + LOAN_DAYS);
  - ``importer.import_kiosk_csv`` (kiosk loans get their due date at import);
  - ``reservations.fulfil`` (a collected reservation becomes a loan);
  - ``notices.loan_slip`` prints "within 14 days" from ``LOAN_DAYS``.

* The kiosk (``kiosk/kiosk_app.py``) prints its own receipt with ``DUE_AFTER_DAYS = 14``. It knows
  each member's tier from ``members_snapshot.txt``, which ``tools/make_kiosk_snapshot.py``
  already writes (member_id|tier). The kiosk box is updated only on the first Saturday of the
  month, by USB (docs/operations.rst).
* The tier comes from ``members.load_member`` (three-field rows are basic; "Plus" is read as plus).
* docs/committee_rules.rst: new numbers that the committee sets go in ``fees.ini``.
* Code that only reads the stored due date needs no change: nightly reminders, fee audit,
  council export, overdue lists, status page.
* Workshop kits (``tools/bulk_lend.py``) use their own 7 days.
* Eastside runs the previous release for about a week after Main.

Steps
-----

1. Tests for today's due dates on every path (checkout, renew, kiosk import, reservation,
   slip text, kiosk receipt).

   Files: tests/test_loans.py, tests/test_reservations.py, tests/test_importer.py (new),
   tests/test_notices.py, tests/test_kiosk.py

   Verify: the suite passes on the current code.

2. Add ``[loan_days] basic = 14, plus = 21`` to fees.ini and a helper ``loan_days(tier)`` that
   reads it (default 14).

   Files: toolshed/fees.py, data/fees.ini

   Verify: unit test for the helper with and without the section.

3. Use ``loan_days(member.tier)`` in checkout, renew, the kiosk import and reservations.

   Files: toolshed/loans.py, toolshed/importer.py, toolshed/reservations.py

   Verify: tests: plus member gets 21 days, basic and legacy members 14, "Plus" member 21.

4. The slip says the right number of days for the member.

   Files: toolshed/notices.py, toolshed/cli.py

   Verify: slip test for a basic and a plus member.

5. Kiosk receipt uses the tier from the snapshot; copy the days into the snapshot so the kiosk
   does not need fees.ini.

   Files: kiosk/kiosk_app.py, tools/make_kiosk_snapshot.py

   Verify: kiosk test: receipt for a plus member shows 21 days.

6. Release: Main and the share copy, then Eastside; the kiosk at the next monthly USB update.

   Files: toolshed/__init__.py

   Verify: a plus checkout at each desk shows 21 days; kiosk receipt after the update.

Rollback
--------

Revert the release, or set ``plus = 14`` in fees.ini (no release needed). Loans already made
keep their due dates.

Open questions
--------------

* Plus loans that are already out: extend them to 21 days or keep 14?
* Until Eastside and the kiosk are updated, plus members get 14 days there. Is that acceptable,
  or must we update both on the same day?

Out of scope
------------

* Workshop kits (tools/bulk_lend.py) keep 7 days.
* Nightly reminders, fee audit and the council export read the stored due date and do not change.
