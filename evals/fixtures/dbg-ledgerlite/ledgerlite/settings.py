"""Business settings. Values can be changed by the host application at start-up."""

from zoneinfo import ZoneInfo

BUSINESS_TZ_NAME = "America/Chicago"
DEFAULT_CURRENCY = "USD"
PAYMENT_TERMS_DAYS = 30

# Multipliers used when a SKU has no explicit price for a tier.
TIER_MULTIPLIERS = {
    "retail": "1",
    "member": "0.9",
    "wholesale": "0.8",
}


def business_tz() -> ZoneInfo:
    return ZoneInfo(BUSINESS_TZ_NAME)
