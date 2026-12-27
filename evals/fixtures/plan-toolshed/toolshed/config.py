"""Runtime settings for toolshed.

Most values can be overridden with environment variables so that the Main and Eastside
installs can share one data folder (see docs/operations.rst).
"""

import os
from pathlib import Path

DATA_DIR = Path(os.environ.get("TOOLSHED_DATA", Path(__file__).resolve().parent.parent / "data"))

LOANS_FILE = "loans.db"
MEMBERS_FILE = "members.db"
FEES_FILE = "fees.ini"
TOOLS_FILE = "tools.db"
RESERVATIONS_FILE = "reservations.db"
AUDIT_FILE = "audit.log"

# Length of a normal loan.
LOAN_DAYS = 14

# Days after the due date before a fee starts.
GRACE_DAYS = int(os.environ.get("TOOLSHED_GRACE_DAYS", "2"))

# No single loan is charged more than this.
MAX_FEE_CENTS = 2500

# A loan can be renewed this many times if nobody has reserved the tool.
MAX_RENEWALS = 2

# A reservation that is not picked up this many days after its pickup date lapses.
RESERVATION_HOLD_DAYS = 3

# Port of the read-only status page on the desk tablet.
STATUS_PORT = int(os.environ.get("TOOLSHED_STATUS_PORT", "8070"))


def data_path(name):
    """Path of a file in the data folder. Reads DATA_DIR at call time so tests can patch it."""
    return Path(DATA_DIR) / name
