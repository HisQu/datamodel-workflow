"""Bounded GTA tool exchanges preserve native transcript and annotation behavior."""

from __future__ import annotations

from datamodel_workflow.runtime.provider import (
    build_provider_execution,
    validate_selection,
)

import json
import asyncio
from dataclasses import dataclass, field

from datamodel_workflow.runtime.provider import estimated_request_tokens
import pytest
from pydantic import ValidationError
from gta.completion import (
    Message as GTAMessage,
    CompletionResponse,
    CompletionService,
    Credentials,
    MockAdapter,
    Usage,
    estimate_tokens,
)
from gta.completion.errors import RateLimitedError

from datamodel_workflow.core.completion import Message, ToolCall, SessionState
from datamodel_workflow.core.reports import Issue, StageReport
from datamodel_workflow.generation.context import CompletionSelection
from datamodel_workflow.core.limits import RunLimits
from datamodel_workflow.generation.execution import (
    RunBudget,
    StageInterrupted,
    ToolRuntime,
    run_stage,
)
from datamodel_workflow.generation.request_tools import (
    ToolContextError,
    tool_definitions,
)
from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from tests.support.prompts import FINISH_MESSAGES
from tests.support.knowledge import EX, request_tool_context


@dataclass(frozen=True)
class Prepared:
    selection: CompletionSelection = field(
        default_factory=lambda: CompletionSelection(provider="test", model="test"),
    )
    messages: tuple[Message, ...] = (
        Message(role="user", content="Explain the petition"),
    )
    feedback_limit: int = 1
    max_provider_calls_per_stage: int = 12
    max_output_tokens: int | None = None
    estimated_output_tokens: int = 1
    request_token_budget: int | None = None
    temperature: float | None = None

    @property
    def run_limits(self) -> RunLimits:
        return RunLimits(
            feedback_limit=self.feedback_limit,
            max_provider_calls_per_stage=self.max_provider_calls_per_stage,
            max_output_tokens=self.max_output_tokens,
            estimated_output_tokens=self.estimated_output_tokens,
            request_token_budget=self.request_token_budget,
        )


async def evaluate(raw: str) -> tuple[str, StageReport]:
    return raw, StageReport(
        valid=raw == "final",
        issues=()
        if raw == "final"
        else (
            Issue(
                code="invalid",
                location="draft",
                message="revise draft",
            ),
        ),
    )


def feedback(_issues: tuple[Issue, ...]) -> str:
    return "Revise the draft"


def test_provider_execution_diagnostics_do_not_expose_transport_credentials() -> None:
    execution = build_provider_execution(
        CompletionService(MockAdapter([])),
        Credentials(api_key="private-test-credential", base_url="https://private.test"),
    )
    assert "private-test-credential" not in repr(execution)
    assert "https://private.test" not in repr(execution)


@pytest.mark.asyncio
async def test_missing_finish_is_rejected_before_provider_use() -> None:
    adapter = MockAdapter([response("final")])
    with pytest.raises(InvalidRequest) as failure:
        await run_stage(
            Prepared(),
            evaluate=evaluate,
            feedback=feedback,
            execution=build_provider_execution(CompletionService(adapter)),
            tools=ToolRuntime(request_tool_context()),
        )
    assert failure.value.code == ("recipe.finish_messages_required")
    assert not adapter.requests


def response(
    text: str | None = None,
    *,
    calls: tuple[ToolCall, ...] = (),
    state: SessionState | None = None,
) -> CompletionResponse:
    return CompletionResponse(
        message=GTAMessage.model_validate_json(
            Message(
                role="assistant", content=text, tool_calls=calls, provider_state=state
            ).model_dump_json()
        ),
        usage=Usage(input_tokens=4, output_tokens=3),
    )


def test_local_selection_requires_device_and_supported_provider() -> None:
    selected = CompletionSelection(
        provider="anthropic",
        model="claude",
        connection_mode="local",
        connection_id="opaque-device-ref",
    )
    assert selected.connection_id == "opaque-device-ref"
    for provider, connection in (
        ("anthropic", "installation"),
        ("test", "device"),
        ("kisski", "device"),
    ):
        with pytest.raises(InvalidRequest):
            validate_selection(
                CompletionSelection(
                    provider=provider,
                    model="test" if provider == "test" else "model",
                    connection_mode="local",
                    connection_id=connection,
                )
            )


