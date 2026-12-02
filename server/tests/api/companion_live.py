"""Helpers of the opt-in live tests that sign in through DMW's real bridge and a real Hydra:
a DMW server on a loopback port, and a small browser that keeps cookies and follows
redirects by hand. Fictional users and secrets only."""

from __future__ import annotations

import base64
import http.cookiejar
import json
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from contextlib import contextmanager
from http import HTTPStatus
from typing import TYPE_CHECKING, Final, override

import uvicorn

from dmw.api.application import create_app
from dmw.api.browser_sessions import SESSION_TAG_PARAMETER
from dmw.kernel.json_forms import compact_json_text

if TYPE_CHECKING:
    from collections.abc import Iterator

    from dmw.kernel.config import DmwSettings

DMW_PORT: Final = 8086
DMW_ORIGIN: Final = f"http://localhost:{DMW_PORT}"
ENGINE_ADMIN: Final = "http://127.0.0.1:10219"
ISSUER: Final = "http://host.docker.internal:10218"
CLIENT_ID: Final = "dmw-researchspace"
RESEARCHSPACE_ORIGIN: Final = "http://localhost:10217"
CALLBACK: Final = f"{RESEARCHSPACE_ORIGIN}/sso/callback?client_name=OidcClient"


def companion_configuration(service_token_sha256: str) -> str:
    """Tables of the test settings (appended inside `[accounts]`, before the hashing table).
    The gateway's service token is configured by its SHA-256 only."""
    return f"""
[accounts.companion_identity]
engine_admin_url = "{ENGINE_ADMIN}"
issuer = "{ISSUER}"
revocation_retry_seconds = 1

[[accounts.companion_identity.apps]]
app_id = "researchspace"
client_id = "{CLIENT_ID}"
scopes = ["openid", "profile"]
roles = ["dmw-editor"]
service_token_sha256 = "{service_token_sha256}"

[accounts.session_cookie]
name = "dmw_session"
secure = false
same_site = "lax"
"""


COMPANION_CONFIGURATION: Final = companion_configuration(
    "c85524cb98bce24bc79f93d3a88a6b02f9fb2a7157895b0586d1592ddca98a97"
)


@contextmanager
def serve_dmw(settings: DmwSettings, *, port: int = DMW_PORT) -> Iterator[None]:
    """Run the DMW application on `port` until the block ends."""
    config = uvicorn.Config(
        create_app(settings), host="127.0.0.1", port=port, log_level="warning", lifespan="on"
    )
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 30
    while not server.started:
        if time.monotonic() > deadline:
            server.should_exit = True
            message = "The DMW server did not start."
            raise RuntimeError(message)
        # Await the serving thread's startup flag within the existing deadline.
        time.sleep(0.05)
    try:
        yield
    finally:
        server.should_exit = True
        thread.join(timeout=30)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    @override
    def redirect_request(self, *_arguments: object, **_keywords: object) -> None:
        return None


class Browser:
    """One person's browser: its own cookie jar, redirects followed by `follow`, and the tag of
    the DMW session it signed in to, which DMW's sign-in page sends on with a continuation."""

    def __init__(self) -> None:
        self.cookies = http.cookiejar.CookieJar()
        self.session_tag: str | None = None
        self._opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.cookies), _NoRedirect()
        )

    def get(self, url: str, headers: dict[str, str] | None = None) -> tuple[int, str, bytes]:
        return self._send(urllib.request.Request(url, headers=headers or {}))  # noqa: S310

    def post_json(self, url: str, body: dict[str, object] | list[str]) -> tuple[int, str, bytes]:
        status, location, answer = self.post(
            url, compact_json_text(body).encode(), "application/json"
        )
        if url == f"{DMW_ORIGIN}/api/accounts/sessions" and status == HTTPStatus.CREATED:
            self.session_tag = json.loads(answer)["session"]["session_tag"]
        return status, location, answer

    def post(
        self, url: str, body: bytes, media_type: str, headers: dict[str, str] | None = None
    ) -> tuple[int, str, bytes]:
        request = urllib.request.Request(  # noqa: S310
            url,
            data=body,
            headers={"Content-Type": media_type, **(headers or {})},
            method="POST",
        )
        return self._send(request)

    def follow(self, url: str, *, stop_at: str, limit: int = 20) -> tuple[int, str]:
        """GET `url` and follow redirects until one points at `stop_at` (a URL prefix) or the
        chain ends. Returns the last status and URL (the redirect target when stopped)."""
        for _ in range(limit):
            status, location, _body = self.get(url)
            if os.environ.get("COMPANION_LIVE_TRACE"):
                print(status, url[:110], "->", location[:110])  # noqa: T201 - opt-in tracing
            if status not in {301, 302, 303, 307}:
                return status, url
            target = urllib.parse.urljoin(url, location)
            if target.startswith(stop_at):
                return status, target
            url = self._signed_in_continuation(target) or target
        message = "Too many redirects."
        raise RuntimeError(message)

    def _signed_in_continuation(self, target: str) -> str | None:
        """What DMW's sign-in page does for a signed-in tab sent there by the bridge: it
        continues to the bridge, naming its session (`dmw.api.browser_sessions`)."""
        if self.session_tag is None or not target.startswith(f"{DMW_ORIGIN}/login?"):
            return None
        query = urllib.parse.parse_qs(urllib.parse.urlsplit(target).query)
        if "companion_login" not in query:
            return None
        path = query["companion_login"][0]
        return f"{DMW_ORIGIN}{path}&{SESSION_TAG_PARAMETER}={self.session_tag}"

    def _send(self, request: urllib.request.Request) -> tuple[int, str, bytes]:
        try:
            with self._opener.open(request, timeout=30) as response:
                return response.status, response.headers.get("Location", ""), response.read()
        except urllib.error.HTTPError as error:
            return error.code, error.headers.get("Location", ""), error.read()


