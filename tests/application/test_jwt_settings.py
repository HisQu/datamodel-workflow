"""JWT startup configuration fails safely before any database initialization."""

import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, Mock

import pytest
from fastapi import HTTPException
from jose import jwt
from pydantic import ValidationError
from pydantic_settings import SettingsError

from datamodel_workflow.runtime import authentication as auth
from datamodel_workflow.http_transport import auth_dependencies
from datamodel_workflow.runtime.settings.deployment import (
    get_jwt_settings,
    load_jwt_settings,
)


@pytest.fixture(autouse=True)
def isolated_jwt_settings():
    get_jwt_settings.cache_clear()
    yield
    get_jwt_settings.cache_clear()


@pytest.mark.parametrize("secret", [None, "", "please-change-me", "a" * 31, "ü" * 15])
@pytest.mark.asyncio
async def test_actual_api_startup_rejects_invalid_jwt_before_database(
    monkeypatch, caplog, secret
):
    from datamodel_workflow import app as application

    if secret is None:
        monkeypatch.delenv("JWT_SECRET", raising=False)
    else:
        monkeypatch.setenv("JWT_SECRET", secret)
    indexes = AsyncMock(
        side_effect=AssertionError("Invalid JWT configuration reached database startup")
    )
    monkeypatch.setattr(auth, "ensure_auth_indexes", indexes)
    monkeypatch.setattr(application, "configure_sandbox", Mock())
    monkeypatch.setattr(application, "close_sandbox", Mock())

    with pytest.raises(
        SettingsError, match=r"JWT_SECRET.*at least 32 UTF-8 bytes"
    ) as failure:
        async with application.app.router.lifespan_context(application.app):
            pytest.fail("Invalid JWT configuration started the API")

    indexes.assert_not_awaited()
    application.configure_sandbox.assert_not_called()
    application.close_sandbox.assert_not_called()
    assert failure.value.__suppress_context__
    if secret:
        assert secret not in str(failure.value) + caplog.text


def test_explicit_jwt_environment_rejects_invalid_utf8_secret(caplog):
    # A lone high surrogate cannot be installed in a POSIX process environment.
    secret = "\ud800" * 32
    with pytest.raises(
        SettingsError, match=r"JWT_SECRET.*at least 32 UTF-8 bytes"
    ) as failure:
        load_jwt_settings(environ={"JWT_SECRET": secret})

    assert failure.value.__suppress_context__
    assert secret not in str(failure.value) + caplog.text


@pytest.mark.parametrize("secret", ["a" * 32, "ü" * 16])
@pytest.mark.asyncio
async def test_actual_api_startup_accepts_valid_utf8_secret(monkeypatch, secret):
    from datamodel_workflow import app as application

    monkeypatch.setenv("JWT_SECRET", secret)
    indexes = AsyncMock()
    service = SimpleNamespace(ensure_indexes=indexes)
    monkeypatch.setattr(auth, "ensure_auth_indexes", indexes)
    monkeypatch.setattr(application, "configure_sandbox", Mock())
    monkeypatch.setattr(application, "close_sandbox", Mock())
    monkeypatch.setattr(application.branch_storage, "ensure_main_branch", indexes)
    monkeypatch.setattr(application, "ImportService", Mock(return_value=service))
    monkeypatch.setattr(application, "ConnectionService", Mock(return_value=service))
    monkeypatch.setattr(
        application, "ConnectionUsageService", Mock(return_value=service)
    )
    database = MagicMock()
    database.command = AsyncMock(return_value={"setName": "rs0", "maxWireVersion": 13})
    monkeypatch.setattr(application, "get_db", AsyncMock(return_value=database))
    monkeypatch.setattr(
        application,
        "_corpus_service",
        AsyncMock(return_value=SimpleNamespace(repository=object())),
    )
    monkeypatch.setattr(application, "_runner_service", AsyncMock(return_value=service))
    monkeypatch.setattr(
        application,
        "_pipeline_runtime",
        AsyncMock(return_value=SimpleNamespace(store=service)),
    )
    monkeypatch.setattr(application, "ExportRepository", Mock(return_value=service))
    monkeypatch.setattr(application, "MongoProjectStore", Mock(return_value=service))
    monkeypatch.setattr(application, "close_snapshot_source", Mock())
    monkeypatch.setattr(application, "close_mongo_client", AsyncMock())

    async with application.app.router.lifespan_context(application.app):
        assert get_jwt_settings().secret.get_secret_value() == secret
        database.command.assert_awaited_once_with("hello")
        assert indexes.await_count == 9

    application.configure_sandbox.assert_called_once_with(
        application.application_settings.sandbox
    )
    application.close_sandbox.assert_called_once()
    application.close_snapshot_source.assert_called_once()
    application.close_mongo_client.assert_awaited_once()


