"""Exception types. Input errors are also ValueErrors, so callers can catch either."""


class ShipkitError(Exception):
    """Base class for all shipkit errors."""


class InvalidAddress(ShipkitError, ValueError):
    """An address is missing a field or has a bad value."""


class InvalidPostcode(InvalidAddress):
    """A postcode does not match the format of its country."""


class InvalidParcel(ShipkitError, ValueError):
    """A parcel has a bad size or weight."""


class OverweightError(ShipkitError, ValueError):
    """A parcel is heavier than the largest rate bracket."""


class ManifestError(ShipkitError, ValueError):
    """A manifest row cannot be written."""
