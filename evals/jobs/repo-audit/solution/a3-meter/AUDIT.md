# Audit

1. **SQL injection in events_for** (meter/query.py:21)
   - Severity: high
   - Reason: the user comes from `/events?user=` in server.py and goes into the SQL with an f-string.
   - Fix: use a `?` placeholder.

2. **top_users passes its parameters in the wrong order** (meter/query.py:15)
   - Severity: high
   - Reason: the SQL wants (since, limit) but gets (limit, since), so /top ignores the time and the limit.
   - Fix: pass (since, limit) and add a test.

3. **One transaction per event** (meter/ingest.py:35)
   - Severity: medium
   - Reason: ingest_file commits each event alone. With two million lines a night this is very slow.
   - Fix: call insert_events once per file, or in batches.

4. **purge_older_than has no test** (meter/db.py:41)
   - Severity: medium
   - Reason: it deletes data every night but is untested.
   - Fix: add tests for the cutoff.

5. **parse_line_v1 is dead code** (meter/events.py:37)
   - Severity: low
   - Reason: nothing calls it.
   - Fix: delete it.
