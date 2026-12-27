"""Texts that the desk prints: the loan slip and the overdue letter."""

from toolshed import config
from toolshed.dates import format_date

SLIP = """\
TOOLSHED - loan slip
Loan:    {loan_id}
Tool:    {tool_id}
Member:  {member_id}
Out:     {out}
Due:     {due}

Please bring the tool back within {days} days. Late returns pay a fee after {grace} days.
"""

LETTER = """\
Dear {name},

Our records show that the tool {tool_id} (loan {loan_id}) was due back on {due}.
Please return it to the Main or Eastside desk.

Toolshed volunteers
"""


def loan_slip(loan):
    return SLIP.format(loan_id=loan.loan_id, tool_id=loan.tool_id, member_id=loan.member_id,
                       out=format_date(loan.out_date), due=format_date(loan.due_date),
                       days=config.LOAN_DAYS, grace=config.GRACE_DAYS)


def overdue_letter(loan, member):
    return LETTER.format(name=member.name, tool_id=loan.tool_id, loan_id=loan.loan_id,
                         due=format_date(loan.due_date))