@pytest.mark.asyncio
async def test_local_request_uses_single_completion_contract_and_rejects_unsupported_temperature() -> (
    None
):
    class Service:
        def __init__(self):
            self.requests = []

        async def complete(self, request, credentials=None):
            self.requests.append((request, credentials))
            return response("final")

    service = Service()
    selected = CompletionSelection(
        provider="anthropic",
        model="claude",
        connection_mode="local",
        connection_id="device",
    )
    result = await run_stage(
        Prepared(selection=selected, max_output_tokens=32),
        evaluate=evaluate,
        feedback=feedback,
        finish=FINISH_MESSAGES,
        execution=build_provider_execution(service),
    )
    assert result.report.valid
    request, credentials = service.requests[0]
    assert request.connection_mode == "local" and request.max_output_tokens == 32
    assert request.temperature is None and credentials is None
    with pytest.raises(InvalidRequest) as failure:
        await run_stage(
            Prepared(selection=selected, temperature=0.2),
            evaluate=evaluate,
            feedback=feedback,
            finish=FINISH_MESSAGES,
            execution=build_provider_execution(service),
        )
    assert failure.value.code == ("generation.temperature_unsupported")
    assert len(service.requests) == 1


class TerminalCompletionService(CompletionService):
    """Supply terminal provider outcomes without testing GTA's transport retries."""

    async def complete(self, request, credentials=None):
        return await self.adapter.complete(request, credentials)


@pytest.mark.asyncio
async def test_rate_limit_after_validation_feedback_keeps_prior_response() -> None:
    adapter = MockAdapter([response("invalid"), RateLimitedError(retry_after=0.0)])
    result = await run_stage(
        Prepared(),
        evaluate=evaluate,
        feedback=feedback,
        finish=FINISH_MESSAGES,
        execution=build_provider_execution(TerminalCompletionService(adapter)),
    )
    assert result.output == "invalid" and not result.report.valid
    assert {issue.code for issue in result.report.issues} == {"invalid", "rate_limited"}
    assert result.turns[0].raw_response == "invalid"
    assert result.transcript[-2].content == "invalid"
    assert result.usage_by_call[0].output_tokens == 3


@pytest.mark.asyncio
async def test_rate_limit_after_tool_response_keeps_transcript_and_usage() -> None:
    call = ToolCall(
        id="lookup", name="term_details", arguments={"iri": str(EX.Petition)}
    )
    adapter = MockAdapter([response(calls=(call,)), RateLimitedError(retry_after=0.0)])
    result = await run_stage(
        Prepared(),
        evaluate=evaluate,
        feedback=feedback,
        finish=FINISH_MESSAGES,
        execution=build_provider_execution(TerminalCompletionService(adapter)),
        tools=ToolRuntime(request_tool_context()),
    )
    assert result.output is None and not result.report.valid
    assert result.report.issues[0].code == "rate_limited"
    assert tuple(item.model_dump() for item in result.transcript[-2].tool_calls) == (
        call.model_dump(),
    )
    assert result.transcript[-1].tool_call_id == "lookup"
    assert result.usage_by_call[0].output_tokens == 3


@pytest.mark.asyncio
async def test_multi_call_round_answers_all_ids_and_preserves_native_state() -> None:
    state = SessionState(
        version=1,
        provider="test",
        model="test",
        connection_mode="mock",
        data={"opaque": "native-fragment"},
    )
    calls = (
        ToolCall(id="a", name="term_details", arguments={"iri": str(EX.Petition)}),
        ToolCall(id="b", name="source_reference", arguments={"reference": "@1/14"}),
    )
    adapter = MockAdapter(
        [response(calls=calls, state=state), response("final", state=state)]
    )
    result = await run_stage(
        Prepared(),
        evaluate=evaluate,
        feedback=feedback,
        finish=FINISH_MESSAGES,
        execution=build_provider_execution(CompletionService(adapter)),
        tools=ToolRuntime(request_tool_context()),
    )
    assert result.output == "final" and result.report.valid
    assert len(adapter.requests) == 2
    second = adapter.requests[1]
    assert tuple(call.model_dump() for call in second.messages[-3].tool_calls) == tuple(
        call.model_dump() for call in calls
    )
    assert second.messages[-3].provider_state.model_dump() == state.model_dump()
    assert [message.tool_call_id for message in second.messages[-2:]] == ["a", "b"]
    assert json.loads(second.messages[-2].content or "")["label"] == "Petition"
    assert result.turns[0].assistant_message == result.transcript[-1]
    assert result.transcript[-1].provider_state.model_dump() == state.model_dump()
    assert len(result.usage_by_call) == 2
    assert [usage.output_tokens for usage in result.usage_by_call] == [3, 3]


