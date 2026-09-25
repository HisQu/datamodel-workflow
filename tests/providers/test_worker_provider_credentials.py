"""Worker dispatch uses the same installation connections as model discovery."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from src.datamodel_workflow.runtime import generation as generation_runtime

from src.datamodel_workflow import model_catalog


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
    selected = SimpleNamespace(selection=SimpleNamespace(provider=provider))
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
        credentials_provider=lambda: model_catalog.installation_credentials(environment),
    )
    assert await worker({}) == ({"kind": "annotation"}, True)
    assert captured[0].api_key == expected_key
    assert captured[0].base_url == expected_url


@pytest.mark.asyncio
async def test_worker_rejects_unconfigured_selected_connection(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    selected = SimpleNamespace(selection=SimpleNamespace(provider="openai"))
    monkeypatch.setattr(generation_runtime, "prepared_run", lambda _payload: selected)
    worker = generation_runtime.WorkflowExecutor(1, credentials_provider=dict)
    with pytest.raises(ValueError, match="provider_credentials_missing"):
        await worker({})
