"""A test client that acts as the browser tab of a cookie session: like the web app, it names
that session in every request (`dmw.api.browser_sessions`)."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING

from dmw.accounts import SystemClock
from dmw.api.browser_sessions import SESSION_TAG_HEADER

if TYPE_CHECKING:
    import pytest
    from fastapi.testclient import TestClient
    from httpx2 import Response


def act_as_tab_of(client: TestClient, login: Response) -> str:
    """After a cookie sign-in, `client` names the session it started in every request, as the
    tab that signed in does. Returns the session's tag."""
    tag: str = login.json()["session"]["session_tag"]
    client.headers[SESSION_TAG_HEADER] = tag
    return tag


def tab_headers(session_tag: str, *, csrf_token: str | None = None) -> dict[str, str]:
    """The headers of one request of the tab whose session has `session_tag`."""
    headers = {SESSION_TAG_HEADER: session_tag}
    if csrf_token is not None:
        headers["X-CSRF-Token"] = csrf_token
    return headers


def expire_every_session(monkeypatch: pytest.MonkeyPatch) -> None:
    """Moves the accounts clock a year on, for the rest of the test: every session started so
    far has expired, while its cookie is still sent."""
    now = SystemClock.now
    monkeypatch.setattr(SystemClock, "now", lambda clock: now(clock) + timedelta(days=366))
