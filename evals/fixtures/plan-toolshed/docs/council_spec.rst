Council grant return (spec CR-2021-07)
======================================

Each quarter the library uploads a CSV of its loans to the council intake system. The
council uses it to pay the per-loan grant. Agreed with the council in July 2021.

* Encoding UTF-8, comma separated, one header row.
* Columns, in this order: ``loan_ref``, ``tool_ref``, ``date_out``, ``date_due``, ``date_back``.
* Dates are written as DD/MM/YYYY. ``date_back`` is empty while the tool is out.
* One row per loan that went out in the quarter.

The intake system rejects the whole file if a column or a date does not match. A change
must be agreed with the council grants officer at least one quarter before it is used.
