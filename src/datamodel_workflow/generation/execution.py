"""One bounded provider, request-tool and validation loop for installed stages."""

from __future__ import annotations

import json
import asyncio
from time import monotonic
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field, replace
from typing import Literal, Protocol
from uuid import uuid4

from datamodel_workflow.core.completion import (
    CallRecord,
    CompletionRequest,
    CompletionResponse,
    SamplingSettings,
    Message,
    ToolCall,
    ToolDefinition,
    Usage,
    RetainedSessionContext,
    SessionState,
)
from .provider import CompletionPort, ProviderRateLimited, ProviderSessionExpired
from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest

from datamodel_workflow.core.reports import Issue, StageReport
from datamodel_workflow.datamodel.validation.check_outcome import (
    CheckEvidence,
    CheckOutcome,
)
from datamodel_workflow.generation.context import CompletionSelection, GenerationTurn
from datamodel_workflow.core.limits import RunLimits
from .token_accounting import (
    estimated_request_tokens as estimated_request_tokens,
    reserved_request_tokens as reserved_request_tokens,
)
from .request_tools import (
    MAX_TOOL_ARGUMENT_CHARACTERS,
    MAX_TOOL_CALL_ID_CHARACTERS,
    MAX_TOOL_CALL_NAME_CHARACTERS,
    MAX_TOOL_REPLY_BYTES,
    RequestToolContext,
    ToolContextError,
    ToolInputError,
    execute_request_tool,
    tool_definitions,
)
from .search import (
    SearchReceipt,
    SearchSession,
    search_arguments,
)


@dataclass(frozen=True)
class ProviderExecution:
    """Runtime provider transport and authorization; never a frozen input record."""

    service: CompletionPort | None = field(repr=False)
    before_sensitive_use: Callable[[], Awaitable[None]] | None = field(
        default=None, repr=False
    )


class StageCall(Protocol):
    @property
    def selection(self) -> CompletionSelection: ...

    @property
    def messages(self) -> tuple[Message, ...]: ...

    @property
    def run_limits(self) -> RunLimits: ...

    @property
    def temperature(self) -> float | None: ...


@dataclass
class RunBudget:
    """One in-memory aggregate estimate across sequential stages, not a bill."""

    limits: RunLimits
    calls_used: int = field(default=0, init=False)
    estimated_tokens_used: int = field(default=0, init=False)
    _started_at: float = field(default_factory=monotonic, init=False, repr=False)

    @property
    def max_calls(self) -> int:
        return self.limits.max_total_provider_calls

    @property
    def max_estimated_tokens(self) -> int:
        return self.limits.max_total_estimated_tokens

    @property
    def deadline_seconds(self) -> float | None:
        return self.limits.deadline_seconds

    def remaining_seconds(self) -> float | None:
        if self.deadline_seconds is None:
            return None
        return self.deadline_seconds - (monotonic() - self._started_at)

    def reserve(self, estimated_tokens: int) -> bool:
        """Charge before sending; an ambiguous provider outcome is never retried here."""
        if (
            self.calls_used >= self.max_calls
            or self.estimated_tokens_used + estimated_tokens > self.max_estimated_tokens
        ):
            return False
        self.calls_used += 1
        self.estimated_tokens_used += estimated_tokens
        return True

    def restore_usage(
        self, calls_used: int, estimated_tokens_used: int, *, elapsed_seconds: float = 0
    ) -> None:
        """Resume aggregate usage only within this frozen run's configured limits."""
        if self.calls_used or self.estimated_tokens_used:
            raise IntegrityViolation("run budget usage is already active")
        if (
            type(calls_used) is not int
            or not 0 <= calls_used <= self.max_calls
            or type(estimated_tokens_used) is not int
            or not 0 <= estimated_tokens_used <= self.max_estimated_tokens
        ):
            raise IntegrityViolation("checkpoint budget exceeds frozen run limits")
        self.calls_used = calls_used
        self.estimated_tokens_used = estimated_tokens_used
        if elapsed_seconds < 0:
            raise IntegrityViolation("checkpoint elapsed time is negative")
        self._started_at -= elapsed_seconds

    def elapsed_seconds(self) -> float:
        return monotonic() - self._started_at


