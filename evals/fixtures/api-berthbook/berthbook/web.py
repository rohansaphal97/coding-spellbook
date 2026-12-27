"""The small HTTP layer: requests, responses, errors and the router."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Callable


class ApiError(Exception):
    """An error answer. The app turns it into the error body of docs/api-guidelines.rst rule 8."""

    def __init__(self, status: int, code: str, message: str, details: list | None = None,
                 headers: dict | None = None) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.details = details
        self.headers = dict(headers or {})

    def body(self, request_id: str) -> dict:
        err = {"code": self.code, "message": self.message, "request_id": request_id}
        if self.details is not None:
            err["details"] = self.details
        return {"error": err}


def not_found(what: str = "resource") -> ApiError:
    return ApiError(404, "not_found", f"There is no such {what}.")


def forbidden() -> ApiError:
    return ApiError(403, "forbidden", "Your role may not do this.")


def conflict(code: str, message: str) -> ApiError:
    return ApiError(409, code, message)


def _reject_constant(name: str):
    raise ValueError(f"{name} is not JSON")


@dataclass
class Response:
    status: int
    body: dict | None = None
    headers: dict = field(default_factory=dict)


class Request:
    def __init__(self, method: str, path: str, query: dict | None, headers: dict | None,
                 body: bytes | None, store) -> None:
        self.method = method.upper()
        self.path = path
        self.query = {k: v for k, v in (query or {}).items()}
        self._headers = {k.lower(): v for k, v in (headers or {}).items()}
        self.raw = body
        self.store = store
        self.params: dict[str, str] = {}
        self.request_id = ""

    def header(self, name: str, default: str | None = None) -> str | None:
        return self._headers.get(name.lower(), default)

    def media_type(self) -> str:
        return (self.header("Content-Type") or "").split(";")[0].strip().lower()

    def has_body(self) -> bool:
        return bool(self.raw and self.raw.strip())

    def json(self, media: str = "application/json") -> dict:
        """The body as a dict: 415 for another media type, 400 when it is not a JSON object."""
        if self.media_type() != media:
            raise ApiError(415, "unsupported_media_type", f"Send the body as {media}.")
        try:
            data = json.loads((self.raw or b"").decode("utf-8"), parse_constant=_reject_constant)
        except (ValueError, UnicodeDecodeError):
            raise ApiError(400, "malformed_json", "The body is not valid JSON.") from None
        if not isinstance(data, dict):
            raise ApiError(400, "malformed_json", "The body must be a JSON object.")
        return data

    def merge_patch(self) -> dict:
        return self.json("application/merge-patch+json")


Handler = Callable[[Request], Response]


class Router:
    def __init__(self) -> None:
        self.routes: list[tuple[str, re.Pattern, Handler]] = []

    def add(self, method: str, pattern: str, handler: Handler) -> None:
        regex = re.compile("^" + re.sub(r"\{(\w+)\}", r"(?P<\1>[^/]+)", pattern) + "$")
        self.routes.append((method.upper(), regex, handler))

    def match(self, method: str, path: str) -> tuple[Handler, dict]:
        allowed = set()
        for route_method, regex, handler in self.routes:
            found = regex.match(path)
            if not found:
                continue
            if route_method == method:
                return handler, found.groupdict()
            allowed.add(route_method)
        if allowed:
            raise ApiError(405, "method_not_allowed", f"Use one of: {', '.join(sorted(allowed))}.",
                           headers={"Allow": ", ".join(sorted(allowed))})
        raise not_found("path")
