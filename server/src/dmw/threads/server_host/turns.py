"""One agent turn on a server key (PR-1, PR-4, PR-5, PR-7).

The turn is admitted and its calls reserved before any provider contact; a refused turn
is rejected, not retried. GTA's `completion.tool_loop` then runs the model with DMW's MCP
tools under the turn's Thread-scoped token. Its text and tool calls stream as progress;
its new messages extend the agent session's history, which lives here in memory as it
does on a connector (sessions are caches, T-5).

The user who caused the turn pays (`payer_candidates`): their own grant, the host's where
the key and the Thread allow it, or the pool; the first with budget left is charged what
GTA reported, unknown token counts at the configured estimate, never 0. Every usage record
names the payer.
"""

from __future__ import annotations

import asyncio
import hashlib
import uuid
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final, Protocol, final

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads.connector_hub.protocol.capabilities import ApiKind
from dmw.threads.connector_hub.protocol.codec import problem_about_message, turn_input_digest
from dmw.threads.connector_hub.protocol.turns import (
    AgentRan,
    AgentSessionMode,
    ApiKeyRoute,
    InputPurpose,
    MessageDeltaEvent,
    ProgressEvent,
    ProviderContact,
    RouteKind,
    SessionUse,
    StopReason,
    ToolCallEvent,
    ToolCallStatus,
    ToolKind,
    TurnFinished,
    TurnOutcome,
    TurnUsage,
    UsagePayer,
    UsageRecord,
    UsageSource,
    UsageTotals,
)
from dmw.threads.connector_hub.protocol.values import format_timestamp
from dmw.threads.server_host.grants import (
    GrantTerms,
    Refusal,
    TurnParties,
    budget_period,
    charged_tokens,
    payer_candidates,
)
from dmw.threads.server_host.gta_client import GtaCallError
from dmw.threads.server_host.report import GTA_PROVIDERS, route_host
from dmw.threads.server_host.vault import server_key_associated_data

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable
    from datetime import datetime

    from pydantic import JsonValue

    from dmw.threads.connector_hub.protocol.turns import TurnStart
    from dmw.threads.server_host.gta_client import GtaGateway
    from dmw.threads.server_host.records import (
        GrantRecords,
        ServerKeyRecords,
        StoredGrant,
        StoredServerKey,
    )
    from dmw.threads.server_host.vault import KeyVault

STOP_REASONS: Final = {
    "end_turn": StopReason.END_TURN,
    "max_tokens": StopReason.MAX_TOKENS,
    "max_tool_rounds": StopReason.MAX_TURN_REQUESTS,
}
PROVIDER_PROBLEMS: Final = {
    "rate_limited": ErrorCode.PROVIDER_RATE_LIMITED,
    "insufficient_credits": ErrorCode.PROVIDER_INSUFFICIENT_CREDITS,
    "authentication": ErrorCode.PROVIDER_AUTHENTICATION_FAILED,
    "context_too_long": ErrorCode.CONTEXT_LIMIT_EXCEEDED,
}
"""GTA's codes and the problems they become; anything else is `provider_request_failed`."""


class TurnChannel(Protocol):
    """How a turn speaks to the hub: one connector message at a time."""

    async def send(self, message_type: str, payload: dict[str, JsonValue]) -> None: ...


@dataclass(slots=True)
class ServerSession:
    """An agent session on a server key: the history GTA's loop continues."""

    route_id: str
    mcp_token: str
    history: list[JsonValue] = field(default_factory=list)


@dataclass(frozen=True, slots=True, kw_only=True)
class TurnPolicy:
    mcp_url: str | None
    """The MCP endpoint as GTA reaches it; `None`: the URL the turn carries."""
    unknown_usage_tokens_per_call: int