@dataclass(frozen=True)
class ToolRuntime:
    context: RequestToolContext
    search_session: SearchSession | None = None
    corpus_search: Callable[[str, int], Awaitable[SearchReceipt]] | None = None
    limits: RunLimits = field(default_factory=RunLimits)
    tool_mode: Literal["native", "emulated"] = "native"

    @property
    def max_rounds(self) -> int:
        return self.limits.max_tool_rounds

    @property
    def max_calls(self) -> int:
        return self.limits.max_tool_calls

    @property
    def max_provider_calls(self) -> int:
        return self.limits.max_provider_calls_per_stage

    def __post_init__(self) -> None:
        if self.context.enabled_tools and self.max_provider_calls < 2:
            raise InvalidRequest(
                "request tools need a provider call reserved for the final answer",
                code="generation.tool_final_call_required",
            )
        if self.tool_mode not in {"native", "emulated"}:
            raise IntegrityViolation("unsupported request tool mode")
        if "corpus_search" in self.context.enabled_tools and (
            self.search_session is None or self.corpus_search is None
        ):
            raise IntegrityViolation(
                "corpus search needs a scoped server adapter and session"
            )


@dataclass(frozen=True)
class StageExecution[Output]:
    output: Output | None
    report: StageReport
    turns: tuple[GenerationTurn, ...]
    transcript: tuple[Message, ...] = ()
    usage_by_call: tuple[Usage, ...] = ()
    sampling_by_call: tuple[SamplingSettings | None, ...] = ()
    calls: tuple[CallRecord, ...] = ()
    check_evidence: CheckEvidence | None = None


class StageInterrupted[Output](Exception):
    """Retained exchange history for checkpointing before the original error escapes."""

    def __init__(self, partial: StageExecution[Output], cause: Exception) -> None:
        super().__init__("stage interrupted after a provider response")
        self.partial, self.cause = partial, cause


def _incomplete(report: StageReport | None, code: str, message: str) -> StageReport:
    issue = Issue(code=code, location="request", message=message)
    return CheckOutcome(
        valid=False,
        issues=(*(report.issues if report else ()), issue),
        check_evidence=getattr(report, "check_evidence", None),
    )


async def _execute_tool_call(call: ToolCall, tools: ToolRuntime) -> dict[str, object]:
    """Run one frozen lookup or the one injected scoped search adapter."""
    if call.name == "corpus_search":
        if (
            call.name not in tools.context.enabled_tools
            or tools.search_session is None
            or tools.corpus_search is None
        ):
            raise ToolInputError("corpus search is unavailable in this stage")
        try:
            query, limit = search_arguments(call.arguments, tools.search_session.policy)
        except (ValueError, InvalidRequest) as error:
            raise ToolInputError(str(error)) from error
        receipt = tools.search_session.bound(await tools.corpus_search(query, limit))
        tools.search_session.accept(receipt, query=query, limit=limit)
        return receipt.model_dump(mode="json")
    context = (
        replace(tools.context, sources=tools.search_session.sources)
        if tools.search_session is not None
        else tools.context
    )
    return execute_request_tool(call.name, call.arguments, context)


async def _tool_answers(
    calls: tuple[ToolCall, ...],
    tools: ToolRuntime,
    seen: set[str],
    *,
    exhausted: bool,
    record_reply: Callable[[Message], None],
    before_sensitive_use: Callable[[], Awaitable[None]] | None = None,
) -> bool:
    """Answer every call with its ID; a new input error permits one correction."""
    progress = False
    for call in calls:
        if exhausted:
            result: dict[str, object] = {"error": "tool_limit_reached"}
        else:
            if before_sensitive_use is not None:
                await before_sensitive_use()
            try:
                result = await _execute_tool_call(call, tools)
            except ToolInputError as error:
                result = {"error": "invalid_tool_input", "message": str(error)}
        body = json.dumps(
            result, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        )
        if len(body.encode("utf-8")) > MAX_TOOL_REPLY_BYTES:
            raise ToolContextError(
                "request tool result exceeds the bounded response size"
            )
        identity = json.dumps([call.name, body], ensure_ascii=False, sort_keys=True)
        if not exhausted and identity not in seen:
            progress = True
        seen.add(identity)
        record_reply(Message(role="tool", tool_call_id=call.id, content=body))
    return progress


