"""One bounded provider, request-tool and validation loop for installed stages."""

from __future__ import annotations

import json
import asyncio
import math
from time import monotonic
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field, replace
from typing import Generic, Literal, Protocol, TypeVar

from gta.completion import (
    CompletionRequest, CompletionService, Credentials, Message, ToolCall,
    ToolDefinition, Usage, estimate_tokens,
)
from gta.completion.errors import RateLimitedError

from .context import (
    AnnotationIssue, CompletionSelection, GenerationTurn, ValidationReport,
)
from .request_tools import (
    MAX_TOOL_REPLY_BYTES, RequestToolContext, ToolContextError, ToolInputError, execute_request_tool,
    tool_definitions,
)
from .search import (
    SearchReceipt, SearchSession, search_arguments,
)

Output = TypeVar("Output")


class StageCall(Protocol):
    @property
    def selection(self) -> CompletionSelection: ...

    @property
    def messages(self) -> tuple[Message, ...]: ...

    @property
    def feedback_limit(self) -> int: ...

    @property
    def max_output_tokens(self) -> int | None: ...

    @property
    def request_token_budget(self) -> int | None: ...

    @property
    def temperature(self) -> float | None: ...


def estimated_request_tokens(
    messages: tuple[Message, ...], definitions: tuple[ToolDefinition, ...] = (),
) -> int:
    """Estimate the same initial prompt and tool definition envelope used by run_stage."""
    definitions_message = (
        Message(role="system", content=json.dumps(
            [definition.to_dict() for definition in definitions],
            ensure_ascii=False, sort_keys=True,
        )) if definitions else None
    )
    budget_messages = (*messages, definitions_message) if definitions_message else messages
    return estimate_tokens(budget_messages).tokens


def reserved_request_tokens(
    messages: tuple[Message, ...], definitions: tuple[ToolDefinition, ...],
    max_output_tokens: int | None,
) -> int:
    """One provider reservation, shared by live execution and checkpoint audit."""
    return estimated_request_tokens(messages, definitions) + (max_output_tokens or 0)


@dataclass
class RunBudget:
    """One in-memory aggregate estimate across sequential stages, not a bill."""

    max_calls: int
    max_estimated_tokens: int
    deadline_seconds: float | None = None
    calls_used: int = field(default=0, init=False)
    estimated_tokens_used: int = field(default=0, init=False)
    _started_at: float = field(default_factory=monotonic, init=False, repr=False)

    def __post_init__(self) -> None:
        if (type(self.max_calls) is not int or not 1 <= self.max_calls <= 128
                or type(self.max_estimated_tokens) is not int
                or not 1 <= self.max_estimated_tokens <= 10_000_000):
            raise ValueError("run call/token limits must be positive bounded integers")
        if self.deadline_seconds is not None and (
            isinstance(self.deadline_seconds, bool)
            or not isinstance(self.deadline_seconds, (int, float))
            or not math.isfinite(self.deadline_seconds)
            or not 0 < self.deadline_seconds <= 86_400
        ):
            raise ValueError("run deadline must be finite and between 0 and one day")

    def remaining_seconds(self) -> float | None:
        if self.deadline_seconds is None:
            return None
        return self.deadline_seconds - (monotonic() - self._started_at)

    def reserve(self, estimated_tokens: int) -> bool:
        """Charge before sending; an ambiguous provider outcome is never retried here."""
        if (self.calls_used >= self.max_calls
                or self.estimated_tokens_used + estimated_tokens > self.max_estimated_tokens):
            return False
        self.calls_used += 1
        self.estimated_tokens_used += estimated_tokens
        return True

    def restore_usage(self, calls_used: int, estimated_tokens_used: int) -> None:
        """Resume aggregate usage only within this frozen run's configured limits."""
        if self.calls_used or self.estimated_tokens_used:
            raise ValueError("run budget usage is already active")
        if (type(calls_used) is not int or not 0 <= calls_used <= self.max_calls
                or type(estimated_tokens_used) is not int
                or not 0 <= estimated_tokens_used <= self.max_estimated_tokens):
            raise ValueError("checkpoint budget exceeds frozen run limits")
        self.calls_used = calls_used
        self.estimated_tokens_used = estimated_tokens_used


