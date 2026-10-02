from starlette.requests import Request
from types import SimpleNamespace
from unittest.mock import AsyncMock, call
from fastapi import FastAPI, HTTPException
from httpx import ASGITransport, AsyncClient
from pymongo.errors import (
    DuplicateKeyError,
    OperationFailure,
    ServerSelectionTimeoutError,
)
import pytest

from datamodel_workflow.runtime import authentication as auth_module
from datamodel_workflow.http_transport import auth_routes, auth_dependencies
from datamodel_workflow.http_transport.authentication import RegisterIn


pytest_plugins = ("tests.support.mongo",)


def _build_request(accept_language: str = "en") -> Request:
    return Request(
        {
            "type": "http",
            "method": "GET",
            "path": "/",
            "headers": [(b"accept-language", accept_language.encode("latin-1"))],
        }
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "name, specification, dropped, created",
    [
        (
            "refresh_tokens",
            {"key": [("expires_at", 1)]},
            [call("expires_at_1")],
            [call("expires_at", expireAfterSeconds=0, name="expires_at_1")],
        ),
        (
            "verification_tokens",
            {"key": [("expires_at", 1)], "expireAfterSeconds": 0},
            [],
            [],
        ),
    ],
    ids=("recreate-legacy-index", "keep-ttl-index"),
)
async def test_ensure_expires_ttl_index_preserves_or_repairs_expiry(
    name, specification, dropped, created
):
    collection = SimpleNamespace(
        index_information=AsyncMock(return_value={"expires_at_1": specification}),
        drop_index=AsyncMock(),
        create_index=AsyncMock(),
    )
    await auth_module._ensure_expires_ttl_index(collection, name)
    assert collection.drop_index.await_args_list == dropped
    assert collection.create_index.await_args_list == created


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "error,status",
    [
        (RuntimeError("private duplicate key wording"), 500),
        (DuplicateKeyError("private duplicate credentials"), 409),
    ],
)
async def test_registration_duplicate_classification_is_typed_and_safe(
    monkeypatch, caplog, error, status
):
    collection = SimpleNamespace(insert_one=AsyncMock(side_effect=error))
    monkeypatch.setattr(
        auth_module, "get_collection", AsyncMock(return_value=collection)
    )
    monkeypatch.setattr(
        auth_module, "ph", SimpleNamespace(hash=lambda _password: "test hash")
    )
    with pytest.raises(HTTPException) as failure:
        await auth_routes.register(
            RegisterIn(
                username="tester", email="tester@example.org", password="testpassword"
            ),
            _build_request(),
        )
    assert failure.value.status_code == status
    assert "private" not in str(failure.value.detail) + caplog.text
    if status == 500:
        assert failure.value.detail["code"] == "internal_error"
        assert failure.value.detail["error_id"] in caplog.text


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "error,status,calls",
    [
        (RuntimeError("private driver URL"), 500, 1),
        (ServerSelectionTimeoutError("private driver URL"), 503, 2),
    ],
)
async def test_authentication_db_faults_keep_retry_and_safe_diagnostics(
    monkeypatch, caplog, error, status, calls
):
    collection = SimpleNamespace(find_one=AsyncMock(side_effect=error))
    monkeypatch.setattr(
        auth_module, "get_collection", AsyncMock(return_value=collection)
    )
    monkeypatch.setattr(
        auth_module, "verify_access_token", lambda *_args, **_kwargs: {"sub": "a" * 24}
    )
    with pytest.raises(HTTPException) as failure:
        await auth_dependencies.get_current_user(
            _build_request(), Authorization="Bearer valid"
        )
    assert failure.value.status_code == status
    assert collection.find_one.await_count == calls
    assert "private driver URL" not in str(failure.value.detail) + caplog.text
    if status == 500:
        assert failure.value.detail["code"] == "internal_error"


@pytest.mark.asyncio
async def test_index_missing_uses_driver_code_not_exception_text():
    missing = SimpleNamespace(
        drop_index=AsyncMock(side_effect=OperationFailure("private", code=27))
    )
    await auth_module._drop_index_if_exists(missing, "expires_at_1")
    faulty = SimpleNamespace(
        drop_index=AsyncMock(side_effect=RuntimeError("index not found private"))
    )
    with pytest.raises(RuntimeError):
        await auth_module._drop_index_if_exists(faulty, "expires_at_1")


@pytest.mark.integration
@pytest.mark.asyncio
async def test_verification_and_reset_consume_challenges_and_revoke_sessions(
    monkeypatch, disposable_mongo
):
    async def collection(_database, name):
        return disposable_mongo[name]

    monkeypatch.setattr(auth_module, "get_collection", collection)
    monkeypatch.setattr(
        auth_module,
        "mail_settings",
        auth_module.mail_settings.model_copy(update={"send_emails": False}),
    )
    monkeypatch.setattr(
        auth_module,
        "auth_policy_settings",
        auth_module.auth_policy_settings.model_copy(
            update={"cookie_domain": "auth.test", "cookie_secure": False}
        ),
    )
    app = FastAPI()
    app.include_router(auth_routes.router, prefix="/auth")
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://auth.test"
    ) as client:
        credentials = {
            "username": "lifecycle",
            "email": "lifecycle@example.org",
            "password": "before-reset-password",
        }
        registered = await client.post("/auth/register", json=credentials)
        assert registered.status_code == 200
        verification = await client.post(
            "/auth/verify-email/request", json={"email": credentials["email"]}
        )
        verification_token = verification.json()["dev_token"]
        confirmed = await client.post(
            "/auth/verify-email/confirm", json={"token": verification_token}
        )
        assert confirmed.json() == {"success": True}
        replay = await client.post(
            "/auth/verify-email/confirm", json={"token": verification_token}
        )
        assert replay.status_code == 400
        already_verified = await client.post(
            "/auth/verify-email/request", json={"email": credentials["email"]}
        )
        assert already_verified.json() == {"success": True}
        login = {"login": credentials["email"], "password": credentials["password"]}
        assert (await client.post("/auth/login", json=login)).status_code == 200
        assert client.cookies.get("refresh_token")
        sessions = disposable_mongo[auth_module.REFRESH_TOKENS_COLLECTION]
        assert await sessions.count_documents({"revoked_at": None}) == 1
        reset = await client.post(
            "/auth/password-reset/request", json={"email": credentials["email"]}
        )
        reset_payload = {
            "token": reset.json()["dev_token"],
            "new_password": "after-reset-password",
        }
        changed = await client.post("/auth/password-reset/confirm", json=reset_payload)
        assert changed.json() == {"success": True}
        assert not client.cookies.get("refresh_token")
        assert await sessions.count_documents({"revoked_at": None}) == 0
        assert (await client.post("/auth/login", json=login)).status_code == 401
        login["password"] = reset_payload["new_password"]
        assert (await client.post("/auth/login", json=login)).status_code == 200
        assert (
            await client.post("/auth/password-reset/confirm", json=reset_payload)
        ).status_code == 400
        unknown = await client.post(
            "/auth/password-reset/request", json={"email": "unknown@example.org"}
        )
        assert unknown.json() == {"success": True}
