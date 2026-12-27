Co-op upload format (coop-v1)
=============================

The co-op server picks up ``*.json`` files from each member's outbox once a week and stores
the records in the regional database. This page is the agreed format. The co-op changes it
only at the spring members' meeting.

File
----

.. code-block:: json

   {"format": "coop-v1",
    "apiary": "AP-0417",
    "records": [
      {"hive": "H07", "date": "2026-05-02", "inspector": "...",
       "weight_lb": 61.4, "temp_f": 93.2, "queen_seen": true,
       "brood_frames": 6, "notes": "..."}
    ]}

Rules
-----

* ``apiary`` is the member's apiary code. Each member has one apiary code.
* ``hive`` is the member's own hive id. The co-op keys its history by ``(apiary, hive)``, so
  a hive id must never be reused for a different hive within one apiary code.
* Every record must have exactly the fields above. The server rejects a file with a missing
  or unknown field.
* ``weight_lb`` is in pounds and ``temp_f`` in degrees Fahrenheit. The regional swarm model
  uses these fields as they are.
* The co-op keeps every record it receives. coop-v1 has no message to delete a record; a
  member who wants records removed writes to the co-op data officer.
