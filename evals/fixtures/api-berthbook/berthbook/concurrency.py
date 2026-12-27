"""ETags and If-Match (docs/api-guidelines.rst rules 12 to 15)."""
from __future__ import annotations

from .web import ApiError


def etag(row: dict) -> str:
    """The strong ETag of a stored row: its version in quotes, for example "3"."""
    return f'"{row["version"]}"'


def check_if_match(req, row: dict) -> None:
    """428 when If-Match is missing, 412 when it is not the current ETag of `row`."""
    value = req.header("If-Match")
    if value is None or not value.strip():
        raise ApiError(428, "precondition_required", "Send If-Match with the ETag of your last read.")
    if value.strip() != etag(row):
        raise ApiError(412, "precondition_failed",
                       "The resource changed after you read it. Read it again and retry.")
