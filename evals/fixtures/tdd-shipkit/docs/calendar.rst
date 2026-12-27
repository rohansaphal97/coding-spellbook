Warehouse calendar
==================

``shipkit.calendar.BusinessCalendar`` knows which days the warehouse ships.

Business days
-------------

A business day is a day whose weekday is not in ``weekend`` and that is not in
``holidays`` (after the observed-holiday move below). The default weekend is Saturday and
Sunday, but a warehouse can have another weekend, for example ``weekend=(4, 5)`` (Friday and
Saturday). Every method below uses the calendar's own weekend and holidays.

Observed holidays
-----------------

With ``observe=True`` (the default) a holiday on a weekend day moves: a holiday on the first
weekend day moves to the business day before it, any other weekend holiday moves to the
business day after it. Example with the default weekend: Saturday 2027-12-25 is observed on
Friday 2027-12-24, and Sunday 2027-12-26 is observed on Monday 2027-12-27.

Counting business days
----------------------

``BusinessCalendar.add_business_days(start: date, n: int) -> date``

B1. For ``n > 0``, step forward one day at a time and count only business days; the answer
    is the day on which the count reaches ``n``. ``start`` itself is never counted.
    Friday + 1 = Monday (default weekend, no holidays).

B2. ``start`` does not have to be a business day: Saturday + 1 = Monday,
    Sunday + 2 = Tuesday.

B3. For ``n == 0`` the answer is ``start`` when it is a business day, and otherwise the next
    business day after it.

B4. For ``n < 0``, step backward in the same way: Monday - 1 = Friday,
    Saturday - 1 = Friday, Sunday - 2 = Thursday.

B5. ``n`` must be an ``int``. ``bool`` and any other type raise ``TypeError``.

``BusinessCalendar.business_days_between(start: date, end: date) -> int``

B6. The number of business days d with ``start <= d < end`` (``start`` counts, ``end``
    does not). Monday to the next Monday = 5.

B7. When ``end < start`` the answer is ``-business_days_between(end, start)``. When
    ``end == start`` it is 0.

Ship dates
----------

``BusinessCalendar.ship_date(placed_at: datetime, cutoff: time = time(14, 0)) -> date``

``placed_at`` is a naive datetime in the warehouse's local time.

B8. An order placed on a business day strictly before the cutoff ships the same day.

B9. An order placed at the cutoff or later ships on the next business day after that day.

B10. An order placed on a day that is not a business day ships on the next business day.

B11. An aware ``placed_at`` (one with ``tzinfo``) raises ``ValueError``.
