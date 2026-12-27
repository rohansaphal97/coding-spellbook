Payments, credit notes and statements
=====================================

Payment terms
-------------

``Customer.terms_days`` sets the payment terms. ``None`` means the default
(``settings.PAYMENT_TERMS_DAYS``, 30 days). ``0`` means *due on receipt*: the due date is the
issue date.

Applying money
--------------

``payments.Account`` replays every payment and credit note in the order received (by time, then
by reference in numeric order).

1. A credit note that names an invoice reduces that invoice first, up to its balance.
2. Any other amount (a payment, or what is left of a credit note) goes to the open invoices
   oldest first: by issue time, then by invoice number in numeric order. ``INV-998`` comes
   before ``INV-1010``.
3. What is left stays on the account as unapplied credit. Money is never lost: the sum of all
   applications of a payment is the payment amount.

Statements
----------

A statement covers one business month (see ``dates.rst``). Opening balance: invoiced before
the month minus paid or credited before it. Lines: the documents dated in the month. Closing
balance: opening plus lines. The closing balance of a month is the opening balance of the next
month, for every customer and every month.

Dunning
-------

``dunning.run`` is called once a day by a long-lived worker, without arguments. Stages by days
overdue: 1-14 *reminder*, 15-29 *second notice*, 30 or more *final notice*. A policy may set
``grace_days`` (``None``: 3 days; ``0``: no grace). An invoice gets no reminder until it is more
than ``grace_days`` days overdue. A policy may also set ``min_amount_cents`` (``None``: 500;
``0``: any amount): no reminder when the overdue total is below it. A reminder lists the overdue invoices in the order payments
are applied to them.

The current time always comes from ``timeutil.utcnow()``, so that tests and batch jobs can control it.