@pytest.mark.asyncio
async def test_repeated_request_stops_after_one_finish_instruction() -> None:
    def call(identity: str) -> ToolCall:
        return ToolCall(
            id=identity,
            name="term_search",
            arguments={"query": "petition"},
        )

    from gta.completion.models import SamplingSettings

    reported = SamplingSettings(temperature=0.2, source="request")
    adapter = MockAdapter(
        [
            response(calls=(call("one"),)),
            response(calls=(call("two"),)),
            response("final").model_copy(update={"sampling": reported}),
        ]
    )
    result = await run_stage(
        Prepared(),
        evaluate=evaluate,
        feedback=feedback,
        finish=FINISH_MESSAGES,
        execution=build_provider_execution(CompletionService(adapter)),
        tools=ToolRuntime(request_tool_context()),
    )
    assert result.report.valid and len(adapter.requests) == 3
    assert [
        message.tool_call_id
        for message in adapter.requests[2].messages
        if message.role == "tool"
    ] == ["one", "two"]
    assert "Finish now" in (adapter.requests[2].messages[-1].content or "")

    assert result.sampling_by_call[:2] == (None, None)
    assert result.sampling_by_call[2].temperature == 0.2
    assert result.sampling_by_call[2].source == "request"


@pytest.mark.asyncio
async def test_invalid_tool_input_can_be_corrected_but_scope_corruption_is_fatal(
    monkeypatch,
) -> None:
    adapter = MockAdapter(
        [
            response(
                calls=(
                    ToolCall(
                        id="bad",
                        name="term_details",
                        arguments={"iri": str(EX.Unknown)},
                    ),
                )
            ),
            response("final"),
        ]
    )
    result = await run_stage(
        Prepared(),
        evaluate=evaluate,
        feedback=feedback,
        finish=FINISH_MESSAGES,
        execution=build_provider_execution(CompletionService(adapter)),
        tools=ToolRuntime(request_tool_context()),
    )
    assert result.report.valid
    assert (
        json.loads(
            next(
                message.content or ""
                for message in adapter.requests[1].messages
                if message.tool_call_id == "bad"
            )
        )["error"]
        == "invalid_tool_input"
    )

    corruption = ToolContextError("snapshot changed")

    def corrupt(*_args):
        raise corruption

    monkeypatch.setattr(
        "datamodel_workflow.generation.execution.execute_request_tool",
        corrupt,
    )
    fatal_adapter = MockAdapter(
        [
            response(
                calls=(
                    ToolCall(
                        id="bad",
                        name="term_details",
                        arguments={"iri": str(EX.Petition)},
                    ),
                )
            )
        ]
    )
    with pytest.raises(StageInterrupted) as failure:
        await run_stage(
            Prepared(),
            evaluate=evaluate,
            feedback=feedback,
            finish=FINISH_MESSAGES,
            execution=build_provider_execution(CompletionService(fatal_adapter)),
            tools=ToolRuntime(request_tool_context()),
        )

    assert failure.value.cause is corruption
    assert failure.value.partial.transcript[-1].tool_calls[0].id == "bad"
    assert not failure.value.partial.report.valid
    assert len(fatal_adapter.requests) == 1


