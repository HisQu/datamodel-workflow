"""Connection contracts: a run names its connection, never a key, and is metered."""

from types import SimpleNamespace

import pytest
from gta.completion import (
    Credentials,
    CompletionRequest,
    CompletionResponse,
    CompletionService,
    Message,
)
from gta.completion.errors import InvalidRequestError as GTAInvalidRequestError
from datamodel_workflow.runtime import pipeline
from tests.support import live_kisski

from datamodel_workflow.runtime.connection_usage import MeteredAdapter
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.generation.context import CompletionSelection
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.projects.config import ProjectConfig
from datamodel_workflow.runtime.runner_dispatch import RemoteCompletionAdapter
from datamodel_workflow.runtime.pipeline import AccessCheckedAdapter, PipelineExecutor
from datamodel_workflow.threads.pipeline import RecipeThread, RunNeedsInput
from tests.pipeline.fixtures import SCOPE, Database, prepared

METER = object()


class Connections:
    def __init__(self):
        self.calls = []

    async def credentials(self, owner_id, connection_id, provider):
        self.calls.append((owner_id, connection_id, provider))
        if owner_id != "owner":
            from datamodel_workflow.connections.models import ConnectionUnavailable

            raise ConnectionUnavailable(
                "connection_unavailable", code="connection.unavailable"
            )
        return Credentials(api_key="owner-key")


class Access:
    def __init__(self, database):
        self.database, self.settings = database, None
        self.checked = []

    async def require_frozen_sources(self, owner_id, references):
        self.checked.append(owner_id)


async def executor_ports(
    selection,
    *,
    routes=("personal", "local"),
    installation=None,
    dispatch=None,
    owner_id="owner",
    claim_token="claim",
    access_type=None,
    usage=METER,
):
    database = Database()
    thread = RecipeThread(
        project_id=SCOPE.project_id,
        owner_id=owner_id,
        thread_id="thread",
        branch="main",
        recipe_id="ner_opa",
        revision=2,
        status="running",
        items=(),
        claim_token="claim",
    )
    await database["threads"].insert_one(
        {**thread.model_dump(mode="json"), "_id": "thread", "claim_token": claim_token}
    )
    run = (await prepared(REGISTRY)).model_copy(update={"selection": selection})
    connections = Connections()
    executor = PipelineExecutor(
        REGISTRY,
        project=ProjectConfig(connection_policy={"allowed_routes": list(routes)}),
        connections=connections,
        usage=usage,
        access=(access_type or Access)(database),
        dispatch=dispatch,
        installation=installation,
    )

    async def save(checkpoint):
        return None

    return await executor(run, thread, save), connections


def chain(ports):
    checked = ports.execution.service.service.adapter
    assert isinstance(checked, AccessCheckedAdapter)
    assert isinstance(checked.adapter, MeteredAdapter)
    return checked.adapter


@pytest.mark.asyncio
async def test_installation_route_is_rejected_unless_policy_allows_it():
    selection = CompletionSelection(provider="openai", model="gpt-x")
    with pytest.raises(RunNeedsInput) as failure:
        await executor_ports(selection)
    assert failure.value.reason == "connection_unavailable"
    assert failure.value.__cause__.code == "connection.route.not_permitted"
    with pytest.raises(RunNeedsInput) as failure:
        await executor_ports(selection, routes=("installation",))
    assert failure.value.__cause__.code == "connection.installation.unavailable"
    ports, connections = await executor_ports(
        selection,
        routes=("installation",),
        installation={"openai": Credentials(api_key="shared-key")},
    )
    assert ports.execution.service.credentials.api_key == "shared-key"
    assert chain(ports).connection_id == "installation"
    assert connections.calls == []


@pytest.mark.asyncio
async def test_personal_route_uses_the_owners_exact_connection_and_meter():
    selection = CompletionSelection(
        provider="openai", model="gpt-x", connection_id="personal-1"
    )
    ports, connections = await executor_ports(selection)
    assert ports.execution.service.credentials.api_key == "owner-key"
    assert connections.calls == [("owner", "personal-1", "openai")]
    metered = chain(ports)
    assert metered.usage is METER
    assert (metered.owner_id, metered.connection_id) == ("owner", "personal-1")
    assert metered.context.thread_id == "thread"
    with pytest.raises(RunNeedsInput) as failure:
        await executor_ports(selection, owner_id="intruder")
    assert failure.value.__cause__.code == "connection.unavailable"


@pytest.mark.asyncio
async def test_local_route_dispatches_to_the_selected_device_without_keys():
    selection = CompletionSelection(
        provider="anthropic",
        model="claude-x",
        connection_id="device-1",
        connection_mode="local",
    )
    with pytest.raises(RunNeedsInput) as failure:
        await executor_ports(selection)
    assert failure.value.reason == "runner_unavailable"
    dispatch = SimpleNamespace(policy=SimpleNamespace(completion_deadline_seconds=30))
    ports, connections = await executor_ports(selection, dispatch=dispatch)
    remote = chain(ports).adapter
    assert isinstance(remote, RemoteCompletionAdapter)
    assert remote.device_id == "device-1"
    assert (remote.context.owner_id, remote.context.claim_token) == ("owner", "claim")
    assert ports.execution.service.credentials is None
    assert connections.calls == []


@pytest.mark.asyncio
async def test_stale_claim_stops_before_any_provider_is_built():
    selection = CompletionSelection(
        provider="openai", model="gpt-x", connection_id="personal-1"
    )
    with pytest.raises(InvalidRequest) as failure:
        await executor_ports(selection, claim_token="replaced")
    assert failure.value.code == "pipeline.claim_changed"


