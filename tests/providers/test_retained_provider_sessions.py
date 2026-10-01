"""The executor and shared stage loop reuse only an explicitly retained prefix."""

import json
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock

import pytest
from gta.completion import Credentials, Message
from gta.completion.providers import OpenAIAdapter
from openai.types.responses import ResponseOutputMessage, ResponseOutputText
from pydantic import ValidationError

from datamodel_workflow.generation.context import (
    AnnotationIssue,
    CompletionSelection,
    ValidationReport,
)
from datamodel_workflow.generation.execution import ProviderExecution, run_stage
from datamodel_workflow.runtime import generation as runtime
from datamodel_workflow.threads.worker import ExecutionContext
from tests.support.annotation import prepared_annotation


def selection(retain=True):
    return CompletionSelection(
        provider="openai",
        model="exact-model",
        connection_id="personal-1",
        provider_session_retention="provider" if retain else None,
    )


def test_absent_policy_preserves_historical_selection_and_unsupported_route_rejects():
    expected = {
        "provider": "openai",
        "model": "exact-model",
        "connection_id": "personal-1",
        "connection_mode": "api",
    }
    assert selection(False).model_dump(mode="json") == expected
    assert (
        CompletionSelection.model_validate(expected).model_dump(mode="json") == expected
    )
    with pytest.raises(ValidationError):
        CompletionSelection(
            provider="google",
            model="exact-model",
            provider_session_retention="provider",
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("retain", [True, False])
async def test_executor_metered_credentials_lifetime_reuses_within_stage_and_resets_next_stage(
    monkeypatch, retain
):
    prepared = prepared_annotation().model_copy(
        update={
            "selection": selection(retain),
            "messages": (
                Message(role="system", content="Authored guidance"),
                Message(role="user", content="Question"),
            ),
            "max_output_tokens": 32,
            "request_token_budget": None,
            "estimated_output_tokens": None,
            "temperature": None,
        }
    )
    sdk_calls, stored, reservations, settlements, requests, source_checks = (
        [],
        {},
        [],
        [],
        [],
        [],
    )

    async def create(**params):
        sdk_calls.append(params)
        identity = f"response-{len(sdk_calls)}"
        text = "invalid" if len(sdk_calls) % 2 else "final"
        value = NS(
            id=identity,
            store=params["store"],
            status="completed",
            model="actual-model",
            output=[
                ResponseOutputMessage(
                    id=f"message-{identity}",
                    type="message",
                    role="assistant",
                    status="completed",
                    content=[
                        ResponseOutputText(
                            type="output_text", text=text, annotations=[]
                        )
                    ],
                )
            ],
            usage=NS(
                input_tokens=70,
                output_tokens=4,
                input_tokens_details=NS(cached_tokens=12),
            ),
        )
        stored[identity] = value
        return value

    retrieval = AsyncMock(side_effect=lambda identity: stored[identity])
    client = NS(
        responses=NS(create=AsyncMock(side_effect=create), retrieve=retrieval),
        close=AsyncMock(),
    )
    # Use a synchronous factory, as the real WorkflowExecutor does.
    adapters = []

    def adapter_factory():
        value = OpenAIAdapter(client_factory=lambda **_kwargs: client)
        adapters.append(value)
        return value

    credentials_calls = []

    class Connections:
        async def credentials(self, owner_id, connection_id, provider):
            credentials_calls.append((owner_id, connection_id, provider))
            return Credentials(api_key="synthetic-worker-key")

    class Meter:
        async def reserve(self, *_args, **kwargs):
            reservations.append(kwargs)

        async def finalize(self, *_args, **kwargs):
            settlements.append((_args, kwargs))

    async def evaluate(raw):
        return raw, ValidationReport(
            valid=raw == "final",
            issues=()
            if raw == "final"
            else (AnnotationIssue(code="invalid", location="draft", message="Revise"),),
        )

    async def authorize():
        source_checks.append(True)

    async def run_annotation(value, *, service, credentials):
        # Record the actual complete requests before AccessChecked/Metered forward them.
        original = service.complete

        async def record(request, credentials=None):
            requests.append(request)
            return await original(request, credentials)

        service.complete = record
        for _stage in range(2):
            result = await run_stage(
                value,
                evaluate=evaluate,
                feedback=lambda _issues: "Correction",
                execution=ProviderExecution(
                    service=service,
                    credentials=credentials,
                    before_sensitive_use=authorize,
                ),
            )
            assert result.report.valid and len(result.turns) == 2
            assert result.usage_by_call[1].input_tokens == 70
        return NS(
            model_dump=lambda **_kwargs: {"kind": "annotation"}, report=NS(valid=True)
        )

    monkeypatch.setattr(runtime, "OpenAIAdapter", adapter_factory)
    monkeypatch.setattr(runtime, "run_annotation", run_annotation)
    executor = runtime.WorkflowExecutor(
        1, connections=Connections(), connection_usage=Meter()
    )
    output, valid = await executor(
        prepared,
        ExecutionContext("owner", "thread", "attempt", "claim", project_id="rg"),
    )
    assert valid and output == {"kind": "annotation"}
    assert (
        credentials_calls == [("owner", "personal-1", "openai")] and len(adapters) == 1
    )
    assert len(reservations) == len(settlements) == len(source_checks) == 4
    assert all(
        request.messages[0].content == "Authored guidance" for request in requests
    )
    assert (
        len(requests[1].messages) == 4
        and requests[1].messages[2].provider_state is not None
    )
    assert all(
        entry[1]["response_facts"].provider_model == "actual-model"
        for entry in settlements
    )
    if retain:
        assert retrieval.await_count == 2
        assert (
            sdk_calls[1]["input"]
            == sdk_calls[3]["input"]
            == [{"role": "user", "content": "Correction"}]
        )
        assert (
            "previous_response_id" not in sdk_calls[0]
            and "previous_response_id" not in sdk_calls[2]
        )
        assert requests[0].session_context.scope != requests[2].session_context.scope
        assert requests[0].session is requests[2].session is None
    else:
        assert retrieval.await_count == 0 and all(
            "previous_response_id" not in call for call in sdk_calls
        )
        assert all(request.session_context is None for request in requests)
    assert all(
        "synthetic-worker-key" not in json.dumps(request.to_dict())
        for request in requests
    )
