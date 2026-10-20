"""Security headers on every HTTP response of the server (security review L-1).

The server answers JSON, files and problem details, never pages, so its policy forbids
everything a browser could load or run from them, and framing. The interactive API docs
(`server.api_documentation`) are pages that load Swagger UI or ReDoc from a CDN; they keep
the other headers but get no content policy. The web app's own headers, and HSTS, come
from the web container (frontend/nginx.conf). WebSockets pass through untouched.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, final

if TYPE_CHECKING:
    from collections.abc import Iterable

    from starlette.types import ASGIApp, Message, Receive, Scope, Send

API_CONTENT_SECURITY_POLICY: Final = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'"
SECURITY_HEADERS: Final[tuple[tuple[bytes, bytes], ...]] = (
    (b"x-content-type-options", b"nosniff"),
    (b"referrer-policy", b"no-referrer"),
    (b"x-frame-options", b"DENY"),
)
_CONTENT_SECURITY_POLICY: Final = b"content-security-policy"


@final
class SecurityHeadersMiddleware:
    """Adds the headers a response does not set itself."""

    __slots__ = ("_app", "_pages")

    def __init__(self, app: ASGIApp, *, documentation_pages: Iterable[str] = ()) -> None:
        self._app = app
        self._pages = frozenset(documentation_pages)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return
        added = list(SECURITY_HEADERS)
        if scope["path"] not in self._pages:
            added.append((_CONTENT_SECURITY_POLICY, API_CONTENT_SECURITY_POLICY.encode()))

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                present = {name.lower() for name, _ in headers}
                headers.extend((name, value) for name, value in added if name not in present)
                message = {**message, "headers": headers}
            await send(message)

        await self._app(scope, receive, send_with_headers)