def test_explicit_jwt_environment_is_independent_private_and_immutable(monkeypatch):
    secret = "explicit-fixture-signing-key-only-32"
    monkeypatch.setenv("JWT_SECRET", "unrelated-invalid-value")
    settings = load_jwt_settings(environ={"JWT_SECRET": secret})

    assert settings.secret.get_secret_value() == secret
    assert secret not in repr(settings)
    assert settings.model_dump() == {}
    assert settings.model_dump_json() == "{}"
    with pytest.raises(ValidationError, match="frozen"):
        settings.secret = settings.secret
    with pytest.raises(SettingsError, match="JWT_SECRET"):
        load_jwt_settings(environ={})


def test_configured_owner_is_shared_by_signing_and_verification(monkeypatch):
    secret = "configured-fixture-signing-key-32-bytes"
    monkeypatch.setenv("JWT_SECRET", secret)
    configured = get_jwt_settings()
    # The initialized runtime owner retains its key across ambient mutations.
    monkeypatch.setenv("JWT_SECRET", "different-fixture-signing-key-32-bytes")
    token = auth.make_access_token("fixture-user")
    external_claims = jwt.decode(
        token,
        secret,
        algorithms=[auth.JWT_ALG],
        issuer=auth.auth_policy_settings.jwt_issuer,
    )
    assert external_claims["sub"] == "fixture-user"
    assert get_jwt_settings() is configured
    assert auth.verify_access_token(token) == external_claims

    external_token = jwt.encode(external_claims, secret, algorithm=auth.JWT_ALG)
    assert auth.verify_access_token(external_token)["sub"] == "fixture-user"
    wrong_key_token = jwt.encode(
        external_claims, "wrong-fixture-signing-key-32-bytes", algorithm=auth.JWT_ALG
    )
    with pytest.raises(HTTPException) as rejected:
        auth_dependencies.verify_access_token(wrong_key_token)
    assert rejected.value.status_code == 401


def test_auth_and_schema_imports_do_not_resolve_jwt_or_start_application():
    code = """
import sys
from unittest.mock import patch
from datamodel_workflow.runtime.settings import deployment as application_settings

def forbidden_jwt():
    raise AssertionError('Route/schema import resolved JWT configuration')

def deny_effects(event, args):
    if event == 'socket.connect':
        raise AssertionError('Import attempted a live connection')
    if event == 'open' and str(args[0]).lower().endswith('.env'):
        raise AssertionError('Import attempted to read credentials')

sys.addaudithook(deny_effects)
with patch.object(application_settings, 'get_jwt_settings', forbidden_jwt):
    from datamodel_workflow.runtime import authentication as auth
    from datamodel_workflow.http_transport import auth_routes, auth_dependencies
    from scripts.generate_thread_api import application_schema
    assert auth_routes.router.routes
    assert application_schema()['paths']
    assert 'datamodel_workflow.app' not in sys.modules
    assert 'datamodel_workflow.runtime.settings.bootstrap' not in sys.modules
"""
    environment = {
        name: value
        for name, value in os.environ.items()
        if name.upper() != "JWT_SECRET"
    }
    result = subprocess.run(
        [sys.executable, "-c", code],
        env=environment,
        cwd=Path(__file__).resolve().parents[2],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
