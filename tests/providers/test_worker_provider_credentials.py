"""Worker dispatch requires the selected owner's API connection or local device."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from gta.completion import Credentials

from datamodel_workflow.generation.context import CompletionSelection
from datamodel_workflow.connections.models import ConnectionUnavailable
from datamodel_workflow.core.errors import IntegrityViolation
from datamodel_workflow.projects.config import ProjectConfig
from datamodel_workflow.connections.usage import MeteredAdapter
from datamodel_workflow.runtime import generation as generation_runtime
from datamodel_workflow.threads.worker import ExecutionContext
from tests.support.annotation import prepared_annotation


def _prepared(selection: CompletionSelection):
    return prepared_annotation().model_copy(update={"selection": selection})


def _context(owner_id: str) -> ExecutionContext:
    return ExecutionContext(owner_id, "thread", "attempt", "claim", project_id="rg")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("provider", "environment"),
    [
        ("google", {"GEMINI_API_KEY": "google-alias"}),
        (
            "kisski",
            {
                "OPENAI_API_KEY_KISSKI": "kisski-alias",
                "OPENAI_BASE_URL_KISSKI": "https://example.invalid/v1",
            },
        ),
    ],
)
async def test_worker_rejects_installation_api_credentials_even_when_configured(
    monkeypatch: pytest.MonkeyPatch,
    provider: str,
    environment: dict[str, str],
) -> None:
    selected = _prepared(
        CompletionSelection(
            provider=provider,
            model="fixture-model",
            connection_id="installation",
            connection_mode="api",
        )
    )
    monkeypatch.setattr(generation_runtime, "GeminiAdapter", lambda: object())
    monkeypatch.setattr(generation_runtime, "KISSKIAdapter", lambda: object())
    for name, value in environment.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(
        generation_runtime,
        "CompletionService",
        lambda *_args, **_kwargs: pytest.fail("provider service launched"),
    )
    worker = generation_runtime.WorkflowExecutor(1)
    assert selected.selection.connection_id == "installation"
    with pytest.raises(ConnectionUnavailable) as failure:
        await worker(selected, _context("owner"))
    assert failure.value.code == "connection.route.not_permitted"


@pytest.mark.asyncio
async def test_worker_rejects_unconfigured_selected_connection(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    selected = _prepared(
        CompletionSelection(
            provider="openai",
            model="fixture-model",
            connection_id="installation",
            connection_mode="api",
        )
    )
    worker = generation_runtime.WorkflowExecutor(
        1,
        project=ProjectConfig(connection_policy={"allowed_routes": ["installation"]}),
        connection_usage=object(),
    )
    monkeypatch.setattr(
        generation_runtime,
        "CompletionService",
        lambda *_args, **_kwargs: pytest.fail("provider service launched"),
    )
    assert selected.selection.connection_id == "installation"
    with pytest.raises(ConnectionUnavailable) as failure:
        await worker(selected, _context("owner"))
    assert failure.value.code == "connection.installation.unavailable"


@pytest.mark.asyncio
async def test_personal_selection_uses_exact_owner_connection_without_installation_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    selected = _prepared(
        CompletionSelection(
            provider="openai",
            model="fixture-model",
            connection_id="personal-1",
            connection_mode="api",
        )
    )
    monkeypatch.setattr(generation_runtime, "OpenAIAdapter", lambda: object())
    captured: list[str] = []

    class Service:
        def __init__(self, _adapter, *, limiter, policy):
            del limiter, policy
            assert isinstance(_adapter, MeteredAdapter)
            assert _adapter.usage is meter
            assert (_adapter.owner_id, _adapter.connection_id) == (
                "alice",
                "personal-1",
            )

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
                raise ConnectionUnavailable(
                    "connection_unavailable", code="connection.unavailable"
                )
            return Credentials(api_key="alice-key")

    monkeypatch.setattr(generation_runtime, "CompletionService", Service)
    monkeypatch.setattr(generation_runtime, "run_annotation", run_annotation)
    monkeypatch.setenv("OPENAI_API_KEY", "instance-key")
    meter = object()
    executor = generation_runtime.WorkflowExecutor(
        1,
        connections=Connections(),
        connection_usage=meter,
    )
    assert await executor(selected, _context("alice")) == ({"kind": "annotation"}, True)
    assert captured == ["alice-key"]
    with pytest.raises(ConnectionUnavailable) as failure:
        await executor(selected, _context("bob"))
    assert failure.value.code == "connection.unavailable"
    assert captured == ["alice-key"]


@pytest.mark.asyncio
async def test_personal_connection_requires_durable_meter_before_service(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    selected = _prepared(
        CompletionSelection(
            provider="openai",
            model="fixture-model",
            connection_id="personal-1",
            connection_mode="api",
        )
    )
    monkeypatch.setattr(generation_runtime, "OpenAIAdapter", lambda: object())

    class Connections:
        async def credentials(self, owner_id, connection_id, provider):
            return Credentials(api_key="dummy")

    monkeypatch.setattr(
        generation_runtime,
        "CompletionService",
        lambda *_args, **_kwargs: pytest.fail(
            "provider service launched without a durable meter"
        ),
    )
    executor = generation_runtime.WorkflowExecutor(1, connections=Connections())
    assert executor.connection_usage is None
    with pytest.raises(IntegrityViolation) as failure:
        await executor(selected, _context("alice"))
    assert failure.value.code == "integrity_violation"


@pytest.mark.asyncio
async def test_local_selection_uses_exact_device_and_claim_without_api_credentials(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    selected = _prepared(
        CompletionSelection(
            provider="anthropic",
            model="claude",
            connection_id="device-1",
            connection_mode="local",
        )
    )
    context = _context("alice")
    observed = []

    class Dispatch:
        policy = SimpleNamespace(completion_deadline_seconds=120)

    dispatch = Dispatch()

    class RemoteAdapter:
        def __init__(self, store, *, context, device_id):
            observed.append((store, context, device_id))

    class Service:
        def __init__(self, adapter, *, limiter, policy):
            assert isinstance(adapter, MeteredAdapter)
            assert isinstance(adapter.adapter, RemoteAdapter)
            assert policy.max_attempts == 1 and policy.timeout_seconds == 120

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

    async def run_annotation(_prepared, *, service, credentials):
        assert credentials is None
        return SimpleNamespace(
            model_dump=lambda **_kwargs: {"kind": "annotation"},
            report=SimpleNamespace(valid=True),
        )

    monkeypatch.setattr(generation_runtime, "RemoteCompletionAdapter", RemoteAdapter)
    monkeypatch.setattr(generation_runtime, "CompletionService", Service)
    monkeypatch.setattr(generation_runtime, "run_annotation", run_annotation)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "instance-key")
    executor = generation_runtime.WorkflowExecutor(
        1,
        runner_dispatch=dispatch,
        connection_usage=object(),
    )
    assert await executor(selected, context) == ({"kind": "annotation"}, True)
    assert observed == [(dispatch, context, "device-1")]


@pytest.mark.asyncio
async def test_explicit_installation_policy_uses_injected_key_and_shared_meter(
    monkeypatch,
):
    selected = _prepared(
        CompletionSelection(
            provider="openai",
            model="fixture",
            connection_id="installation",
            connection_mode="api",
        )
    )
    transport = object()
    monkeypatch.setattr(generation_runtime, "OpenAIAdapter", lambda: transport)
    meter = object()
    key = Credentials(api_key="explicit-fixture")
    executor = generation_runtime.WorkflowExecutor(
        1,
        project=ProjectConfig(connection_policy={"allowed_routes": ["installation"]}),
        installation_credentials={"openai": key},
        connection_usage=meter,
    )
    adapter, credentials, _ = await executor._completion_adapter(
        selected, _context("alice")
    )
    assert isinstance(adapter, MeteredAdapter) and adapter.adapter is transport
    assert adapter.context.project_id == "rg" and adapter.context.thread_id == "thread"
    assert credentials is key
    selected = selected.model_copy(
        update={
            "selection": CompletionSelection(
                provider="openai",
                model="fixture",
                connection_id="unavailable-personal",
                connection_mode="api",
            )
        }
    )
    with pytest.raises(ConnectionUnavailable) as failure:
        await executor._completion_adapter(selected, _context("alice"))
    assert failure.value.code == "connection.route.not_permitted"


@pytest.mark.asyncio
async def test_selected_personal_unavailability_cannot_fall_through_allowed_instance(
    monkeypatch,
):
    selected = _prepared(
        CompletionSelection(
            provider="openai",
            model="fixture",
            connection_id="unavailable-personal",
            connection_mode="api",
        )
    )

    class Connections:
        async def credentials(self, *args):
            raise ConnectionUnavailable(
                "connection_unavailable", code="connection.unavailable"
            )

    monkeypatch.setattr(
        generation_runtime, "OpenAIAdapter", lambda: pytest.fail("transport created")
    )
    executor = generation_runtime.WorkflowExecutor(
        1,
        project=ProjectConfig(
            connection_policy={"allowed_routes": ["installation", "personal"]}
        ),
        installation_credentials={"openai": Credentials(api_key="instance-fixture")},
        connection_usage=object(),
        connections=Connections(),
    )
    with pytest.raises(ConnectionUnavailable) as failure:
        await executor._completion_adapter(selected, _context("alice"))
    assert failure.value.code == "connection.unavailable"