USER_PREFIX: Final = "http://www.researchspace.org/resource/user/"


def sign_in_to_researchspace(browser: Browser, user_email: str, password: str) -> str:
    """Sign in to DMW, then open ResearchSpace through rs-gateway: ResearchSpace sends the
    browser to Hydra, Hydra to DMW's bridge, and back to ResearchSpace's callback. Returns
    the app subject ResearchSpace's session names (its `?__useruri__`)."""
    status, _, _ = browser.post_json(
        f"{DMW_ORIGIN}/api/accounts/sessions",
        {"email": user_email, "password": password, "transport": "cookie"},
    )
    assert status == 201
    status, url = browser.follow(f"{RESEARCHSPACE_ORIGIN}/login", stop_at="urn:never")
    assert status == 200, (status, url)
    assert url.startswith(RESEARCHSPACE_ORIGIN), url
    rows = researchspace_query(browser, "SELECT ?u WHERE { BIND(?__useruri__ AS ?u) }")
    (user,) = (row["u"]["value"] for row in rows)
    assert user.startswith(USER_PREFIX), user
    return user.removeprefix(USER_PREFIX)


def researchspace_query(browser: Browser, sparql: str) -> list[dict[str, dict[str, str]]]:
    """A SPARQL query through ResearchSpace's own endpoint, as the signed-in browser."""
    status, _, body = browser.post(
        f"{RESEARCHSPACE_ORIGIN}/sparql",
        sparql.encode(),
        "application/sparql-query",
        {"Accept": "application/sparql-results+json"},
    )
    assert status == 200, (status, body[:300])
    rows: list[dict[str, dict[str, str]]] = json.loads(body)["results"]["bindings"]
    return rows


def exchange_code(code: str, *, secret: str, redirect_uri: str = CALLBACK) -> dict[str, object]:
    """The app's back-channel call: trade the code for tokens at the engine."""
    body = urllib.parse.urlencode(
        {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
            "client_id": CLIENT_ID,
            "client_secret": secret,
        }
    ).encode()
    request = urllib.request.Request(  # noqa: S310
        f"{ISSUER}/oauth2/token",
        data=body,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310
            decoded: dict[str, object] = json.loads(response.read())
            return decoded
    except urllib.error.HTTPError as error:
        decoded = json.loads(error.read())
        return {"http_status": error.code, **decoded}


def id_token_claims(token: str) -> dict[str, object]:
    """The payload of an identity token. The signature is checked by the real app (RS)."""
    payload = token.split(".")[1]
    claims: dict[str, object] = json.loads(
        base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4))
    )
    return claims


def authorization_url(*, state: str, nonce: str, redirect_uri: str = CALLBACK) -> str:
    query = urllib.parse.urlencode(
        {
            "client_id": CLIENT_ID,
            "response_type": "code",
            "scope": "openid profile",
            "redirect_uri": redirect_uri,
            "state": state,
            "nonce": nonce,
        }
    )
    return f"{ISSUER}/oauth2/auth?{query}"