@dataclass(frozen=True)
class ToolRuntime:
    context: RequestToolContext
    search_session: SearchSession | None = None
    corpus_search: Callable[[str, int], Awaitable[SearchReceipt]] | None = None
    max_rounds: int = 4
    max_calls: int = 12
    max_provider_calls: int = 12
    tool_mode: Literal["native", "emulated"] = "native"

    def __post_init__(self) -> None:
        if not (type(self.max_rounds) is int and 1 <= self.max_rounds <= 8
                and type(self.max_calls) is int and 1 <= self.max_calls <= 32
                and type(self.max_provider_calls) is int
                and 1 <= self.max_provider_calls <= 32):
            raise ValueError("request tool/provider limits must be positive and bounded")
        if self.context.enabled_tools and self.max_provider_calls < 2:
            raise ValueError("request tools need a provider call reserved for the final answer")
        if self.tool_mode not in {"native", "emulated"}:
            raise ValueError("unsupported request tool mode")
        if "corpus_search" in self.context.enabled_tools and (
            self.search_session is None or self.corpus_search is None
        ):
            raise ValueError("corpus search needs a scoped server adapter and session")


@dataclass(frozen=True)
class StageExecution(Generic[Output]):
    output: Output | None
    report: ValidationReport
    turns: tuple[GenerationTurn, ...]
    transcript: tuple[Message, ...] = ()
    usage_by_call: tuple[Usage, ...] = ()


def _incomplete(report: ValidationReport | None, code: str, message: str) -> ValidationReport:
    issue = AnnotationIssue(code=code, location="request", message=message)
    return ValidationReport(valid=False, issues=(*(report.issues if report else ()), issue))


async def _execute_tool_call(call: ToolCall, tools: ToolRuntime) -> dict[str, object]:
    """Run one frozen lookup or the one injected scoped search adapter."""
    if call.name == "corpus_search":
        if (call.name not in tools.context.enabled_tools
                or tools.search_session is None or tools.corpus_search is None):
            raise ToolInputError("corpus search is unavailable in this stage")
        try:
            query, limit = search_arguments(call.arguments, tools.search_session.policy)
        except ValueError as error:
            raise ToolInputError(str(error)) from error
        receipt = tools.search_session.bound(await tools.corpus_search(query, limit))
        tools.search_session.accept(receipt, query=query, limit=limit)
        return receipt.model_dump(mode="json")
    context = (replace(tools.context, sources=tools.search_session.sources)
               if tools.search_session is not None else tools.context)
    return execute_request_tool(call.name, call.arguments, context)


