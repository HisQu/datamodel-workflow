"""Retained cursors never escape the stage that obtained them."""

from dataclasses import replace

import pytest
from gta.completion.errors import InvalidRequestError

from datamodel_workflow.core.completion import (
    CompletionRequest,
    CompletionResponse,
    Message,
    SessionState,
)
from datamodel_workflow.generation.context import CompletionSelection
from datamodel_workflow.generation.execution import (
    ProviderExecution,
    StageInterrupted,
    RunBudget,
    run_stage,
)
from tests.support.generation_execution import Prepared, evaluate, feedback
from datamodel_workflow.generation.provider import ProviderSessionExpired
from datamodel_workflow.core.limits import RunLimits


class SessionProvider:
    def __init__(self) -> None:
        self.requests: list[CompletionRequest] = []

    async def __aexit__(self, *args: object) -> None:
        pass

    def validate_request(self, request: CompletionRequest) -> None:
        pass

    def estimate_tokens(self, messages: tuple[Message, ...]) -> int:
        return len(messages)

    async def complete(self, request: CompletionRequest) -> CompletionResponse:
        self.requests.append(request)
        return CompletionResponse(
            message=Message(
                role="assistant",
                content="draft" if request.session is None else "final",
            ),
            session=SessionState(
                version=1,
                provider=request.provider,
                model=request.model,
                connection_mode=request.connection_mode,
                data={"opaque_cursor": str(len(self.requests))},
            ),
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("change", ["provider", "connection", "stage"])
async def test_new_provider_connection_or_stage_starts_without_previous_cursor(
    change: str,
) -> None:
    service = SessionProvider()
    prepared = Prepared(
        selection=CompletionSelection(
            provider="openai",
            model="offline-model",
            connection_id="alice-connection",
            provider_session_retention="provider",
        )
    )
    first = await run_stage(
        prepared,
        evaluate=evaluate,
        feedback=feedback,
        execution=ProviderExecution(service),
    )
    if change == "provider":
        selection = prepared.selection.model_copy(update={"provider": "anthropic"})
    elif change == "connection":
        selection = prepared.selection.model_copy(
            update={"connection_id": "bob-connection"}
        )
    else:
        selection = prepared.selection
    second = await run_stage(
        replace(prepared, selection=selection),
        evaluate=evaluate,
        feedback=feedback,
        execution=ProviderExecution(service),
    )
    original, continuation, fresh, fresh_continuation = service.requests
    assert first.output == second.output == "final"
    assert original.session is fresh.session is None
    assert continuation.session.data == {"opaque_cursor": "1"}
    assert fresh_continuation.session.data == {"opaque_cursor": "3"}
    assert original.session_context == continuation.session_context
    assert fresh.session_context == fresh_continuation.session_context
    assert original.session_context.scope != fresh.session_context.scope
    assert fresh.session_context.connection_id == selection.connection_id
    # Every continuation still includes the full replay, independently of a cursor.
    assert continuation.messages == first.transcript[:-1]
    assert fresh_continuation.messages == second.transcript[:-1]
    assert fresh.messages == prepared.messages


@pytest.mark.asyncio
async def test_generic_invalid_request_is_not_treated_as_session_expiry() -> None:
    class RejectContinuation(SessionProvider):
        async def complete(self, request: CompletionRequest) -> CompletionResponse:
            if request.session is not None:
                self.requests.append(request)
                raise InvalidRequestError("session expired")
            return await super().complete(request)

    service = RejectContinuation()
    with pytest.raises(StageInterrupted) as failure:
        await run_stage(
            Prepared(
                selection=CompletionSelection(
                    provider="openai",
                    model="offline-model",
                    provider_session_retention="provider",
                )
            ),
            evaluate=evaluate,
            feedback=feedback,
            execution=ProviderExecution(service),
        )
    assert isinstance(failure.value.__cause__, InvalidRequestError)
    assert len(service.requests) == 2
    assert service.requests[-1].session is not None


class ExpiringProvider(SessionProvider):
    async def complete(self, request: CompletionRequest) -> CompletionResponse:
        if self.requests:
            self.requests.append(request)
            if len(self.requests) == 2:
                raise ProviderSessionExpired()
            return CompletionResponse(
                message=Message(role="assistant", content="final")
            )
        return await super().complete(request)


def retained_prepared(**limits: object) -> Prepared:
    return replace(
        Prepared(
            selection=CompletionSelection(
                provider="openai",
                model="offline-model",
                provider_session_retention="provider",
            )
        ),
        **limits,
    )


@pytest.mark.asyncio
async def test_expired_cursor_replays_full_transcript_with_equivalent_output() -> None:
    service = ExpiringProvider()
    budget = RunBudget(RunLimits())
    accesses = []

    async def check_access() -> None:
        accesses.append(True)

    result = await run_stage(
        retained_prepared(),
        evaluate=evaluate,
        feedback=feedback,
        execution=ProviderExecution(service, check_access),
        run_budget=budget,
    )
    assert result.output == "final"
    assert result.report.valid
    assert len(service.requests) == budget.calls_used == len(accesses) == 3
    assert service.requests[1].session is not None
    assert service.requests[2].session is None
    assert service.requests[2].messages == service.requests[1].messages
    assert len(result.calls) == len(result.usage_by_call) == 2
    assert result.transcript == (
        *service.requests[2].messages,
        Message(role="assistant", content="final"),
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("limit", ["stage", "run", "access"])
async def test_replay_obeys_existing_limits_and_access_checks(limit: str) -> None:
    service = ExpiringProvider()
    accesses = []

    async def check_access() -> None:
        accesses.append(True)
        if limit == "access" and len(accesses) == 3:
            raise PermissionError("source access revoked")

    budget = RunBudget(RunLimits(max_total_provider_calls=2 if limit == "run" else 4))
    arguments = dict(
        evaluate=evaluate,
        feedback=feedback,
        execution=ProviderExecution(service, check_access),
        run_budget=budget,
    )
    prepared = retained_prepared(
        max_provider_calls_per_stage=2 if limit == "stage" else 4
    )
    if limit == "access":
        with pytest.raises(StageInterrupted) as failure:
            await run_stage(prepared, **arguments)
        assert isinstance(failure.value.__cause__, PermissionError)
    else:
        result = await run_stage(prepared, **arguments)
        assert not result.report.valid
        assert result.report.issues[-1].code == (
            "provider_call_limit" if limit == "stage" else "run_budget_exceeded"
        )
    assert len(service.requests) == budget.calls_used == 2


@pytest.mark.asyncio
async def test_expiry_without_cursor_propagates_and_repeated_expiry_stops() -> None:
    class AlwaysExpired(SessionProvider):
        async def complete(self, request: CompletionRequest) -> CompletionResponse:
            self.requests.append(request)
            raise ProviderSessionExpired()

    service = AlwaysExpired()
    with pytest.raises(ProviderSessionExpired):
        await run_stage(
            retained_prepared(),
            evaluate=evaluate,
            feedback=feedback,
            execution=ProviderExecution(service),
        )
    assert len(service.requests) == 1

    class RepeatedExpiry(ExpiringProvider):
        async def complete(self, request: CompletionRequest) -> CompletionResponse:
            if len(self.requests) == 2:
                self.requests.append(request)
                raise ProviderSessionExpired()
            return await super().complete(request)

    repeated = RepeatedExpiry()
    with pytest.raises(StageInterrupted) as failure:
        await run_stage(
            retained_prepared(),
            evaluate=evaluate,
            feedback=feedback,
            execution=ProviderExecution(repeated),
        )
    assert isinstance(failure.value.__cause__, ProviderSessionExpired)
    assert len(repeated.requests) == 3


@pytest.mark.asyncio
async def test_a_new_cursor_after_replay_does_not_allow_another_replay() -> None:
    class ExpireAgain(SessionProvider):
        async def complete(self, request: CompletionRequest) -> CompletionResponse:
            if request.session is not None:
                self.requests.append(request)
                raise ProviderSessionExpired()
            return await super().complete(request)

    service = ExpireAgain()
    with pytest.raises(StageInterrupted) as failure:
        await run_stage(
            retained_prepared(feedback_limit=2),
            evaluate=evaluate,
            feedback=feedback,
            execution=ProviderExecution(service),
        )
    assert isinstance(failure.value.__cause__, ProviderSessionExpired)
    assert len(service.requests) == 4
    assert service.requests[2].session is None
    assert service.requests[3].session is not None
