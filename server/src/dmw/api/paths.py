"""Where the API lives under the one public origin (Q-35, Q-65).

The web app, the API and the public IRIs share one origin. A small web server serves the
app and forwards `/api/...` and the IRI base path to this server without stripping
anything, so a path means the same in the browser, behind the proxy and in the logs.
"""

from __future__ import annotations

from typing import Final

API_PATH_PREFIX: Final = "/api"
"""Every HTTP route and WebSocket of the server is under this prefix, except the IRI
resolver, which stays at the path of `data.identifiers.iri_base` (ADR-0012)."""


def api_path(route_path: str) -> str:
    """The path a client uses for a route path written without the prefix."""
    return f"{API_PATH_PREFIX}{route_path}"
