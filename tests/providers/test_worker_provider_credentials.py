"""Worker dispatch uses the same installation connections as model discovery."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from gta.completion import Credentials

from src.datamodel_workflow.connections.models import ConnectionUnavailable
from src.datamodel_workflow.runtime import generation as generation_runtime

from src.datamodel_workflow.generation.credentials import installation_credentials


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("provider", "environment", "expected_key", "expected_url"),
    [
        ("google", {"GEMINI_API_KEY": "google-alias"}, "google-alias", None),
        ("kisski", {
            "OPENAI_API_KEY_KISSKI": "kisski-alias",
            "OPENAI_BASE_URL_KISSKI": "https://example.invalid/v1",
        }, "kisski-alias", "https://example.invalid/v1"),
    ],
)
async def test_worker_uses_catalogue_connection_alias_and_endpoint(
    monkeypatch: pytest.MonkeyPatch,
    provider: str,
    environment: dict[str, str],
    expected_key: str,
    expected_url: str | None,
) -> None:
    selected = SimpleNamespace(selection=SimpleNamespace(provider=provider, connection_id="installation"))
    monkeypatch.setattr(generation_runtime, "prepared_run", lambda _payload: selected)
    monkeypatch.setattr(generation_runtime, "GeminiAdapter", lambda: object())
    monkeypatch.setattr(generation_runtime, "KISSKIAdapter", lambda: object())
    captured = []

    class Service:
        def __init__(self, _adapter, *, limiter, policy):
            del limiter, policy

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

    async def run_annotation(_prepared, *, service, credentials):
        assert isinstance(service, Service)
        captured.append(credentials)
        return SimpleNamespace(
            model_dump=lambda **_kwargs: {"kind": "annotation"},
            report=SimpleNamespace(valid=True),
        )

    monkeypatch.setattr(generation_runtime, "CompletionService", Service)
    monkeypatch.setattr(generation_runtime, "run_annotation", run_annotation)
    worker = generation_runtime.WorkflowExecutor(
        1,
        credentials_provider=lambda: installation_credentials(environment),
    )
    assert await worker({}, "owner") == ({"kind": "annotation"}, True)
    assert captured[0].api_key == expected_key
    assert captured[0].base_url == expected_url


@pytest.mark.asyncio
async def test_worker_rejects_unconfigured_selected_connection(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    selected = SimpleNamespace(selection=SimpleNamespace(provider="openai", connection_id="installation"))
    monkeypatch.setattr(generation_runtime, "prepared_run", lambda _payload: selected)
    worker = generation_runtime.WorkflowExecutor(1, credentials_provider=dict)
    with pytest.raises(ValueError, match="connection_unavailable"):
        await worker({}, "owner")


@pytest.mark.asyncio
async def test_personal_selection_uses_exact_owner_connection_without_installation_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    selected = SimpleNamespace(selection=SimpleNamespace(
        provider="openai", connection_id="personal-1",
    ))
    monkeypatch.setattr(generation_runtime, "prepared_run", lambda _payload: selected)
    monkeypatch.setattr(generation_runtime, "OpenAIAdapter", lambda: object())
    captured: list[str] = []

    class Service:
        def __init__(self, _adapter, *, limiter, policy):
            del limiter, policy

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

    async def run_annotation(_prepared, *, service, credentials):
        assert isinstance(service, Service)
        captured.append(credentials.api_key)
        return SimpleNamespace(
            model_dump=lambda **_kwargs: {"kind": "annotation"},
            report=SimpleNamespace(valid=True),
        )

    class Connections:
        async def credentials(self, owner_id, connection_id, provider):
            assert (connection_id, provider) == ("personal-1", "openai")
            if owner_id != "alice":
                raise ConnectionUnavailable("connection_unavailable")
            return Credentials(api_key="alice-key")

    monkeypatch.setattr(generation_runtime, "CompletionService", Service)
    monkeypatch.setattr(generation_runtime, "run_annotation", run_annotation)
    executor = generation_runtime.WorkflowExecutor(
        1, credentials_provider=lambda: {"openai": Credentials(api_key="instance-key")},
        connections=Connections(),
    )
    assert await executor({}, "alice") == ({"kind": "annotation"}, True)
    assert captured == ["alice-key"]
    with pytest.raises(ConnectionUnavailable):
        await executor({}, "bob")
    assert captured == ["alice-key"]