@pytest.mark.asyncio
async def test_budget_and_unexpected_tools_never_enter_feedback() -> None:
    prepared = Prepared()
    definitions = tool_definitions(request_tool_context().enabled_tools)
    definitions_message = Message(
        role="system",
        content=json.dumps(
            [item.model_dump(mode="json") for item in definitions],
            ensure_ascii=False,
            sort_keys=True,
        ),
    )
    first_estimate = estimate_tokens((*prepared.messages, definitions_message)).tokens
    limited = Prepared(request_token_budget=first_estimate + 4)
    adapter = MockAdapter(
        [
            response(
                calls=(
                    ToolCall(
                        id="one",
                        name="term_details",
                        arguments={"iri": str(EX.Petition)},
                    ),
                )
            )
        ]
    )
    result = await run_stage(
        limited,
        evaluate=evaluate,
        feedback=feedback,
        finish=FINISH_MESSAGES,
        execution=build_provider_execution(CompletionService(adapter)),
        tools=ToolRuntime(request_tool_context()),
    )
    assert len(adapter.requests) == 1
    assert {issue.code for issue in result.report.issues} == {
        "feedback_budget_exceeded"
    }
    assert len(result.transcript) > len(prepared.messages)
    unexpected_adapter = MockAdapter(
        [
            response(
                calls=(
                    ToolCall(
                        id="unexpected",
                        name="term_details",
                        arguments={"iri": str(EX.Petition)},
                    ),
                )
            )
        ]
    )
    with pytest.raises(StageInterrupted) as failure:
        await run_stage(
            prepared,
            evaluate=evaluate,
            feedback=feedback,
            finish=FINISH_MESSAGES,
            execution=build_provider_execution(CompletionService(unexpected_adapter)),
        )
    assert isinstance(failure.value.cause, IntegrityViolation)
    assert failure.value.cause.code == ("integrity_violation")
    assert len(unexpected_adapter.requests) == 1


@pytest.mark.asyncio
async def test_no_tool_stage_keeps_feedback_and_final_fragment() -> None:
    adapter = MockAdapter([response("invalid"), response("final")])
    result = await run_stage(
        Prepared(),
        evaluate=evaluate,
        feedback=feedback,
        finish=FINISH_MESSAGES,
        execution=build_provider_execution(CompletionService(adapter)),
    )
    assert result.report.valid and len(result.turns) == 2
    assert adapter.requests[1].messages[-2].content == "invalid"
    assert adapter.requests[1].messages[-1].content == "Revise the draft"
    assert result.turns[-1].assistant_message == result.transcript[-1]
    assert len(result.usage_by_call) == len(result.turns) == 2


@pytest.mark.asyncio
async def test_reused_native_tool_id_is_rejected_before_another_call() -> None:
    repeated = ToolCall(id="same", name="term_search", arguments={"query": "petition"})
    adapter = MockAdapter(
        [
            response(calls=(repeated,)),
            response(calls=(repeated,)),
        ]
    )
    with pytest.raises(StageInterrupted) as failure:
        await run_stage(
            Prepared(),
            evaluate=evaluate,
            feedback=feedback,
            finish=FINISH_MESSAGES,
            execution=build_provider_execution(CompletionService(adapter)),
            tools=ToolRuntime(request_tool_context()),
        )
    assert isinstance(failure.value.cause, IntegrityViolation)
    assert failure.value.cause.code == ("integrity_violation")
    assert len(adapter.requests) == 2


@pytest.mark.asyncio
async def test_tool_request_after_finish_instruction_returns_incomplete_once() -> None:
    def call(identity: str) -> ToolCall:
        return ToolCall(
            id=identity, name="term_search", arguments={"query": "petition"}
        )

    adapter = MockAdapter(
        [
            response(calls=(call("one"),)),
            response(calls=(call("two"),)),
            response(calls=(call("three"),)),
        ]
    )
    result = await run_stage(
        Prepared(),
        evaluate=evaluate,
        feedback=feedback,
        finish=FINISH_MESSAGES,
        execution=build_provider_execution(CompletionService(adapter)),
        tools=ToolRuntime(request_tool_context()),
    )
    assert len(adapter.requests) == 3
    assert result.output is None and not result.report.valid
    assert {issue.code for issue in result.report.issues} == {"tool_no_final_answer"}
    assert [
        message.tool_call_id for message in result.transcript if message.role == "tool"
    ] == ["one", "two", "three"]
    assert len(result.usage_by_call) == 3


def test_tool_runtime_and_feedback_bounds() -> None:
    context = request_tool_context()
    limits = RunLimits(max_provider_calls_per_stage=1)
    frozen_limits = limits.model_dump_json()
    with pytest.raises(InvalidRequest) as failure:
        ToolRuntime(context, limits=limits)
    assert failure.value.code == ("generation.tool_final_call_required")
    assert limits.model_dump_json() == frozen_limits
    assert (
        ToolRuntime(
            context, limits=RunLimits(max_provider_calls_per_stage=2)
        ).max_provider_calls
        == 2
    )
    with pytest.raises(ValidationError):
        ToolRuntime(request_tool_context(), limits=RunLimits(max_tool_calls=33))
    for value in (True, 1.5):
        with pytest.raises(ValidationError):
            ToolRuntime(request_tool_context(), limits=RunLimits(max_tool_rounds=value))


