# Review of the change

1. **hourly_series fails for an event at the end of the window** (meter/rollup.py:33)
   - Severity: medium
   - Reason: `BETWEEN ? AND ?` includes the end. An event at exactly start + hours * 3600 gets index `hours`,
     which is outside the list, so the code raises IndexError and the dashboard command fails.
   - Fix: use `ts >= ? AND ts < ?` and add a test with an event at the boundary.

Checked and fine: the table name in archive_before is checked against ARCHIVE_TABLES; the archive runs in one
transaction; the retry is safe; `[0] * hours` makes a new list each call; cli.py logs the traceback and returns 1.
