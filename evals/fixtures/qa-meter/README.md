# meter

Usage counting for a hosted note-taking app. Each app server writes one usage
event per line to a log file. Every night a job ingests the day's log files into
one SQLite database, and the dashboard reads hourly and daily numbers from it.

Log line format (one event per line, fields split by spaces):

    <unix time in seconds> <user id> <event kind> [key=value ...]

    1718000000 u-1001 note.create size=812
    1718000004 u-1001 note.share via=link

- A day's logs hold about two million lines.
- The same log file can be ingested twice (a re-run after a failure). The
  database ignores exact duplicate events (UNIQUE constraint), so a re-run is safe.
- The nightly job and the dashboard can use the database at the same time, so a
  write can fail with "database is locked"; writes are retried a few times.
- All times are UTC.

Run the tests:

    python3 -m unittest discover -s tests
