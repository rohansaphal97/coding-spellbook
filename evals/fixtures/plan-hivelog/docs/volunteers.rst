How the volunteers work
=======================

At the hive
-----------

Volunteers fill a paper form at each hive. The equipment was lent by the co-op: a hanging
scale that reads pounds and a brood-nest probe that reads degrees Fahrenheit. The form has a
box for any varroa treatment given.

In the office
-------------

The secretary types the forms into the spreadsheet on the office laptop, saves it as CSV and
converts it (``tools/sheet_to_csv.py``), then runs ``hivelog import``. The typed CSV files
are kept in ``forms/`` as the record of what was on paper; the paper forms are shredded at
the end of each season.

Honey is weighed in the extraction room on a digital scale in kilograms
(``hivelog harvest``).

Each Sunday evening the laptop writes the co-op upload (``deploy/crontab``).
