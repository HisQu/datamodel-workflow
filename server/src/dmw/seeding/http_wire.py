"""The HTTP exchange seeding's API client speaks, independent of how it is carried: a
request, its response and the transport that sends one (urllib or an in-process app)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final, Protocol

if TYPE_CHECKING:
    from collections.abc import Mapping

API_PATH_PREFIX: Final = "/api"
JSON_MEDIA_TYPE: Final = "application/json"
JSON_LINES_MEDIA_TYPE: Final = "application/x-ndjson"


@dataclass(frozen=True, slots=True)
class HttpRequest:
    method: str
    path: str
    """Under `/api`, for example `/api/projects`."""
    query: Mapping[str, str] = field(default_factory=dict)
    body: bytes | None = None
    content_type: str | None = None
    bearer_token: str | None = None


@dataclass(frozen=True, slots=True)
class HttpResponse:
    status: int
    body: bytes


class HttpTransport(Protocol):
    def send(self, request: HttpRequest) -> HttpResponse:
        """The server's response; raises `SeedingFailedError` if it cannot be reached."""
        ...
