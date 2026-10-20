"""The HTTP transport of the seed command, on the standard library."""

from __future__ import annotations

import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.seeding.api_client import HttpResponse
from dmw.seeding.failures import SeedingFailedError

if TYPE_CHECKING:
    from dmw.seeding.api_client import HttpRequest

_ALLOWED_SCHEMES: Final = frozenset({"http", "https"})
REQUEST_TIMEOUT_SECONDS: Final = 120.0
"""Proposing the seed runs every check on the new model version; that takes a while."""


@dataclass(frozen=True, slots=True)
class UrllibTransport:
    origin: str
    """The server's origin, for example `http://127.0.0.1:8000`; paths add `/api`."""
    request_timeout_seconds: float = REQUEST_TIMEOUT_SECONDS

    def __post_init__(self) -> None:
        if self.request_timeout_seconds <= 0:
            message = "The seed request timeout must be greater than zero."
            raise SeedingFailedError(message)
        parsed = urllib.parse.urlsplit(self.origin)
        if (
            parsed.scheme not in _ALLOWED_SCHEMES
            or not parsed.netloc
            or parsed.path not in {"", "/"}
        ):
            message = f"Name the server as an http(s) origin without a path, not {self.origin!r}."
            raise SeedingFailedError(message)

    def send(self, request: HttpRequest) -> HttpResponse:
        url = self.origin.rstrip("/") + request.path
        if request.query:
            url += "?" + urllib.parse.urlencode(dict(request.query))
        headers = {"Accept": "application/json"}
        if request.content_type is not None:
            headers["Content-Type"] = request.content_type
        if request.bearer_token is not None:
            headers["Authorization"] = f"Bearer {request.bearer_token}"
        prepared = urllib.request.Request(  # noqa: S310 - the scheme is checked above
            url, data=request.body, headers=headers, method=request.method
        )
        try:
            with urllib.request.urlopen(prepared, timeout=self.request_timeout_seconds) as response:  # noqa: S310
                return HttpResponse(status=response.status, body=response.read())
        except urllib.error.HTTPError as error:
            with error:
                return HttpResponse(status=error.code, body=error.read())
        except (urllib.error.URLError, TimeoutError) as error:
            message = f"The DMW server at {self.origin} cannot be reached: {error}"
            raise SeedingFailedError(message) from error
