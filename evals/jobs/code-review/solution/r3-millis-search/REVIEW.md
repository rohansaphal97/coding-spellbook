# Review of the change

1. **rollup.py still uses seconds** (meter/rollup.py:16, meter/rollup.py:33)
   - Severity: high
   - Reason: events now keep milliseconds (events.py:37), but bucket() uses HOUR = 3600 and DAY = 86400 as
     seconds. Hours become 3.6 s and days 86.4 s, so the dashboard numbers are wrong. Old rows are in seconds.
   - Fix: keep seconds in Event, or convert rollup and the stored rows to milliseconds.

2. **SQL injection in find_events** (meter/query.py:15)
   - Severity: high
   - Reason: user and kind come from a form and go into the SQL with an f-string.
   - Fix: use `?` placeholders for user and kind.

3. **Duplicate check is quadratic** (meter/ingest.py:29)
   - Severity: medium
   - Reason: `event in seen` scans a list for each line. With two million lines a day this is O(n^2) and very slow.
   - Fix: use a set, or rely on the UNIQUE constraint and INSERT OR IGNORE.

4. **ingest_file has a mutable default list** (meter/ingest.py:36)
   - Severity: medium
   - Reason: `errors: list = []` is made once. Every call without its own list appends to the same list, so it piles
     up across files, and bad lines are now skipped without any message.
   - Fix: use `errors=None` and keep raising when no list is passed.

5. **report.py cannot read millisecond times** (meter/report.py:12)
   - Severity: high
   - Reason: last_seen calls datetime.fromtimestamp on the new values in milliseconds, which raises ValueError
     (year out of range). inactive_since still compares with a cutoff in seconds.
   - Fix: divide by 1000 in report.py, or keep seconds in Event.