@pytest.mark.asyncio
async def test_tool_definitions_count_toward_initial_request_budget() -> None:
    messages = Prepared().messages
    tools = ToolRuntime(request_tool_context())
    definitions = tool_definitions(tools.context.enabled_tools)
    prompt_only = estimate_tokens(messages).tokens
    full_request = estimated_request_tokens(messages, definitions)
    assert full_request > prompt_only
    adapter = MockAdapter([])
    with pytest.raises(InvalidRequest) as failure:
        await run_stage(
            Prepared(request_token_budget=prompt_only + 1),
            evaluate=evaluate,
            feedback=feedback,
            finish=FINISH_MESSAGES,
            execution=build_provider_execution(CompletionService(adapter)),
            tools=tools,
        )
    assert failure.value.code == ("generation.request_token_budget_exceeded")
    assert not adapter.requests


@pytest.mark.asyncio
async def test_oversized_native_tool_metadata_fails_before_tool_execution() -> None:
    calls = tuple(
        ToolCall(
            id=f"call-{index}",
            name="term_search",
            arguments={"query": "petition"},
        )
        for index in range(13)
    )
    adapter = MockAdapter([response(calls=calls)])
    with pytest.raises(StageInterrupted) as failure:
        await run_stage(
            Prepared(),
            evaluate=evaluate,
            feedback=feedback,
            finish=FINISH_MESSAGES,
            execution=build_provider_execution(CompletionService(adapter)),
            tools=ToolRuntime(request_tool_context()),
        )
    assert isinstance(failure.value.cause, IntegrityViolation)
    assert failure.value.cause.code == ("integrity_violation")
    assert len(adapter.requests) == 1
    oversized_id_adapter = MockAdapter(
        [
            response(
                calls=(
                    ToolCall(
                        id="a" * 121,
                        name="term_search",
                        arguments={"query": "petition"},
                    ),
                )
            )
        ]
    )
    with pytest.raises(StageInterrupted) as failure:
        await run_stage(
            Prepared(),
            evaluate=evaluate,
            feedback=feedback,
            finish=FINISH_MESSAGES,
            execution=build_provider_execution(CompletionService(oversized_id_adapter)),
            tools=ToolRuntime(request_tool_context()),
        )
    assert isinstance(failure.value.cause, IntegrityViolation)
    assert failure.value.cause.code == ("integrity_violation")
    assert len(oversized_id_adapter.requests) == 1


@pytest.mark.asyncio
async def test_shared_run_budget_stops_later_stage_and_keeps_partial_draft() -> None:
    budget = RunBudget(
        RunLimits(max_total_provider_calls=1, max_total_estimated_tokens=100_000)
    )
    first_adapter = MockAdapter([response("incomplete")])
    first = await run_stage(
        Prepared(),
        evaluate=evaluate,
        feedback=feedback,
        finish=FINISH_MESSAGES,
        execution=build_provider_execution(CompletionService(first_adapter)),
        run_budget=budget,
    )
    assert first.output == "incomplete"
    assert len(first.turns) == len(first.usage_by_call) == 1
    assert {issue.code for issue in first.report.issues} == {
        "invalid",
        "run_budget_exceeded",
    }
    assert budget.calls_used == 1 and budget.estimated_tokens_used > 0
    second_adapter = MockAdapter([response("final")])
    second = await run_stage(
        Prepared(),
        evaluate=evaluate,
        feedback=feedback,
        finish=FINISH_MESSAGES,
        execution=build_provider_execution(CompletionService(second_adapter)),
        run_budget=budget,
    )
    assert second.output is None and not second.report.valid
    assert {issue.code for issue in second.report.issues} == {"run_budget_exceeded"}
    assert second.transcript == Prepared().messages
    assert second_adapter.requests == []


