# ledgerlite

A small invoicing library for subscription businesses: a price catalog with
customer tiers, discounts, sales tax, billing periods with proration, customer
accounts with payments and credit notes, monthly statements, dunning
(payment reminders), exchange rates and revenue reports.

Money is stored as integer cents (`ledgerlite.money.Money`). Timestamps are
timezone-aware UTC `datetime` objects; business dates (report months, due
dates) use the business time zone in `ledgerlite.settings`.

The rules for dates are in `docs/dates.rst`; the rules for payments,
statements and dunning are in `docs/payments.rst`.

Run the tests:

    python3 -m unittest discover -s tests
