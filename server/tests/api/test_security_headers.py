"""Security headers and the API docs (security review L-1): the server's responses forbid
loading, running and framing; the docs are off unless configured; the web container sends
the app's content policy, nosniff, a referrer policy and, behind TLS, HSTS."""

from __future__ import annotations

import re
from pathlib import Path
from typing import TYPE_CHECKING, Final

from fastapi.testclient import TestClient

from dmw.api.application import create_app

if TYPE_CHECKING:
    from dmw.kernel.config import DmwSettings

NGINX: Final = (Path(__file__).resolve().parents[3] / "frontend" / "nginx.conf").read_text(
    encoding="utf-8"
)
DOCUMENTATION: Final = ("/api/docs", "/api/redoc", "/api/openapi.json")
# L-1: the server answers JSON, files and problem details, never pages, so a browser may load
# or run nothing from them, frame them or rebase their links; any further directive loosens that.
SERVER_POLICY: Final = {"default-src": "'none'", "frame-ancestors": "'none'", "base-uri": "'none'"}


def _directives(policy: str) -> dict[str, str]:
    parts = [part.strip().split(" ", 1) for part in policy.split(";") if part.strip()]
    directives = dict(parts)
    # CSP3, "parse a serialized CSP": a browser keeps a repeated directive's first value only.
    assert len(directives) == len(parts), f"repeated directive in {policy!r}"
    return directives


def _with_documentation(settings: DmwSettings) -> DmwSettings:
    server = settings.server.model_copy(update={"api_documentation": True})
    return settings.model_copy(update={"server": server})


def test_server_responses_forbid_loading_running_and_framing(
    unreachable_mongo_settings: DmwSettings,
) -> None:
    with TestClient(create_app(unreachable_mongo_settings)) as client:
        for response in (client.get("/api/health/live"), client.get("/api/no-such-route")):
            assert _directives(response.headers["content-security-policy"]) == SERVER_POLICY
            assert response.headers["x-content-type-options"] == "nosniff"
            assert response.headers["referrer-policy"] == "no-referrer"
            assert response.headers["x-frame-options"] == "DENY"


def test_the_api_docs_are_off_by_default(unreachable_mongo_settings: DmwSettings) -> None:
    assert unreachable_mongo_settings.server.api_documentation is False
    with TestClient(create_app(unreachable_mongo_settings)) as client:
        for path in DOCUMENTATION:
            assert client.get(path).status_code == 404, path


def test_configured_docs_are_served_and_their_pages_may_load_swagger(
    unreachable_mongo_settings: DmwSettings,
) -> None:
    with TestClient(create_app(_with_documentation(unreachable_mongo_settings))) as client:
        docs = client.get("/api/docs")
        schema = client.get("/api/openapi.json")

    assert docs.status_code == 200
    assert "content-security-policy" not in docs.headers
    assert docs.headers["x-content-type-options"] == "nosniff"
    assert schema.status_code == 200
    assert _directives(schema.headers["content-security-policy"]) == SERVER_POLICY


def test_the_web_container_sends_the_apps_headers_on_every_location() -> None:
    policy = re.search(r'"(default-src[^"]+)"', NGINX)
    assert policy is not None
    directives = _directives(policy[1])
    assert directives["default-src"] == "'self'"
    assert directives["connect-src"] == "'self' ws://$http_host wss://$http_host", "own origin"
    # The app frames itself for the split view's side page (web-app.md WA-2); nobody else may.
    assert directives["frame-ancestors"] == "'self'"
    assert re.search(r'map \$uri \$app_frame_options \{[^}]*default "SAMEORIGIN";', NGINX)
    assert directives["object-src"] == "'none'"
    assert "https:" not in directives["script-src"], "scripts come from the app's origin only"
    for header in (
        "Content-Security-Policy",
        "X-Content-Type-Options",
        "Referrer-Policy",
        "X-Frame-Options",
        "Strict-Transport-Security",
    ):
        assert f"add_header {header} " in NGINX, header
    # A location with its own add_header would drop every header set for the server. Every
    # location is read whole (none nests a block that could hide one), and none sets one.
    starts = re.findall(r"^\s*location ", NGINX, flags=re.MULTILINE)
    locations = re.findall(r"^\s*location [^{]*\{[^{}]*\}", NGINX, flags=re.MULTILINE)
    assert starts
    assert len(locations) == len(starts), "a location nests a block: read it whole"
    assert all("add_header" not in location for location in locations)
    assert re.search(r"map \$http_x_forwarded_proto \$strict_transport_security", NGINX)