@pytest.mark.asyncio
async def test_shared_estimated_token_budget_includes_output_reserve() -> None:
    prepared = Prepared(max_output_tokens=50)
    estimate = estimate_tokens(prepared.messages).tokens + 50
    budget = RunBudget(
        RunLimits(max_total_provider_calls=2, max_total_estimated_tokens=estimate)
    )
    first = MockAdapter([response("final")])
    assert (
        await run_stage(
            prepared,
            evaluate=evaluate,
            feedback=feedback,
            finish=FINISH_MESSAGES,
            execution=build_provider_execution(CompletionService(first)),
            run_budget=budget,
        )
    ).report.valid
    second = MockAdapter([response("final")])
    blocked = await run_stage(
        prepared,
        evaluate=evaluate,
        feedback=feedback,
        finish=FINISH_MESSAGES,
        execution=build_provider_execution(CompletionService(second)),
        run_budget=budget,
    )
    assert {issue.code for issue in blocked.report.issues} == {"run_budget_exceeded"}
    assert budget.estimated_tokens_used == estimate and second.requests == []


@pytest.mark.asyncio
async def test_owned_deadline_bounds_provider_await_and_reports_unknown_outcome(
    monkeypatch,
) -> None:
    budget = RunBudget(
        RunLimits(
            max_total_provider_calls=2,
            max_total_estimated_tokens=10_000,
            deadline_seconds=0.001,
        )
    )
    clock = budget._started_at
    monkeypatch.setattr(
        "datamodel_workflow.generation.execution.monotonic", lambda: clock
    )

    class SlowAdapter:
        async def complete(self, _request, _credentials):
            nonlocal clock
            clock += budget.deadline_seconds
            await asyncio.Event().wait()

        async def close(self):
            return None

    result = await run_stage(
        Prepared(),
        evaluate=evaluate,
        feedback=feedback,
        finish=FINISH_MESSAGES,
        execution=build_provider_execution(CompletionService(SlowAdapter())),
        run_budget=budget,
    )
    assert not result.report.valid and result.output is None
    assert {issue.code for issue in result.report.issues} == {"run_deadline_exceeded"}
    assert budget.calls_used == 1


def test_run_budget_rejects_unbounded_or_nonfinite_values() -> None:
    for kwargs in (
        {"max_total_provider_calls": True, "max_total_estimated_tokens": 10},
        {"max_total_provider_calls": 1, "max_total_estimated_tokens": 0},
        {
            "max_total_provider_calls": 1,
            "max_total_estimated_tokens": 10,
            "deadline_seconds": float("inf"),
        },
    ):
        with pytest.raises(ValueError):
            RunLimits(**kwargs)


@pytest.mark.asyncio
async def test_emulated_tool_block_is_normalized_only_by_gta() -> None:
    block = (
        '```gta-tools\n[{"id":"emulated","name":"term_search",'
        '"arguments":{"query":"petition"}}]\n```'
    )
    adapter = MockAdapter([response(block), response("final")])
    result = await run_stage(
        Prepared(),
        evaluate=evaluate,
        feedback=feedback,
        finish=FINISH_MESSAGES,
        execution=build_provider_execution(CompletionService(adapter)),
        tools=ToolRuntime(request_tool_context(), tool_mode="emulated"),
    )
    assert result.report.valid
    assert len(adapter.requests) == 2
    assert adapter.requests[0].tools == ()
    assert any(message.tool_call_id == "emulated" for message in result.transcript)


