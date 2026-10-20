"""Where the API lives under the one public origin (Q-35, Q-65).

The web app, the API and the IRI resolver share one origin. A small web server serves the
app and forwards `/api/...` and `/id/...` to this server without stripping anything, so a
path means the same in the browser, behind the proxy and in the logs.
"""

from __future__ import annotations

from typing import Final

API_PATH_PREFIX: Final = "/api"
"""Every HTTP route and WebSocket of the server is under this prefix, except the IRI
resolver."""

IRI_RESOLVER_PATH: Final = "/id"
"""Where the server resolves the IRIs it issued, whatever `data.identifiers.iri_base` is.
The base is only their public name: on the server's own host it is `{origin}/id`, behind
w3id.org a redirect sends `{base}/...` here (docs/components/identifiers.md)."""


def api_path(route_path: str) -> str:
    """The path a client uses for a route path written without the prefix."""
    return f"{API_PATH_PREFIX}{route_path}"