async def _tool_answers(
    calls: tuple[ToolCall, ...], tools: ToolRuntime,
    seen: set[str], *, exhausted: bool,
    before_sensitive_use: Callable[[], Awaitable[None]] | None = None,
) -> tuple[tuple[Message, ...], bool]:
    """Answer every call with its ID; a new input error permits one correction."""
    replies: list[Message] = []
    progress = False
    for call in calls:
        if exhausted:
            result: dict[str, object] = {
                "error": "tool_limit_reached", "message": "Finish with current context.",
            }
        else:
            if before_sensitive_use is not None:
                await before_sensitive_use()
            try:
                result = await _execute_tool_call(call, tools)
            except ToolInputError as error:
                result = {"error": "invalid_tool_input", "message": str(error)}
        body = json.dumps(result, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        if len(body.encode("utf-8")) > MAX_TOOL_REPLY_BYTES:
            raise ToolContextError("request tool result exceeds the bounded response size")
        identity = json.dumps([call.name, body], ensure_ascii=False, sort_keys=True)
        if not exhausted and identity not in seen:
            progress = True
        seen.add(identity)
        replies.append(Message(role="tool", tool_call_id=call.id, content=body))
    return tuple(replies), progress


async def run_stage(
    prepared: StageCall,
    *,
    evaluate: Callable[[str], Awaitable[tuple[Output | None, ValidationReport]]],
    feedback: Callable[[tuple[AnnotationIssue, ...]], str],
    service: CompletionService,
    credentials: Credentials | None = None,
    tools: ToolRuntime | None = None,
    run_budget: RunBudget | None = None,
    before_sensitive_use: Callable[[], Awaitable[None]] | None = None,
) -> StageExecution[Output]:
    """GTA owns transport; this loop owns bounded tools and draft feedback."""
    messages = prepared.messages
    if type(prepared.feedback_limit) is not int or not 0 <= prepared.feedback_limit <= 8:
        raise ValueError("stage feedback limit must be between 0 and 8")
    turns: list[GenerationTurn] = []
    usage_by_call: list[Usage] = []
    output: Output | None = None
    report: ValidationReport | None = None
    definitions: tuple[ToolDefinition, ...] = (
        tool_definitions(
            tools.context.enabled_tools,
            search_policy=tools.search_session.policy if tools.search_session else None,
        ) if tools else ()
    )
    feedback_attempts = 0
    provider_calls = 0
    tool_rounds = 0
    tool_calls = 0
    seen_results: set[str] = set()
    seen_call_ids: set[str] = set()
    finish_only = False
    max_provider_calls = tools.max_provider_calls if tools else prepared.feedback_limit + 1

    while provider_calls < max_provider_calls:
        estimated = reserved_request_tokens(
            messages, definitions, prepared.max_output_tokens,
        )
        if (prepared.request_token_budget is not None
                and estimated > prepared.request_token_budget):
            if report is None and not provider_calls:
                raise ValueError("prepared request exceeds estimated token budget before its first call")
            report = _incomplete(report, "feedback_budget_exceeded",
                                 "estimated next request exceeds token budget; estimate is not provider-reported")
            break
        remaining = run_budget.remaining_seconds() if run_budget else None
        if remaining is not None and remaining <= 0:
            report = _incomplete(report, "run_deadline_exceeded",
                                 "run deadline reached before another provider call")
            break
        if (prepared.selection.connection_mode == "local"
                and prepared.selection.provider == "anthropic"
                and prepared.temperature is not None):
            raise ValueError("local Anthropic execution does not support temperature")
        if before_sensitive_use is not None:
            await before_sensitive_use()
        if run_budget and not run_budget.reserve(estimated):
            report = _incomplete(report, "run_budget_exceeded",
                                 "run estimated token or provider-call budget reached")
            break
        request = CompletionRequest(
            provider=prepared.selection.provider,
            model=prepared.selection.model,
            messages=messages,
            connection_mode=(
                "mock" if prepared.selection.provider == "test"
                else prepared.selection.connection_mode
            ),
            tools=definitions, tool_mode=tools.tool_mode if tools else "native",
            max_output_tokens=prepared.max_output_tokens,
            temperature=prepared.temperature,
        )
        try:
            response = await (asyncio.wait_for(
                service.complete(request, credentials=credentials), timeout=remaining,
            ) if remaining is not None else service.complete(
                request, credentials=credentials,
            ))
        except asyncio.TimeoutError:
            report = _incomplete(report, "run_deadline_exceeded",
                                 "run deadline reached during a provider call; outcome may be unknown")
            break
        except RateLimitedError:
            if not usage_by_call:
                raise
            report = _incomplete(report, "rate_limited",
                                 "provider rate limit interrupted this stage after a response")
            break
        provider_calls += 1
        usage_by_call.append(response.usage)
        if response.message.tool_calls:
            if tools is None or not definitions:
                raise ValueError("provider requested tools when this stage has none")
            calls = response.message.tool_calls
            if len(calls) > tools.max_calls or any(
                len(call.id) > 120 or len(call.name) > 120
                or len(json.dumps(call.arguments, ensure_ascii=False)) > 4096
                for call in calls
            ):
                raise ValueError("provider returned oversized tool call metadata")
            call_ids = {call.id for call in calls}
            if len(call_ids) != len(calls) or call_ids & seen_call_ids:
                raise ValueError("provider returned a repeated tool call ID")
            seen_call_ids.update(call_ids)
            exhausted = (finish_only or tool_rounds >= tools.max_rounds
                         or tool_calls + len(calls) > tools.max_calls)
            answers, progress = await _tool_answers(
                calls, tools, seen_results, exhausted=exhausted,
                before_sensitive_use=before_sensitive_use,
            )
            messages = (*messages, response.message, *answers)
            tool_rounds += 1
            tool_calls += len(calls)
            if finish_only:
                report = _incomplete(report, "tool_no_final_answer",
                                     "model requested tools after the finish instruction")
                break
            if (exhausted or not progress or tool_rounds >= tools.max_rounds
                    or tool_calls >= tools.max_calls
                    or provider_calls + 1 >= max_provider_calls):
                messages = (*messages, Message(
                    role="user", content="No further tool requests. Finish now with the available evidence; report gaps explicitly.",
                ))
                finish_only = True
            continue
        raw = response.message.content or ""
        output, report = await evaluate(raw)
        turns.append(GenerationTurn(
            messages=messages, raw_response=raw, usage=response.usage,
            report=report, assistant_message=response.message,
        ))
        messages = (*messages, response.message)
        if report.valid:
            break
        if finish_only or feedback_attempts >= prepared.feedback_limit:
            break
        feedback_attempts += 1
        messages = (*messages, Message(role="user", content=feedback(report.issues)))
    if report is None:
        report = _incomplete(None, "provider_call_limit",
                             "stage ended before a draft response")
    elif (tools is not None and provider_calls >= max_provider_calls
          and not report.valid and not finish_only):
        report = _incomplete(report, "provider_call_limit", "stage provider-call limit reached")
    return StageExecution(output, report, tuple(turns), messages, tuple(usage_by_call))