@pytest.mark.asyncio
async def test_unsupported_cap_rejects_before_reservation_but_pinned_managed_estimate_runs():
    selected = CompletionSelection(
        provider="openai",
        model="codex",
        connection_id="device",
        connection_mode="local",
    )
    budget = RunBudget(
        RunLimits(max_total_provider_calls=2, max_total_estimated_tokens=10000)
    )
    untouched = MockAdapter([response("final")])
    with pytest.raises(InvalidRequest) as failure:
        await run_stage(
            Prepared(selection=selected, max_output_tokens=32),
            evaluate=evaluate,
            feedback=feedback,
            finish=FINISH_MESSAGES,
            execution=build_provider_execution(CompletionService(untouched)),
            run_budget=budget,
        )
    assert failure.value.code == ("generation.output_cap_unsupported")
    assert untouched.requests == [] and budget.calls_used == 0
    managed = MockAdapter([response("final")])
    result = await run_stage(
        Prepared(selection=selected, estimated_output_tokens=32),
        evaluate=evaluate,
        feedback=feedback,
        finish=FINISH_MESSAGES,
        execution=build_provider_execution(CompletionService(managed)),
        run_budget=budget,
    )
    assert result.report.valid and len(managed.requests) == 1
    assert managed.requests[0].max_output_tokens is None
    assert budget.calls_used == 1
    assert (
        budget.estimated_tokens_used
        == estimated_request_tokens(Prepared().messages) + 32
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("with_tools", [False, True])
async def test_frozen_stage_call_limit_caps_correction_rounds(with_tools):
    adapter = MockAdapter([response("invalid"), response("invalid"), response("final")])
    result = await run_stage(
        Prepared(feedback_limit=8, max_provider_calls_per_stage=2),
        evaluate=evaluate,
        feedback=feedback,
        execution=build_provider_execution(CompletionService(adapter)),
        tools=ToolRuntime(request_tool_context()) if with_tools else None,
        finish=FINISH_MESSAGES,
    )
    assert len(adapter.requests) == len(result.usage_by_call) == 2
    assert not result.report.valid
    assert "provider_call_limit" in {issue.code for issue in result.report.issues}


@pytest.mark.asyncio
async def test_frozen_lookups_share_transcript_usage_and_stage_call_cap():
    from tests.support.knowledge import lookup_context

    calls = (
        ToolCall(id="axiom", name="term_axioms", arguments={"iri": str(EX.Petition)}),
        ToolCall(
            id="guideline", name="guideline_lookup", arguments={"query": "petition"}
        ),
    )
    adapter = MockAdapter(
        [response(calls=calls), response("final"), response("must not run")]
    )
    result = await run_stage(
        Prepared(max_provider_calls_per_stage=2),
        evaluate=evaluate,
        feedback=feedback,
        finish=FINISH_MESSAGES,
        execution=build_provider_execution(CompletionService(adapter)),
        tools=ToolRuntime(
            lookup_context(), limits=RunLimits(max_provider_calls_per_stage=2)
        ),
    )
    assert result.report.valid and result.output == "final"
    assert len(adapter.requests) == len(result.usage_by_call) == 2
    replies = {
        item.tool_call_id: json.loads(item.content)
        for item in result.transcript
        if item.role == "tool"
    }
    assert "Reviewed axiom" in replies["axiom"]["content"]
    assert (
        replies["guideline"]["revision_sha256"]
        == lookup_context().guidelines.revision_sha256
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("requested", [None, 0.2])
async def test_reported_sampling_tracks_tool_and_correction_responses(requested):
    from gta.completion.models import SamplingSettings as GTASampling
    from datamodel_workflow.core.completion import SamplingSettings

    reported = GTASampling(
        temperature=0.6 if requested is None else requested,
        top_p=0.9,
        source="model_default" if requested is None else "request",
    )
    call = ToolCall(
        id="lookup", name="term_details", arguments={"iri": str(EX.Petition)}
    )
    replies = [
        response(calls=(call,)),
        response("invalid"),
        response("final"),
    ]
    replies = [
        reply.model_copy(update={"sampling": reported if index % 2 == 0 else None})
        for index, reply in enumerate(replies)
    ]
    adapter = MockAdapter(replies)
    result = await run_stage(
        Prepared(temperature=requested),
        evaluate=evaluate,
        feedback=feedback,
        finish=FINISH_MESSAGES,
        execution=build_provider_execution(CompletionService(adapter)),
        tools=ToolRuntime(request_tool_context()),
    )
    assert result.report.valid and result.output == "final"
    assert len(adapter.requests) == len(result.usage_by_call) == 3
    expected = SamplingSettings.model_validate_json(reported.model_dump_json())
    assert result.sampling_by_call == (expected, None, expected)
    assert all(request.temperature == requested for request in adapter.requests)


@pytest.mark.asyncio
async def test_failed_call_has_no_fabricated_sampling_receipt():
    from gta.completion.models import SamplingSettings

    reported = SamplingSettings(temperature=0.3, source="model_default")
    adapter = MockAdapter(
        [
            response("invalid").model_copy(update={"sampling": reported}),
            RateLimitedError(retry_after=0.0),
        ]
    )
    result = await run_stage(
        Prepared(),
        evaluate=evaluate,
        feedback=feedback,
        finish=FINISH_MESSAGES,
        execution=build_provider_execution(TerminalCompletionService(adapter)),
    )
    assert not result.report.valid
    assert len(adapter.requests) == 2
    assert len(result.sampling_by_call) == len(result.usage_by_call) == 1
    assert result.sampling_by_call[0].temperature == 0.3


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "phase", ["evaluation", "tool_access", "next_access", "provider"]
)
async def test_interrupted_stage_retains_received_response_before_processing(phase):
    from gta.completion.models import SamplingSettings

    cause = InvalidRequest("private-failure-detail", code="test.access_denied")
    call = ToolCall(
        id="lookup", name="term_details", arguments={"iri": str(EX.Petition)}
    )
    first = response(calls=(call,)) if phase == "tool_access" else response("invalid")
    first = first.model_copy(
        update={
            "sampling": SamplingSettings(temperature=0.3, source="model_default"),
            "provider_model": "reported-model",
            "request_id": "partial-call",
        }
    )
    adapter = MockAdapter([first, cause])

    async def check_access():
        if phase in {"tool_access", "next_access"} and adapter.requests:
            raise cause

    async def evaluate_response(raw):
        if phase == "evaluation":
            raise cause
        return await evaluate(raw)

    with pytest.raises(StageInterrupted) as failure:
        await run_stage(
            Prepared(),
            evaluate=evaluate_response,
            feedback=feedback,
            finish=FINISH_MESSAGES,
            execution=build_provider_execution(
                CompletionService(adapter), before_sensitive_use=check_access
            ),
            tools=ToolRuntime(request_tool_context())
            if phase == "tool_access"
            else None,
        )
    interrupted = failure.value
    partial = interrupted.partial
    assert interrupted.cause is interrupted.__cause__ is cause
    assert not partial.report.valid
    assert "stage_interrupted" in {issue.code for issue in partial.report.issues}
    assert [
        message.content for message in partial.transcript if message.role == "assistant"
    ] == [first.message.content]
    assert len(partial.usage_by_call) == len(partial.sampling_by_call) == 1
    assert partial.sampling_by_call[0].temperature == 0.3
    assert len(partial.calls) == 1
    assert partial.calls[0].provider_model == "reported-model"
    assert partial.calls[0].request_id == "partial-call"
    assert partial.calls[0].sampling == partial.sampling_by_call[0]
    if phase == "evaluation":
        assert partial.turns[0].raw_response == "invalid"
        assert partial.turns[0].messages == Prepared().messages
        assert not partial.turns[0].report.valid
    assert "private-failure-detail" not in repr(partial)
    assert len(adapter.requests) == (2 if phase == "provider" else 1)


@pytest.mark.asyncio
async def test_later_tool_failure_preserves_earlier_completed_tool_reply(monkeypatch):
    from datamodel_workflow.generation.execution import execute_request_tool

    cause = ToolContextError("private-context-detail")

    def execute(name, arguments, context):
        if name == "term_search":
            raise cause
        return execute_request_tool(name, arguments, context)

    monkeypatch.setattr(
        "datamodel_workflow.generation.execution.execute_request_tool", execute
    )
    calls = (
        ToolCall(id="first", name="term_details", arguments={"iri": str(EX.Petition)}),
        ToolCall(id="second", name="term_search", arguments={"query": "petition"}),
    )
    adapter = MockAdapter([response(calls=calls)])
    with pytest.raises(StageInterrupted) as failure:
        await run_stage(
            Prepared(),
            evaluate=evaluate,
            feedback=feedback,
            finish=FINISH_MESSAGES,
            execution=build_provider_execution(CompletionService(adapter)),
            tools=ToolRuntime(request_tool_context()),
        )
    partial = failure.value.partial
    assert failure.value.cause is cause
    assert partial.transcript[-2].tool_calls == calls
    assert partial.transcript[-1].tool_call_id == "first"
    assert json.loads(partial.transcript[-1].content)["label"] == "Petition"
    assert partial.sampling_by_call == (None,)
    assert len(adapter.requests) == 1


@pytest.mark.asyncio
async def test_access_failure_before_first_response_preserves_original_error():
    cause = InvalidRequest("denied", code="test.access_denied")

    async def check_access():
        raise cause

    adapter = MockAdapter([response("final")])
    with pytest.raises(InvalidRequest) as failure:
        await run_stage(
            Prepared(),
            evaluate=evaluate,
            feedback=feedback,
            execution=build_provider_execution(
                CompletionService(adapter), before_sensitive_use=check_access
            ),
        )
    assert failure.value is cause
    assert adapter.requests == []