@dataclass
class _StageProgress[Output]:
    """Live transcript and reservations for one stage; never a stored run contract."""

    messages: tuple[Message, ...]
    session_context: RetainedSessionContext | None = None
    session: SessionState | None = None
    session_replayed: bool = False
    turns: list[GenerationTurn] = field(default_factory=list)
    usage_by_call: list[Usage] = field(default_factory=list)
    calls: list[CallRecord] = field(default_factory=list)
    output: Output | None = None
    report: StageReport | None = None
    feedback_attempts: int = 0
    provider_calls: int = 0
    tool_rounds: int = 0
    tool_calls: int = 0
    seen_results: set[str] = field(default_factory=set)
    seen_call_ids: set[str] = field(default_factory=set)
    finish_only: bool = False

    def record_message(self, message: Message) -> None:
        self.messages = (*self.messages, message)

    def build_execution(self) -> StageExecution[Output]:
        assert self.report is not None
        return StageExecution(
            output=self.output,
            report=StageReport(valid=self.report.valid, issues=self.report.issues),
            check_evidence=getattr(self.report, "check_evidence", None),
            turns=tuple(self.turns),
            transcript=self.messages,
            usage_by_call=tuple(self.usage_by_call),
            sampling_by_call=tuple(call.sampling for call in self.calls),
            calls=tuple(self.calls),
        )


async def _complete_round[Output](
    prepared: StageCall,
    progress: _StageProgress[Output],
    definitions: tuple[ToolDefinition, ...],
    service: CompletionPort,
    tools: ToolRuntime | None,
    run_budget: RunBudget | None,
    before_sensitive_use: Callable[[], Awaitable[None]] | None,
) -> CompletionResponse | None:
    """Reserve before transport and retain ambiguous or interrupted call accounting."""
    limits = prepared.run_limits
    estimated = reserved_request_tokens(
        progress.messages,
        definitions,
        limits.max_output_tokens,
        estimated_output_tokens=limits.estimated_output_tokens,
        estimator=service.estimate_tokens,
    )
    if (
        limits.request_token_budget is not None
        and estimated > limits.request_token_budget
    ):
        if progress.report is None and not progress.provider_calls:
            raise InvalidRequest(
                "prepared request exceeds estimated token budget before its first call",
                code="generation.request_token_budget_exceeded",
            )
        progress.report = _incomplete(
            progress.report,
            "feedback_budget_exceeded",
            "estimated next request exceeds token budget; estimate is not provider-reported",
        )
        return None
    remaining = run_budget.remaining_seconds() if run_budget else None
    if remaining is not None and remaining <= 0:
        progress.report = _incomplete(
            progress.report,
            "run_deadline_exceeded",
            "run deadline reached before another provider call",
        )
        return None
    request = CompletionRequest(
        provider=prepared.selection.provider,
        model=prepared.selection.model,
        messages=progress.messages,
        connection_mode=prepared.selection.connection_mode,
        tools=definitions,
        tool_mode=tools.tool_mode if tools else "native",
        max_output_tokens=limits.max_output_tokens,
        temperature=prepared.temperature,
        session_context=progress.session_context,
        session=progress.session,
    )
    service.validate_request(request)
    if before_sensitive_use is not None:
        await before_sensitive_use()
    if run_budget and not run_budget.reserve(estimated):
        progress.report = _incomplete(
            progress.report,
            "run_budget_exceeded",
            "run estimated token or provider-call budget reached",
        )
        return None
    try:
        response = await (
            asyncio.wait_for(
                service.complete(request),
                timeout=remaining,
            )
            if remaining is not None
            else service.complete(request)
        )
    except TimeoutError:
        progress.report = _incomplete(
            progress.report,
            "run_deadline_exceeded",
            "run deadline reached during a provider call; outcome may be unknown",
        )
        return None
    except ProviderRateLimited:
        if not progress.usage_by_call:
            raise
        progress.report = _incomplete(
            progress.report,
            "rate_limited",
            "provider rate limit interrupted this stage after a response",
        )
        return None
    except ProviderSessionExpired:
        # The rejected cursor still consumed a bounded invocation/reservation.
        progress.provider_calls += 1
        raise
    progress.provider_calls += 1
    progress.usage_by_call.append(response.usage)
    progress.calls.append(CallRecord.observed(request, response))
    progress.session = response.session
    progress.record_message(response.message)
    return response


