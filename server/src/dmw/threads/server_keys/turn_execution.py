"""What one server-key turn produced: progress events, usage records and its outcome."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Protocol

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.threads.protocol.codec import problem_about_message
from dmw.threads.protocol.progress import (
    MessageDeltaEvent,
    ProgressEvent,
    ToolCallEvent,
    ToolCallStatus,
    ToolKind,
)
from dmw.threads.protocol.turns import (
    AgentRan,
    AgentSessionMode,
    ApiKeyRoute,
    ProviderContact,
    RouteKind,
    SessionUse,
    StopReason,
    TurnFinished,
    TurnOutcome,
    TurnUsage,
    UsageCost,
    UsagePayer,
    UsageRecord,
    UsageSource,
    UsageTotals,
)
from dmw.threads.protocol.values import format_timestamp

if TYPE_CHECKING:
    from datetime import datetime

    from pydantic import JsonValue

    from dmw.threads.protocol.turns import TurnStart


class TurnChannel(Protocol):
    """How a turn speaks to the hub: one connector message at a time; an answer to the
    turn's `turn.start` names it (`in_reply_to`), as a connector's does."""

    async def send(
        self, message_type: str, payload: dict[str, JsonValue], *, in_reply_to: str | None = None
    ) -> None: ...


@dataclass(slots=True)
class _Execution:
    """What one turn produced so far: messages, usage, progress and its outcome."""

    turn: TurnStart
    channel: TurnChannel
    provider: str
    """The API host, as usage records name it."""
    payer: UsagePayer
    outcome: TurnOutcome = TurnOutcome.FAILED
    stop_reason: StopReason | None = None
    problem: DmwError | None = None
    provider_contact: ProviderContact = ProviderContact.NONE
    agent_messages: list[str] = field(default_factory=list)
    usage: list[UsageRecord] = field(default_factory=list)
    _sequence: int = 0
    _message_index: int = 0
    _after_tool: bool = False
    _pending: set[asyncio.Task[None]] = field(default_factory=set)

    def on_notification(self, method: str, params: dict[str, JsonValue]) -> None:
        event = _progress_event(method, params, self._message_index)
        if event is None:
            return
        if isinstance(event, MessageDeltaEvent) and self._after_tool:
            self._message_index += 1
            event = event.model_copy(update={"message_index": self._message_index})
        self._after_tool = isinstance(event, ToolCallEvent)
        self._sequence += 1
        task = asyncio.ensure_future(
            self.channel.send(
                "turn.progress",
                {
                    "turn_id": self.turn.turn_id,
                    "progress_sequence": self._sequence,
                    "events": [event.model_dump(mode="json")],
                },
            )
        )
        self._pending.add(task)
        task.add_done_callback(self._pending.discard)

    def record_usage(self, reported: JsonValue) -> None:
        if not isinstance(reported, list):
            return
        assert isinstance(self.turn.route, ApiKeyRoute)  # noqa: S101 - admitted
        for usage in reported:
            counts = usage if isinstance(usage, dict) else {}
            self.usage.append(
                UsageRecord(
                    route_kind=RouteKind.API_KEY,
                    agent_name=None,
                    agent_version=None,
                    provider=self.provider,
                    model_id=self.turn.route.model_id,
                    input_tokens=_count(counts, "input_tokens"),
                    output_tokens=_count(counts, "output_tokens"),
                    cached_input_tokens=_count(counts, "cached_input_tokens"),
                    reasoning_tokens=_count(counts, "reasoning_tokens"),
                    cache_write_input_tokens=_count(counts, "cache_write_input_tokens"),
                    cost=None,
                    source=UsageSource.PROVIDER_REPORTED,
                    payer=self.payer,
                )
            )
        if self.usage:
            self.provider_contact = ProviderContact.CONFIRMED

    def sent(self) -> None:
        """The request reached GTA: the provider may be reached, and may charge (T-11)."""
        self.provider_contact = ProviderContact.POSSIBLE

    def fail(self, error: DmwError) -> None:
        self.outcome, self.problem = TurnOutcome.FAILED, error

    def complete(self, messages: list[dict[str, JsonValue]], stop_reason: StopReason) -> None:
        self.outcome, self.stop_reason = TurnOutcome.COMPLETED, stop_reason
        self.agent_messages = [
            str(message["content"])
            for message in messages
            if message.get("role") == "assistant" and message.get("content")
        ]

    def finished(
        self, route_id: str, message_id: str, started_at: datetime, finished_at: datetime
    ) -> TurnFinished:
        assert isinstance(self.turn.route, ApiKeyRoute)  # noqa: S101 - admitted
        if self.outcome is TurnOutcome.FAILED and self.problem is None:
            self.problem = DmwError(ErrorCode.AGENT_FAILED, "The turn ended without a result.")
        return TurnFinished(
            turn_id=self.turn.turn_id,
            attempt=self.turn.attempt,
            outcome=self.outcome,
            stop_reason=self.stop_reason,
            agent_messages=self.agent_messages,
            local_tool_calls=[],
            usage=TurnUsage(records=self.usage, total=usage_totals(self.usage)),
            agent=AgentRan(name=route_id, version=None, model_id=self.turn.route.model_id),
            session_use=_session_use(self.turn),
            agent_compacted_context=False,
            provider_contact=self.provider_contact,
            problem=problem_about_message(self.problem, message_id=message_id)
            if self.outcome is TurnOutcome.FAILED and self.problem is not None
            else None,
            started_at=format_timestamp(started_at),
            finished_at=format_timestamp(finished_at),
        )


def cancelled_while_admitted(turn: TurnStart, route: ApiKeyRoute, at: datetime) -> TurnFinished:
    """The result of a turn cancelled before it was accepted: it ran nothing and reached no
    provider, so it reports no usage (connector.md CN-11)."""
    return TurnFinished(
        turn_id=turn.turn_id,
        attempt=turn.attempt,
        outcome=TurnOutcome.CANCELLED,
        stop_reason=None,
        agent_messages=[],
        local_tool_calls=[],
        usage=TurnUsage(records=[], total=usage_totals([])),
        agent=AgentRan(name=route.route_id, version=None, model_id=route.model_id),
        session_use=_session_use(turn),
        agent_compacted_context=False,
        provider_contact=ProviderContact.NONE,
        problem=None,
        started_at=format_timestamp(at),
        finished_at=format_timestamp(at),
    )


def _session_use(turn: TurnStart) -> SessionUse:
    mode = turn.agent_session.mode
    return SessionUse.CONTINUED if mode is AgentSessionMode.CONTINUE else SessionUse(mode.value)


def _progress_event(
    method: str, params: dict[str, JsonValue], message_index: int
) -> ProgressEvent | None:
    if method == "completion.tool_result":
        return ToolCallEvent(
            kind="tool_call",
            tool_call_id=str(params.get("tool_call_id")),
            title=str(params.get("name")),
            tool_kind=ToolKind.OTHER,
            status=ToolCallStatus.FAILED if params.get("is_error") else ToolCallStatus.COMPLETED,
        )
    event = params.get("event")
    if method != "completion.event" or not isinstance(event, dict):
        return None
    if event.get("type") == "text_delta" and isinstance(event.get("text"), str):
        return MessageDeltaEvent(
            kind="message_delta", message_index=message_index, text=str(event["text"])
        )
    call = event.get("call")
    if event.get("type") == "tool_call" and isinstance(call, dict):
        return ToolCallEvent(
            kind="tool_call",
            tool_call_id=str(call.get("id")),
            title=str(call.get("name")),
            tool_kind=ToolKind.OTHER,
            status=ToolCallStatus.IN_PROGRESS,
        )
    return None


def _count(counts: dict[str, JsonValue], name: str) -> int | None:
    value = counts.get(name)
    return value if isinstance(value, int) and value >= 0 else None


def usage_totals(records: list[UsageRecord]) -> UsageTotals:
    """A total only when every record knows the value: unknown usage is never 0 (Q-50,
    threads.md T-12), so one unknown record makes the total unknown; the records keep what
    they know. A cost only when every record has one, in one currency. The rule is module C's;
    `schema/usage-totals/golden.json` pins it for this adapter and the connector's."""

    def total(name: str) -> int | None:
        values = [getattr(record, name) for record in records]
        return sum(values) if values and all(value is not None for value in values) else None

    costs = [record.cost for record in records]
    known = [cost for cost in costs if cost is not None]
    one_currency = (
        bool(known) and len(known) == len(costs) and len({c.currency for c in known}) == 1
    )
    return UsageTotals(
        input_tokens=total("input_tokens"),
        output_tokens=total("output_tokens"),
        cached_input_tokens=total("cached_input_tokens"),
        reasoning_tokens=total("reasoning_tokens"),
        cost=(
            UsageCost(amount=sum(cost.amount for cost in known), currency=known[0].currency)
            if one_currency
            else None
        ),
        cache_write_input_tokens=total("cache_write_input_tokens"),
    )