class RevocableAccess(Access):
    """The owner's read grant can be withdrawn while a step is running."""

    revoked = False

    async def require_frozen_sources(self, owner_id, references):
        await super().require_frozen_sources(owner_id, references)
        if RevocableAccess.revoked:
            from datamodel_workflow.corpus.models import CorpusReadAccessDenied

            raise CorpusReadAccessDenied("frozen source is no longer visible")


@pytest.mark.asyncio
async def test_revoked_source_access_stops_the_next_provider_call():
    from gta.completion import CompletionRequest, Message

    from datamodel_workflow.corpus.models import CorpusReadAccessDenied

    selection = CompletionSelection(
        provider="openai", model="gpt-x", connection_id="personal-1"
    )
    ports, _ = await executor_ports(selection, access_type=RevocableAccess)
    checked = ports.execution.service.service.adapter
    request = CompletionRequest(
        provider="openai",
        model="gpt-x",
        messages=(Message(role="user", content="x"),),
    )
    RevocableAccess.revoked = True
    try:
        # The check runs before the metered adapter, so nothing is reserved or sent.
        with pytest.raises(CorpusReadAccessDenied):
            await checked.complete(request)
    finally:
        RevocableAccess.revoked = False


class FakeTransport:
    def __init__(self, events):
        self.events, self.closed, self.calls = events, 0, 0

    async def complete(self, request, credentials):
        self.calls += 1
        self.events.append("transport")
        return CompletionResponse(message=Message(role="assistant", content="ok"))

    async def close(self):
        self.closed += 1


@pytest.mark.asyncio
@pytest.mark.parametrize("provider", ["openai", "google", "kisski", "anthropic"])
async def test_api_factory_retains_service_policy_limiter_and_wrapped_attempts(
    monkeypatch, provider
):
    events = []
    transport = FakeTransport(events)
    supplied = CompletionService(transport)
    limiter = supplied.limiter
    calls = []

    def factory(selected_provider, *, wrap):
        nonlocal supplied
        calls.append(selected_provider)
        supplied = CompletionService(wrap(transport), limiter=limiter)
        return supplied

    class Usage:
        async def reserve(self, *args, **kwargs):
            events.append("reserve")

        async def finalize(self, *args, **kwargs):
            events.append("finalize")

    class CheckedAccess(Access):
        async def require_frozen_sources(self, *args):
            events.append("access")
            await super().require_frozen_sources(*args)

    monkeypatch.setattr(pipeline, "create_api_completion_service", factory)
    ports, _ = await executor_ports(
        CompletionSelection(
            provider=provider, model="offline", connection_id="personal-1"
        ),
        access_type=CheckedAccess,
        usage=Usage(),
    )
    service = ports.execution.service.service
    assert service is supplied
    assert service.policy is None
    assert service.limiter is limiter
    assert chain(ports).adapter is transport
    assert calls == [provider]
    events.clear()
    response = await service.complete(
        CompletionRequest(
            provider=provider,
            model="offline",
            messages=(Message(role="user", content="fixture"),),
        )
    )
    assert response.message.content == "ok"
    assert events == ["access", "reserve", "transport", "finalize"]
    await service.close()
    await service.close()
    assert transport.closed == 1


@pytest.mark.asyncio
async def test_factory_unavailable_provider_preserves_connection_failure(monkeypatch):
    def factory(provider, *, wrap):
        raise GTAInvalidRequestError("unavailable")

    monkeypatch.setattr(pipeline, "create_api_completion_service", factory)
    with pytest.raises(RunNeedsInput) as failure:
        await executor_ports(
            CompletionSelection(
                provider="openai", model="offline", connection_id="personal-1"
            )
        )
    assert failure.value.reason == "connection_unavailable"
    assert failure.value.__cause__.code == "connection.provider.unavailable"


@pytest.mark.asyncio
async def test_live_factory_keeps_gta_service_and_enforces_only_call_budget(
    monkeypatch, tmp_path
):
    transport = FakeTransport([])
    supplied = CompletionService(transport)
    limiter = supplied.limiter
    calls = []

    def factory(provider):
        calls.append(provider)
        return supplied

    monkeypatch.setattr(live_kisski, "create_api_completion_service", factory)
    live = live_kisski.LiveKisski(
        key="",
        model="offline",
        guard=live_kisski.CallGuard(max_calls=1),
        record_dir=tmp_path,
    )
    service = live.service()
    assert service is supplied and service.policy is None and service.limiter is limiter
    request = CompletionRequest(
        provider="kisski",
        model="offline",
        messages=(Message(role="user", content="fixture"),),
    )
    await service.complete(request)
    with pytest.raises(pytest.fail.Exception, match="live call cap"):
        await service.complete(request)
    assert calls == ["kisski"]
    assert live.guard.calls == transport.calls == 1
    await service.close()
    assert transport.closed == 1


@pytest.mark.asyncio
async def test_api_runs_share_gta_limiter_without_overriding_local_dispatch():
    selection = CompletionSelection(
        provider="openai", model="offline", connection_id="personal-1"
    )
    first, _ = await executor_ports(selection)
    second, _ = await executor_ports(selection)
    first_service = first.execution.service.service
    second_service = second.execution.service.service
    try:
        assert first_service is not second_service
        assert first_service.limiter is second_service.limiter
    finally:
        await first_service.close()
        await second_service.close()
