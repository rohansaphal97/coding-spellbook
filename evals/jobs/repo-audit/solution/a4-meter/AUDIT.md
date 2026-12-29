# Audit

1. **Retry gives up silently** (meter/retry.py:19)
   - Severity: high
   - Reason: after the last locked attempt the loop ends and the wrapper returns None instead of raising.
     insert_events then loses the events silently.
   - Fix: raise the error after the last attempt and add a test.

2. **The API key is in the URL and in the log** (meter/upload.py:36)
   - Severity: high
   - Reason: the key is put in the query string and log.info writes the whole URL.
   - Fix: send the key in a header and do not log it.

3. **weekly_chart scans all events 168 times per kind** (meter/rollup.py:41)
   - Severity: medium
   - Reason: for each hour and each kind it loops over all events of the week, billions of checks.
   - Fix: one pass that adds each event to its hour.

4. **rotate_and_ingest has no test** (meter/ingest.py:37)
   - Severity: medium
   - Reason: it renames and deletes log files but is untested.
   - Fix: add tests for success and for a failed ingest.

5. **_daily_totals is a copy of count_by_kind** (meter/upload.py:19)
   - Severity: medium
   - Reason: the copy uses `ts > ?` and has no upper bound, so yesterday's numbers also count today.
   - Fix: reuse query.count_by_kind with a start and an end.