async def _complete_with_session_replay[Output](
    prepared: StageCall,
    progress: _StageProgress[Output],
    definitions: tuple[ToolDefinition, ...],
    service: CompletionPort,
    tools: ToolRuntime | None,
    run_budget: RunBudget | None,
    before_sensitive_use: Callable[[], Awaitable[None]] | None,
) -> CompletionResponse | None:
    """Recover conversation state once, through the same bounded call path."""
    try:
        return await _complete_round(
            prepared,
            progress,
            definitions,
            service,
            tools,
            run_budget,
            before_sensitive_use,
        )
    except ProviderSessionExpired:
        if progress.session is None or progress.session_replayed:
            raise
        progress.session = None
        progress.session_replayed = True
    if progress.provider_calls >= prepared.run_limits.max_provider_calls_per_stage:
        return None
    return await _complete_round(
        prepared,
        progress,
        definitions,
        service,
        tools,
        run_budget,
        before_sensitive_use,
    )


async def _tool_round[Output](
    response: CompletionResponse,
    progress: _StageProgress[Output],
    tools: ToolRuntime | None,
    definitions: tuple[ToolDefinition, ...],
    max_provider_calls: int,
    finish: tuple[Message, ...],
    before_sensitive_use: Callable[[], Awaitable[None]] | None,
) -> bool:
    """Validate call identities, answer every tool and reserve a final model response."""
    if tools is None or not definitions:
        raise IntegrityViolation("provider requested tools when this stage has none")
    calls = response.message.tool_calls
    if len(calls) > tools.max_calls or any(
        len(call.id) > MAX_TOOL_CALL_ID_CHARACTERS
        or len(call.name) > MAX_TOOL_CALL_NAME_CHARACTERS
        or len(json.dumps(call.arguments, ensure_ascii=False))
        > MAX_TOOL_ARGUMENT_CHARACTERS
        for call in calls
    ):
        raise IntegrityViolation("provider returned oversized tool call metadata")
    call_ids = {call.id for call in calls}
    if len(call_ids) != len(calls) or call_ids & progress.seen_call_ids:
        raise IntegrityViolation("provider returned a repeated tool call ID")
    progress.seen_call_ids.update(call_ids)
    exhausted = (
        progress.finish_only
        or progress.tool_rounds >= tools.max_rounds
        or progress.tool_calls + len(calls) > tools.max_calls
    )
    made_progress = await _tool_answers(
        calls,
        tools,
        progress.seen_results,
        exhausted=exhausted,
        record_reply=progress.record_message,
        before_sensitive_use=before_sensitive_use,
    )
    progress.tool_rounds += 1
    progress.tool_calls += len(calls)
    if progress.finish_only:
        progress.report = _incomplete(
            progress.report,
            "tool_no_final_answer",
            "model requested tools after the finish instruction",
        )
        return False
    if (
        exhausted
        or not made_progress
        or progress.tool_rounds >= tools.max_rounds
        or progress.tool_calls >= tools.max_calls
        or progress.provider_calls + 1 >= max_provider_calls
    ):
        progress.messages = (*progress.messages, *finish)
        progress.finish_only = True
    return True


