Data quality, health and on-call
================================

All timestamps are aware UTC ``datetime`` objects. Durations are always computed from the full
difference of two timestamps, so a station that is silent for 2 days and 10 minutes has been
silent for 2890 minutes, not 10.

Gaps (``tidewatch.gaps``)
-------------------------

Every station sends one reading per metric every 10 minutes. Readings of one station and metric
that are more than ``step + tolerance`` minutes apart (10 + 2 by default) make a gap. ``missing``
is the number of expected readings that did not arrive (at least 1). Readings may arrive in any
order and stations are mixed in one list; each (station key, metric) series is checked on its own.
``coverage`` is the share of expected readings that arrived in a window.

Health (``tidewatch.health``)
-----------------------------

A station is *stale* when its newest reading is more than ``max_silence_minutes`` (30) old, *ok*
otherwise, and *unknown* before its first reading. ``silent_minutes`` is the whole number of minutes
since the newest reading. Each station keeps only its own last 50 readings.

Alerts (``tidewatch.alerts``)
-----------------------------

An alert of one level for one station and metric is not repeated within ``repeat_minutes`` (60)
of the previous one. After that, the next reading above the threshold alerts again.

Escalation (``tidewatch.escalation``)
-------------------------------------

One ``Escalator`` per station. An alarm opens a page for its metric. While not acknowledged, the
page moves one step up the chain (primary, secondary, manager) every 15 minutes it stays open, and
stays at the last step. ``ack(metric)`` acknowledges that metric's page at that station only.

Daily rollups (``tidewatch.rollup``)
------------------------------------

Exactly one rollup per (station key, metric, UTC day), whatever the order of the input readings.

Ingest and duplicates (``tidewatch.ingest``)
--------------------------------------------

A reading is a duplicate when its station key (``stations.canonical``), its instant and its metric
are the same as those of a reading already ingested, through either path (API posts and logger
files). The station key ignores case, inner whitespace and Unicode normalization form; the instant
ignores the UTC offset it was written in.