@final
class ServerTurnRunner:
    __slots__ = (
        "_gateway",
        "_grants",
        "_keys",
        "_now",
        "_parties",
        "_policy",
        "_sessions",
        "_vault",
    )

    def __init__(  # noqa: PLR0913 - collaborators by keyword
        self,
        *,
        gateway: GtaGateway,
        vault: KeyVault,
        keys: ServerKeyRecords,
        grants: GrantRecords,
        parties: Callable[[TurnStart], Awaitable[TurnParties]],
        policy: TurnPolicy,
        now: Callable[[], datetime],
    ) -> None:
        self._gateway = gateway
        self._vault = vault
        self._keys = keys
        self._grants = grants
        self._parties = parties
        self._policy = policy
        self._now = now
        self._sessions: dict[str, ServerSession] = {}

    @property
    def live_sessions(self) -> list[str]:
        return list(self._sessions)

    def close_session(self, session_key: str) -> None:
        self._sessions.pop(session_key, None)

    async def run(self, turn: TurnStart, *, message_id: str, channel: TurnChannel) -> None:
        """Admit, run and report one turn; every outcome ends in exactly one
        `turn.rejected` or `turn.finished`."""
        admitted = await self._admit(turn)
        if isinstance(admitted, Refusal | DmwError):
            await channel.send(
                "turn.rejected",
                {
                    "turn_id": turn.turn_id,
                    "attempt": turn.attempt,
                    "retriable": False,
                    "problem": _problem(admitted, message_id),
                },
            )
            return
        key, payer = admitted
        reserved = turn.limits.maximum_tool_rounds + 1
        await channel.send("turn.accepted", {"turn_id": turn.turn_id, "attempt": turn.attempt})
        started_at = self._now()
        execution = _Execution(
            turn=turn,
            channel=channel,
            provider=route_host(ApiKind(key.api), key.base_url),
            payer=payer,
        )
        try:
            await self._execute(turn, key, execution)
        except asyncio.CancelledError:
            execution.outcome = TurnOutcome.CANCELLED
        finally:
            await self._grants.settle(
                uuid.UUID(payer.grant_id),
                reserved_calls=reserved,
                calls=len(execution.usage),
                tokens=charged_tokens(
                    [(usage.input_tokens, usage.output_tokens) for usage in execution.usage],
                    self._policy.unknown_usage_tokens_per_call,
                ),
            )
        await channel.send(
            "turn.finished",
            execution.finished(key.route_id, message_id, started_at, self._now()).model_dump(
                mode="json", by_alias=True
            ),
        )

    async def _admit(
        self, turn: TurnStart
    ) -> tuple[StoredServerKey, UsagePayer] | Refusal | DmwError:
        """The key the turn runs on and who pays, with the calls reserved on the paying
        grant; or why the turn may not start."""
        if turn_input_digest(turn.input) != turn.input_digest:
            return DmwError(ErrorCode.TURN_INPUT_DIGEST_MISMATCH, "The turn's input changed.")
        if not isinstance(turn.route, ApiKeyRoute):
            return DmwError(ErrorCode.AGENT_UNAVAILABLE, "The DMW server runs no agents.")
        key = await self._keys.active_by_route(turn.route.route_id)
        if key is None:
            return Refusal.KEY_REVOKED
        parties = await self._parties(turn)
        now = self._now()
        candidates = payer_candidates(
            parties,
            key.terms(),
            now,
            own=await self._grant_of(parties.causer),
            host=await self._grant_of(parties.host),
            pool=_with_terms(await self._grants.open_pool()),
        )
        if isinstance(candidates, Refusal):
            return candidates
        calls = turn.limits.maximum_tool_rounds + 1
        for kind, grant in candidates:
            if await self._grants.reserve(grant, budget_period(grant.kind, now), calls):
                payer = UsagePayer(
                    kind=kind,
                    user_id=str(grant.user_id) if grant.user_id is not None else None,
                    grant_id=str(grant.grant_id),
                )
                return key, payer
        return Refusal.BUDGET_EXHAUSTED

    async def _grant_of(self, user_id: str) -> tuple[StoredGrant, GrantTerms] | None:
        return _with_terms(await self._grants.open_of_user(uuid.UUID(user_id)))

    async def _execute(self, turn: TurnStart, key: StoredServerKey, run: _Execution) -> None:
        session = self._session_of(turn, key.route_id)
        if session is None:
            run.fail(DmwError(ErrorCode.AGENT_SESSION_UNAVAILABLE, "The session ended."))
            return
        if turn.agent_session.mode is AgentSessionMode.ISOLATED:
            self._sessions.pop(turn.agent_session.key, None)
        messages: list[JsonValue] = [*session.history, *_turn_messages(turn)]
        assert isinstance(turn.route, ApiKeyRoute)  # noqa: S101 - admitted above
        request: dict[str, JsonValue] = {
            "provider": GTA_PROVIDERS[ApiKind(key.api)],
            "model": turn.route.model_id,
            "messages": messages,
            "prompt_cache_key": _prompt_cache_key(turn.thread_id),
        }
        mcp_url = self._policy.mcp_url or (turn.mcp.url if turn.mcp is not None else "")
        if key.sealed is None:
            run.fail(DmwError(ErrorCode.AGENT_UNAVAILABLE, "The server key was revoked."))
            return
        credentials: dict[str, JsonValue] = {
            "api_key": self._vault.open(
                key.sealed.sealed(), server_key_associated_data(str(key.key_id))
            )
        }
        run.provider_contact = ProviderContact.POSSIBLE
        try:
            result = await self._gateway.call(
                "completion.tool_loop",
                {
                    "route_id": key.route_id,
                    "request": request,
                    "mcp": {"url": mcp_url, "token": session.mcp_token},
                    "allowed_tools": list(turn.tools.dmw),
                    "maximum_tool_rounds": turn.limits.maximum_tool_rounds,
                    "credentials": credentials,
                },
                on_notification=run.on_notification,
                timeout_seconds=turn.limits.timeout_seconds,
            )
        except TimeoutError:
            run.fail(DmwError(ErrorCode.TURN_TIMED_OUT, "The turn ran past its time limit."))
            return
        except GtaCallError as error:
            run.record_usage(error.data.get("loop_usage"))
            if error.gta_code == "cancelled":
                run.outcome = TurnOutcome.CANCELLED
                return
            code = PROVIDER_PROBLEMS.get(error.gta_code, ErrorCode.PROVIDER_REQUEST_FAILED)
            run.fail(
                DmwError(
                    code,
                    f"The provider call failed ({error.gta_code}).",
                    details={"gta_code": error.gta_code},
                )
            )
            return
        finally:
            credentials.clear()
        run.record_usage(result.get("usage"))
        new_messages = result.get("messages")
        new = (
            [message for message in new_messages if isinstance(message, dict)]
            if isinstance(new_messages, list)
            else []
        )
        if turn.agent_session.mode is not AgentSessionMode.ISOLATED:
            session.history[:] = [*messages, *new]
        run.complete(new, STOP_REASONS.get(str(result.get("stop_reason")), StopReason.END_TURN))

    def _session_of(self, turn: TurnStart, route_id: str) -> ServerSession | None:
        if turn.agent_session.mode is AgentSessionMode.CONTINUE:
            return self._sessions.get(turn.agent_session.key)
        if turn.mcp is None:
            return None
        session = ServerSession(route_id=route_id, mcp_token=turn.mcp.token)
        self._sessions[turn.agent_session.key] = session
        return session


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
        mode = self.turn.agent_session.mode
        return TurnFinished(
            turn_id=self.turn.turn_id,
            attempt=self.turn.attempt,
            outcome=self.outcome,
            stop_reason=self.stop_reason,
            agent_messages=self.agent_messages,
            local_tool_calls=[],
            usage=TurnUsage(records=self.usage, total=_totals(self.usage)),
            agent=AgentRan(name=route_id, version=None, model_id=self.turn.route.model_id),
            session_use=SessionUse.CONTINUED
            if mode is AgentSessionMode.CONTINUE
            else SessionUse(mode.value),
            agent_compacted_context=False,
            provider_contact=self.provider_contact,
            problem=problem_about_message(self.problem, message_id=message_id)
            if self.outcome is TurnOutcome.FAILED and self.problem is not None
            else None,
            started_at=format_timestamp(started_at),
            finished_at=format_timestamp(finished_at),
        )


