"""Checking tools out and in."""

from datetime import timedelta

from toolshed import audit, config, fees, members, reservations, storage
from toolshed.dates import days_between, today as _today


class LoanError(Exception):
    pass


def checkout(member_id, tool_id, today=None):
    """Lend tool_id to member_id. Raises KeyError for an unknown member, LoanError if the tool is out."""
    today = today or _today()
    members.load_member(member_id)
    loans = storage.read_loans()
    if any(l.tool_id == tool_id and l.is_open for l in loans):
        raise LoanError(f"tool {tool_id} is already out")
    loan = storage.Loan(
        loan_id=storage.next_loan_id(loans),
        member_id=member_id,
        tool_id=tool_id,
        out_date=today,
        due_date=today + timedelta(days=config.LOAN_DAYS),
    )
    storage.append_loan(loan)
    audit.record("checkout", loan.loan_id, member_id, tool_id)
    return loan


def return_tool(tool_id, today=None):
    """Check tool_id back in. Returns (loan, fee_cents)."""
    today = today or _today()
    loans = storage.read_loans()
    for loan in loans:
        if loan.tool_id == tool_id and loan.is_open:
            break
    else:
        raise LoanError(f"tool {tool_id} is not out")
    loan.returned_date = today
    storage.rewrite_loans(loans)
    audit.record("return", loan.loan_id, loan.member_id, tool_id)
    days_late = days_between(loan.due_date, today)
    fee = 0
    if days_late > 0:
        fee = fees.late_fee(days_late, members.load_member(loan.member_id).tier)
    return loan, fee


def renew(tool_id, today=None):
    """Give an open loan another loan period from today (or from its due date if later)."""
    today = today or _today()
    loans = storage.read_loans()
    for loan in loans:
        if loan.tool_id == tool_id and loan.is_open:
            break
    else:
        raise LoanError(f"tool {tool_id} is not out")
    if reservations.is_reserved(tool_id, after=today):
        raise LoanError(f"tool {tool_id} is reserved by another member")
    if audit.count("renew", loan.loan_id) >= config.MAX_RENEWALS:
        raise LoanError(f"loan {loan.loan_id} was already renewed {config.MAX_RENEWALS} times")
    loan.due_date = max(loan.due_date, today) + timedelta(days=config.LOAN_DAYS)
    storage.rewrite_loans(loans)
    audit.record("renew", loan.loan_id, loan.member_id, tool_id)
    return loan


def open_loans_for(member_id):
    return [l for l in storage.read_loans() if l.member_id == member_id and l.is_open]


def overdue_loans(today=None):
    today = today or _today()
    return [l for l in storage.read_loans() if l.is_open and l.due_date < today]
