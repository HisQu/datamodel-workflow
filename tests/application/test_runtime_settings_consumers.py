"""Runtime consumers use captured typed policies and unwrap secrets only for I/O."""

from unittest.mock import Mock

import pytest
from fastapi import Response
from jose import jwt

from datamodel_workflow.runtime import github_auth
from datamodel_workflow.runtime import authentication as auth
from datamodel_workflow.http_transport import auth_routes
from datamodel_workflow.http_transport import request_logging
from datamodel_workflow.runtime.settings.deployment import (
    load_auth_policy_settings,
    load_github_settings,
    load_http_settings,
    load_jwt_settings,
    load_mail_settings,
)


def test_auth_uses_injected_policy_without_changing_lazy_signing_settings(monkeypatch):
    policy = load_auth_policy_settings(
        environ={
            "ACCESS_TTL_SECONDS": "123",
            "JWT_ISSUER": "test-issuer",
            "COOKIE_DOMAIN": "example.test",
            "COOKIE_SECURE": "false",
            "COOKIE_SAMESITE": "strict",
            "REFRESH_TTL_SECONDS": "456",
        }
    )
    monkeypatch.setattr(auth, "auth_policy_settings", policy)
    signing = Mock(
        return_value=load_jwt_settings(
            environ={"JWT_SECRET": "test-signing-secret-with-32-bytes!"}
        )
    )
    monkeypatch.setattr(auth, "get_jwt_settings", signing)
    now = int(auth.time.time())
    monkeypatch.setattr(auth.time, "time", lambda: now)
    response = Response()
    auth_routes.set_refresh_cookies(response, "test-refresh", "test-csrf")
    signing.assert_not_called()
    cookies = response.headers.getlist("set-cookie")
    assert len(cookies) == 2
    assert all(
        "Domain=example.test" in cookie
        and "Max-Age=456" in cookie
        and "SameSite=strict" in cookie
        for cookie in cookies
    )
    assert all("Secure" not in cookie for cookie in cookies)
    token = auth.make_access_token("test-user")
    assert jwt.get_unverified_claims(token) == {
        "sub": "test-user",
        "iat": now,
        "exp": now + 123,
        "iss": "test-issuer",
    }
    assert auth.verify_access_token(token)["sub"] == "test-user"
    assert signing.call_count == 2


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "send", [auth.send_verification_email, auth.send_password_reset_email]
)
async def test_mail_secret_is_unwrapped_at_sender_io(monkeypatch, send):
    settings = load_mail_settings(
        environ={
            "RESEND_API_KEY": "test-mail-secret",
            "SEND_EMAILS": "true",
            "MAIL_FROM": "sender@example.test",
            "FRONTEND_ORIGIN": "https://frontend.example.test",
        }
    )
    monkeypatch.setattr(auth, "mail_settings", settings)
    monkeypatch.setattr(auth.resend, "api_key", None)
    captured = []

    def deliver(message):
        assert auth.resend.api_key == "test-mail-secret"
        captured.append(message)

    monkeypatch.setattr(auth.resend.Emails, "send", deliver)
    assert "test-mail-secret" not in repr(settings)
    assert "api_key" not in settings.model_dump()
    await send("recipient@example.test", "test-code", locale="en")
    assert captured[0]["from"] == "sender@example.test"
    assert "https://frontend.example.test/" in captured[0]["html"]
    assert "test-mail-secret" not in str(captured)


def test_github_app_retains_escaped_newline_and_lazy_key_path_loading(tmp_path):
    settings = load_github_settings(
        environ={
            "GITHUB_APP_ID": "test-app",
            "GITHUB_APP_INSTALLATION_ID": "test-installation",
            "GITHUB_APP_PRIVATE_KEY": "test-key\\nsecond-line",
        }
    )
    app = github_auth.GitHubAppAuth.from_settings(settings)
    assert app.is_configured()
    assert app._private_key_value() == "test-key\nsecond-line"
    assert "test-key" not in repr(app.private_key)
    path = tmp_path / "test-key.pem"
    from_path = github_auth.GitHubAppAuth.from_settings(
        load_github_settings(
            environ={
                "GITHUB_APP_ID": "test-app",
                "GITHUB_APP_INSTALLATION_ID": "test-installation",
                "GITHUB_APP_PRIVATE_KEY_PATH": str(path),
            }
        )
    )
    assert from_path.is_configured()
    path.write_text("test-file-key", encoding="utf-8")
    assert from_path._private_key_value() == "test-file-key"


@pytest.mark.parametrize("configured, limit", [("invalid", 1000), ("-1", 0), ("3", 3)])
def test_request_logging_uses_typed_fallback_and_limit(monkeypatch, configured, limit):
    settings = load_http_settings(environ={"REQUEST_LOG_MAX_BODY_CHARS": configured})
    monkeypatch.setattr(request_logging, "http_settings", settings)
    assert settings.request_log_max_body_chars == limit
    expected = "abcdef" if limit == 1000 else "abcdef"[:limit] + "...[truncated]"
    assert (
        request_logging.sanitize_request_body_for_logging(b"abcdef", path="/api/public")
        == expected
    )
