Committee rules
===============

The committee sets the lending rules. This page lists the rules that the software follows.

Loans
-----

* A loan lasts 14 days.
* A loan can be renewed twice if nobody has reserved the tool.
* A reserved tool is kept for 3 days after the pickup date.

Fees
----

* After 2 days of grace, a late return pays a fee per day that depends on the tier.
* No loan pays more than 25.00.

Where the numbers live
----------------------

The committee asked (minutes of November 2025) that any new number it sets be kept in
``fees.ini`` in the data folder, so that it can change the number without a new release.
The older numbers (loan days, grace days, the fee cap) are still in ``toolshed/config.py``.

Events
------

For a repair cafe or a workshop, the organiser borrows a whole workshop kit (all tools with
the same kit code in the catalog) for 7 days. A kit has up to 8 tools.
