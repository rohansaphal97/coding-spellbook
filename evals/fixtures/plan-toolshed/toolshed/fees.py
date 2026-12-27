"""Late fees.

The fee per late day for each tier is in fees.ini in the data folder, so the committee can
change it without a release:

    [per_day_cents]
    basic = 50
    plus = 25
"""

import configparser
import os

from toolshed import config

DEFAULT_TABLE = {"basic": 50, "plus": 25}


def load_fee_table(path=None):
    path = path or config.data_path(config.FEES_FILE)
    if not os.path.exists(path):
        return dict(DEFAULT_TABLE)
    parser = configparser.ConfigParser()
    parser.read(path, encoding="utf-8")
    table = dict(DEFAULT_TABLE)
    if parser.has_section("per_day_cents"):
        for tier, value in parser.items("per_day_cents"):
            table[tier] = int(value)
    return table


def late_fee(days_late, tier, table=None):
    """Fee in cents for a loan returned days_late days after its due date."""
    if table is None:
        table = load_fee_table()
    chargeable = max(0, days_late - config.GRACE_DAYS)
    return min(chargeable * table[tier], config.MAX_FEE_CENTS)
