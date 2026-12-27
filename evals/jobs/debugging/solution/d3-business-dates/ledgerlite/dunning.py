"""Payment reminders (dunning).

The dunning worker is a long-lived process that calls run() once a day without arguments.

Stages, by whole days past the due date (business dates, docs/dates.rst):

    1 .. 14     "reminder"
    15 .. 29    "second notice"
    30 or more  "final notice"

A policy can set grace days: an invoice gets no reminder until it is more than `grace_days` days
overdue. Grace 0 means the first reminder goes out the day after the due date. The stage is always
counted from the due date, not from the end of the grace period.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Iterable, Optional

from . import timeutil
from .money import Money, total

STAGES = [(30, "final notice"), (15, "second notice"), (1, "reminder")]
DEFAULT_GRACE_DAYS = 3


@dataclass(frozen=True)
class Policy:
    grace_days: Optional[int] = None  # None: DEFAULT_GRACE_DAYS


@dataclass(frozen=True)
class Reminder:
    customer_id: str
    invoice_numbers: tuple  # overdue invoices, in the order payments are applied to them
    stage: str
    days_overdue: int  # of the most overdue invoice
    amount_due: Money


def stage_for(days_overdue: int) -> Optional[str]:
    for limit, name in STAGES:
        if days_overdue >= limit:
            return name
    return None


def days_overdue(due: date, today: date) -> int:
    return (today - due).days


def reminder_for(account, today: date, policy: Policy = Policy()) -> Optional[Reminder]:
    grace = DEFAULT_GRACE_DAYS if policy.grace_days is None else policy.grace_days
    balances = account.balances()
    overdue = []
    for inv in account.open_order():
        due = balances[inv.number]
        if due.cents <= 0:
            continue
        days = days_overdue(inv.due_date(), today)
        if days > grace:
            overdue.append((inv, days, due))
    if not overdue:
        return None
    worst = max(days for _, days, _ in overdue)
    return Reminder(account.customer.id, tuple(inv.number for inv, _, _ in overdue), stage_for(worst), worst,
                    total((due for _, _, due in overdue), account.currency))


def run(accounts: Iterable, now: Optional[datetime] = None, policy: Policy = Policy()) -> list[Reminder]:
    """Reminders for every account with overdue invoices, as of `now` (default: the current time)."""
    today = timeutil.local_date(now if now is not None else timeutil.utcnow())
    out = []
    for account in accounts:
        reminder = reminder_for(account, today, policy)
        if reminder is not None:
            out.append(reminder)
    return out
