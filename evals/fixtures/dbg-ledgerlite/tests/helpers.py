from datetime import datetime, timezone

from ledgerlite.catalog import Catalog
from ledgerlite.invoice import Customer, Invoice

PRICES = """sku,tier,price
PLAN-BASIC,retail,20.00
PLAN-PRO,retail,50.00
SEAT,retail,8.00
SEAT,wholesale,6.00
SUPPORT-HR,retail,120.00
"""


def catalog():
    return Catalog.from_csv(PRICES)


def utc(*args):
    return datetime(*args, tzinfo=timezone.utc)


def invoice(number="INV-1", tier="retail", region="north", issued=None, customer=None):
    customer = customer or Customer(id=f"C-{number}", name=f"Customer {number}", tier=tier, region=region)
    return Invoice(number, customer, issued or utc(2024, 5, 15, 12, 0))
