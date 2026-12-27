# taskq

A small in-process task runner for a back-office service. It has:

- `taskq/queue.py`: a priority queue of tasks.
- `taskq/ratelimit.py`: a sliding-window rate limiter for outgoing calls.
- `taskq/schedule.py`: daily schedules ("run at 02:30 local time").
- `taskq/retry.py`: retry with exponential backoff.
- `taskq/clock.py`: a clock interface, with a fake clock for tests.

Only the Python standard library is used (Python 3.10+).

## Run the tests

    python3 -m unittest discover -s tests

## Conventions

- All datetimes that cross a module boundary are timezone-aware.
- Time in the limiter and in retry comes from a `Clock`, so tests never sleep.
