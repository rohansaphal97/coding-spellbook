Plan: store kilograms and degrees Celsius
=========================================

Findings
--------

* ``model.Inspection`` has ``weight_lb`` and ``temp_f``. ``store._decode`` accepts only
  schema_version 1 and builds records with ``Inspection(**i)``.
* The co-op upload is built from the record with ``asdict``: ``sync._record`` and, a second
  time, ``tools/coop_resend.py``. docs/coop_contract.rst (coop-v1) requires exactly the fields
  ``weight_lb`` (pounds) and ``temp_f`` (Fahrenheit). Both builders must convert back.
* ``tests/test_sync.py`` is skipped; it is the only test of the contract.
* ``weather.doubtful_readings`` converts the station's Celsius to Fahrenheit before it compares
  with ``temp_f``.
* Thresholds ``config.ALERT_DROP_LB`` / ``CHILL_TEMP_F`` and the alert texts are imperial.
  ``alerts.check_hive`` also reads per-hive thresholds by name (``getattr`` on
  ``ALERT_DROP_LB_<hive>``; ``ALERT_DROP_LB_H02 = 6.0``), so a rename must cover them too.
* The paper forms come from a scale in pounds and a probe in Fahrenheit (docs/volunteers.rst);
  ``importer.py`` and ``tools/sheet_to_csv.py`` read ``weight_lb`` / ``temp_f``.
* ``report.py`` prints "lb" and scales the bar by pounds.
* ``harvest.py`` is already in kilograms.

Steps
-----

1. Turn on the skipped tests in tests/test_sync.py and add a payload test that checks the
   values in pounds and Fahrenheit.

   Files: tests/test_sync.py

   Verify: the sync tests run and pass on the current code.

2. Store schema_version 2 (kg, C); v1 files are converted on load; writes stay v1 for now.

   Files: hivelog/store.py, hivelog/model.py, tests/test_store.py

   Verify: a v1 file loads with converted values; round trip within 0.01.

3. One-off migration of hives.json to v2 with a backup copy.

   Files: tools/migrate_units.py (new)

   Verify: counts per hive unchanged; values match within tolerance.

4. Boundaries convert: both payload builders, the form import, the weather check.

   Files: hivelog/sync.py, tools/coop_resend.py, hivelog/importer.py, hivelog/weather.py

   Verify: payload test from step 1 still passes; weather test with Celsius readings.

5. Thresholds, alert texts and report labels in metric.

   Files: hivelog/config.py, hivelog/alerts.py, hivelog/report.py, tests/test_alerts.py

   Verify: alert tests with kg and C thresholds.

Rollback
--------

Restore the hives.json backup and the previous release (old code rejects schema_version 2).

Open questions
--------------

* Precision: how many decimals do we store in kg so that the pounds sent to the co-op do not
  change by rounding?
* The scale and probe are imperial: keep imperial paper forms and convert on import, or change
  the forms?

Out of scope
------------

Harvest records (already kilograms); the co-op contract itself.