async def _draft_round[Output](
    response: CompletionResponse,
    progress: _StageProgress[Output],
    feedback_limit: int,
    evaluate: Callable[[str], Awaitable[tuple[Output | None, StageReport]]],
    feedback: Callable[[tuple[Issue, ...]], str | tuple[Message, ...]],
) -> bool:
    """Record the evaluated answer before deciding whether to add correction messages."""
    raw = response.message.content or ""
    progress.turns.append(
        GenerationTurn(
            messages=progress.messages[:-1],
            raw_response=raw,
            usage=response.usage,
            report=_incomplete(
                None, "evaluation_incomplete", "response evaluation did not complete"
            ),
            assistant_message=response.message,
        )
    )
    progress.output, progress.report = await evaluate(raw)
    progress.turns[-1] = progress.turns[-1].model_copy(
        update={
            "report": StageReport(
                valid=progress.report.valid, issues=progress.report.issues
            ),
            "check_evidence": getattr(progress.report, "check_evidence", None),
        }
    )
    if progress.report.valid:
        return False
    if progress.finish_only or progress.feedback_attempts >= feedback_limit:
        return False
    progress.feedback_attempts += 1
    correction = feedback(progress.report.issues)
    progress.messages = (
        *progress.messages,
        *(
            correction
            if isinstance(correction, tuple)
            else (Message(role="user", content=correction),)
        ),
    )
    return True


async def run_stage[Output](
    prepared: StageCall,
    *,
    evaluate: Callable[[str], Awaitable[tuple[Output | None, StageReport]]],
    feedback: Callable[[tuple[Issue, ...]], str | tuple[Message, ...]],
    execution: ProviderExecution,
    tools: ToolRuntime | None = None,
    run_budget: RunBudget | None = None,
    finish: tuple[Message, ...] = (),
) -> StageExecution[Output]:
    """GTA owns transport; this loop owns bounded tools and draft feedback."""
    service = execution.service
    if service is None:
        raise IntegrityViolation("provider stage requires a completion service")
    if tools is not None and tools.context.enabled_tools and not finish:
        raise InvalidRequest(
            "This recipe needs tool-finish messages. Edit the recipe and save an upgraded revision before running.",
            code="recipe.finish_messages_required",
        )
    progress: _StageProgress[Output] = _StageProgress(prepared.messages)
    definitions: tuple[ToolDefinition, ...] = (
        tool_definitions(
            tools.context.enabled_tools,
            search_policy=tools.search_session.policy if tools.search_session else None,
        )
        if tools
        else ()
    )
    if prepared.selection.provider_session_retention is not None and not (
        definitions and tools is not None and tools.tool_mode == "emulated"
    ):
        progress.session_context = RetainedSessionContext(
            connection_id=prepared.selection.connection_id,
            scope=uuid4().hex,
        )
    max_provider_calls = prepared.run_limits.max_provider_calls_per_stage
    try:
        while progress.provider_calls < max_provider_calls:
            response = await _complete_with_session_replay(
                prepared,
                progress,
                definitions,
                service,
                tools,
                run_budget,
                execution.before_sensitive_use,
            )
            if response is None:
                break
            if response.message.tool_calls:
                if not await _tool_round(
                    response,
                    progress,
                    tools,
                    definitions,
                    max_provider_calls,
                    finish,
                    execution.before_sensitive_use,
                ):
                    break
            elif not await _draft_round(
                response,
                progress,
                prepared.run_limits.feedback_limit,
                evaluate,
                feedback,
            ):
                break
    except Exception as error:
        if not progress.usage_by_call:
            raise
        progress.report = _incomplete(
            progress.report,
            "stage_interrupted",
            "stage processing interrupted after a provider response",
        )
        raise StageInterrupted(progress.build_execution(), error) from error
    if progress.report is None:
        progress.report = _incomplete(
            None, "provider_call_limit", "stage ended before a draft response"
        )
    elif (
        progress.provider_calls >= max_provider_calls
        and not progress.report.valid
        and not progress.finish_only
    ):
        progress.report = _incomplete(
            progress.report, "provider_call_limit", "stage provider-call limit reached"
        )
    return progress.build_execution()
