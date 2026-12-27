Dates and time zones
====================

Stored timestamps are timezone-aware UTC ``datetime`` objects. Every *business date* is the
calendar date of the timestamp in the business time zone (``settings.business_tz()``,
America/Chicago by default, with daylight saving time). The host application may change
``settings.BUSINESS_TZ_NAME`` at start-up, before the first invoice is priced.

Business dates are used for:

* the issue date and the due date of an invoice (``Invoice.issue_date``, ``Invoice.due_date``);
* the month of an invoice in reports (``report.monthly_totals``, ``report.tax_by_month``);
* the month of every document on a customer statement (``statements.build``);
* "today" for dunning (``dunning.run``) and for receivables aging (``report.aging``);
* the day whose exchange rate converts an amount (``fx.RateTable.convert``).

Exchange rates are published on business days only. On a day without a rate (a weekend or a
holiday) the latest earlier rate applies: a Sunday invoice uses Friday's rate.

A day is never decided in UTC. An invoice issued at 00:20 on July 1 in Chicago belongs to July
everywhere, even though it is 05:20 UTC; a payment received at 21:00 on March 31 in Chicago
belongs to March, even though it is already April 1 in UTC.
