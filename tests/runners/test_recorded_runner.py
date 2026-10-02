"""Connect identity survives the actual GTA/application provider boundary."""

import pytest
from gta.completion import CompletionService, Message

from datamodel_workflow.core.completion import (
    CallRecord,
    CompletionRequest,
    Message as RecordedMessage,
    RunnerFacts,
    ToolDefinition,
)
from datamodel_workflow.runtime.provider import GTAProvider
from datamodel_workflow.runtime.runner_dispatch import LocalCompletionResponse


@pytest.mark.asyncio
@pytest.mark.parametrize("emulated", [False, True])
@pytest.mark.parametrize("connect_version", [None, "0.9.3"])
async def test_runner_facts_survive_service_and_application_conversion(
    emulated: bool,
    connect_version: str | None,
) -> None:
    runner = RunnerFacts(
        device_id="authenticated-device", connect_version=connect_version
    )

    class Adapter:
        async def complete(self, request, credentials):
            return LocalCompletionResponse(
                message=Message(role="assistant", content="recorded answer"),
                runner=runner,
            )

        async def close(self):
            pass

    request = CompletionRequest(
        provider="openai",
        model="test-model",
        connection_mode="local",
        messages=(RecordedMessage(role="user", content="hello"),),
        tool_mode="emulated" if emulated else "native",
        tools=(ToolDefinition(name="lookup", description="Lookup", parameters={}),)
        if emulated
        else (),
    )
    provider = GTAProvider(CompletionService(Adapter()))
    response = await provider.complete(request)
    assert response.runner == runner
    assert CallRecord.observed(request, response).runner == runner
    if connect_version is None:
        assert "connect_version" not in runner.model_dump(exclude_none=True)