def _with_terms(grant: StoredGrant | None) -> tuple[StoredGrant, GrantTerms] | None:
    return (grant, grant.terms()) if grant is not None else None


def _problem(refusal: Refusal | DmwError, message_id: str) -> dict[str, JsonValue]:
    if isinstance(refusal, DmwError):
        error = refusal
    elif refusal is Refusal.BUDGET_EXHAUSTED:
        error = DmwError(
            ErrorCode.RATE_LIMITED,
            "Your budget for the DMW server's keys is used up for now.",
            details={"reason": "server_budget_exhausted"},
        )
    elif refusal is Refusal.NO_PAYER:
        error = DmwError(
            ErrorCode.PERMISSION_DENIED,
            "Nobody may pay for this turn on the DMW server's key: whoever caused it has no "
            "key-use grant for it, no pool covers it, and the host does not pay for others "
            "here. An administrator can grant key use; or use your own connector.",
            details={"reason": refusal.value},
        )
    else:
        error = DmwError(
            ErrorCode.PERMISSION_DENIED,
            "You may not use this server key now.",
            details={"reason": refusal.value},
        )
    return problem_about_message(error, message_id=message_id).model_dump(
        mode="json", by_alias=True
    )


def _turn_messages(turn: TurnStart) -> list[dict[str, JsonValue]]:
    """`agent_instructions` is the system message of a new session; the other blocks form
    one user message (CN-6)."""
    new_session = turn.agent_session.mode is not AgentSessionMode.CONTINUE
    instructions = [b.text for b in turn.input if b.purpose is InputPurpose.AGENT_INSTRUCTIONS]
    others = [
        block.text
        for block in turn.input
        if not (new_session and block.purpose is InputPurpose.AGENT_INSTRUCTIONS)
    ]
    messages: list[dict[str, JsonValue]] = []
    if new_session and instructions:
        messages.append({"role": "system", "content": "\n\n".join(instructions)})
    if others:
        messages.append({"role": "user", "content": "\n\n".join(others)})
    return messages


def _prompt_cache_key(thread_id: str) -> str:
    """Opaque and the same for every request of one Thread, as the connector makes it."""
    digest = hashlib.sha256(f"dmw-thread:{thread_id}".encode()).hexdigest()[:32]
    return f"dmw-{digest}"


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


def _totals(records: list[UsageRecord]) -> UsageTotals:
    def total(name: str) -> int | None:
        values = [getattr(record, name) for record in records]
        return sum(values) if values and all(value is not None for value in values) else None

    return UsageTotals(
        input_tokens=total("input_tokens"),
        output_tokens=total("output_tokens"),
        cached_input_tokens=total("cached_input_tokens"),
        reasoning_tokens=total("reasoning_tokens"),
        cost=None,
        cache_write_input_tokens=total("cache_write_input_tokens"),
    )
