# tidewatch

Collects readings from coastal weather stations (water level, wind, air
temperature), stores them, serves them through a small paged API, raises
threshold alerts, pages the on-call team, tracks station health and data
gaps, and builds daily summaries and rollups.

Data comes in two ways: CSV files from data loggers (vendor A,
`tidewatch.parse.load_file`) and single readings posted to the API
(vendor B, `tidewatch.api.post_reading`). In production both go through
`tidewatch.ingest.Ingestor`, which drops duplicates.

The rules for gaps, health, alerts, escalation, rollups and duplicates are in
`docs/quality.rst`.

Run the tests:

    python3 -m unittest discover -s tests
