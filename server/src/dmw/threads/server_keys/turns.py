"""One agent turn on a server key (PR-1, PR-4, PR-5, PR-7).

The turn is admitted and its calls reserved before any provider contact; a refused turn
is rejected, not retried. GTA's `completion.tool_loop` then runs the model with DMW's MCP
tools under the turn's Thread-scoped token. Its text and tool calls stream as progress;
its new messages extend the agent session's history, which lives here in memory as it
does on a connector (sessions are caches, T-5).

The user who caused the turn pays (MA-C4): the turn runs only if module A says they may use
the server's keys in the Thread's project, and it counts on the key's own budget, charged
what GTA reported, unknown token counts at the configured estimate, never 0; a turn that
may have reached the provider but reported nothing stays charged at its reservation, as
unknown (Q-50). Every usage record names the payer and the key.
"""

from __future__ import annotations

import asyncio
import hashlib
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final, final

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import UserId
from dmw.threads.protocol.capabilities import ApiKind
from dmw.threads.protocol.codec import problem_about_message, turn_input_digest
from dmw.threads.protocol.turns import (
    AgentSessionMode,
    ApiKeyRoute,
    InputPurpose,
    ProviderContact,
    StopReason,
    TurnOutcome,
    UsagePayer,
)
from dmw.threads.server_keys.budgets import Refusal, Reservation, budget_period, settled_usage
from dmw.threads.server_keys.gta_client import GtaCallError
from dmw.threads.server_keys.model import server_key_associated_data
from dmw.threads.server_keys.report import GTA_PROVIDERS, route_host
from dmw.threads.server_keys.turn_execution import (
    TurnChannel,
    _Execution,
    cancelled_while_admitted,
)

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Coroutine
    from datetime import datetime

    from pydantic import JsonValue

    from dmw.kernel.secret_vault import KeyVault
    from dmw.threads.protocol.turns import TurnStart, UsageRecord
    from dmw.threads.server_keys.gta_client import GtaGateway
    from dmw.threads.server_keys.model import ServerKey
    from dmw.threads.server_keys.parties import TurnParties
    from dmw.threads.server_keys.ports import ServerKeyRecords, ServerKeyUsers

_ADMISSION_READS: Final = 2
"""A key changed while a turn was admitted: it is read and checked once more."""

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
        "_keys",
        "_now",
        "_parties",
        "_policy",
        "_sessions",
        "_users",
        "_vault",
    )

    def __init__(  # noqa: PLR0913 - collaborators by keyword
        self,
        *,
        gateway: GtaGateway,
        vault: KeyVault,
        keys: ServerKeyRecords,
        users: ServerKeyUsers,
        parties: Callable[[TurnStart], Awaitable[TurnParties]],
        policy: TurnPolicy,
        now: Callable[[], datetime],
    ) -> None:
        self._gateway = gateway
        self._vault = vault
        self._keys = keys
        self._users = users
        self._parties = parties
        self._policy = policy
        self._now = now
        self._sessions: dict[str, ServerSession] = {}

    @property
    def live_sessions(self) -> list[str]:
        return list(self._sessions)

    def close_session(self, session_key: str) -> None:
        self._sessions.pop(session_key, None)

    async def run(
        self, turn: TurnStart, *, message_id: str, channel: TurnChannel, cancel: asyncio.Event
    ) -> None:
        """Admit, run and report one turn; every outcome ends in exactly one
        `turn.rejected` or `turn.finished`, a cancel's too. `cancel` (set by `turn.cancel`, or
        when the host goes offline) stops only the provider request (connector.md CN-11); the
        admission, the release or charge of the reservation and the result always finish.
        Cancelled during its admission, the turn finishes `cancelled` before any provider
        contact: a `cancelling` turn's record takes a result, not a rejection (threads.md, the
        turn record)."""
        route = _server_route(turn)
        if isinstance(route, DmwError):
            await _reject(turn, route, message_id, channel)
            return
        admitted = await self._admit(turn, route)
        if cancel.is_set():
            if not isinstance(admitted, Refusal):
                await self._settle(admitted[0], turn, [], ProviderContact.NONE)
            finished = cancelled_while_admitted(turn, route, self._now())
            await channel.send("turn.finished", finished.model_dump(mode="json", by_alias=True))
            return
        if isinstance(admitted, Refusal):
            await _reject(turn, admitted, message_id, channel)
            return
        key, payer = admitted
        await channel.send(
            "turn.accepted",
            {"turn_id": turn.turn_id, "attempt": turn.attempt},
            in_reply_to=message_id,
        )
        started_at = self._now()
        execution = _Execution(
            turn=turn,
            channel=channel,
            provider=route_host(ApiKind(key.api), key.base_url),
            payer=payer,
        )
        try:
            if await _stopped_by(cancel, self._execute(turn, key, execution)):
                execution.outcome = TurnOutcome.CANCELLED
        finally:
            await self._settle(key, turn, execution.usage, execution.provider_contact)
        await channel.send(
            "turn.finished",
            execution.finished(key.route_id, message_id, started_at, self._now()).model_dump(
                mode="json", by_alias=True
            ),
        )

    async def _admit(
        self, turn: TurnStart, route: ApiKeyRoute
    ) -> tuple[ServerKey, UsagePayer] | Refusal:
        """The key the turn runs on and who pays, with the calls reserved on the key; or why
        the turn may not start."""
        parties = await self._parties(turn)
        if not await self._users.may_use(UserId.parse(parties.causer), parties.project_id):
            return Refusal.NOT_A_KEY_USER
        reserved = await self._reserved_key(route.route_id, _reserved_calls(turn))
        if isinstance(reserved, Refusal):
            return reserved
        return reserved, UsagePayer(user_id=parties.causer, key_id=str(reserved.key_id))

    async def _settle(
        self, key: ServerKey, turn: TurnStart, usage: list[UsageRecord], contact: ProviderContact
    ) -> None:
        """Release the turn's reservation on `key` and charge what it used (Q-50)."""
        reserved = _reserved_calls(turn)
        settlement = settled_usage(
            [(record.input_tokens, record.output_tokens) for record in usage],
            contact=contact,
            reserved_calls=reserved,
            unknown_tokens_per_call=self._policy.unknown_usage_tokens_per_call,
        )
        await self._keys.settle(key.key_id, reserved_calls=reserved, settlement=settlement)

    async def _reserved_key(self, route_id: str, calls: int) -> ServerKey | Refusal:
        """The route's active key, with `calls` reserved on it. A key that changed after it
        was read is read and checked again, once."""
        for _ in range(_ADMISSION_READS):
            key = await self._keys.active_by_route(route_id)
            if key is None:
                return Refusal.KEY_REVOKED
            reservation = await self._keys.reserve(key, budget_period(self._now()), calls)
            if reservation is Reservation.RESERVED:
                return key
            if reservation is Reservation.OVER_BUDGET:
                return Refusal.BUDGET_EXHAUSTED
        return Refusal.KEY_CHANGED

    async def _execute(self, turn: TurnStart, key: ServerKey, run: _Execution) -> None:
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
            "api_key": self._vault.open(key.sealed, server_key_associated_data(str(key.key_id)))
        }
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
                on_sent=run.sent,
                timeout_seconds=turn.limits.timeout_seconds,
            )
        except TimeoutError:
            # The limit, so the Run says it and what to do (CN-11), as the connector's turns do.
            run.fail(
                DmwError(
                    ErrorCode.TURN_TIMED_OUT,
                    "The turn ran past its time limit.",
                    details={"timeout_seconds": turn.limits.timeout_seconds},
                )
            )
            return
        except DmwError as error:
            # GTA could not start (no contact), or exited with the request (contact possible).
            run.fail(error)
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


def _server_route(turn: TurnStart) -> ApiKeyRoute | DmwError:
    """The route of a turn the server runs: an API-key route, with the input it digested."""
    if turn_input_digest(turn.input) != turn.input_digest:
        return DmwError(ErrorCode.TURN_INPUT_DIGEST_MISMATCH, "The turn's input changed.")
    if not isinstance(turn.route, ApiKeyRoute):
        return DmwError(ErrorCode.AGENT_UNAVAILABLE, "The DMW server runs no agents.")
    return turn.route


async def _stopped_by(cancel: asyncio.Event, work: Coroutine[object, object, None]) -> bool:
    """Run `work` to its end, or stop it once `cancel` is set: whether it was stopped."""
    running = asyncio.ensure_future(work)
    cancelled = asyncio.ensure_future(cancel.wait())
    try:
        await asyncio.wait((running, cancelled), return_when=asyncio.FIRST_COMPLETED)
    finally:
        cancelled.cancel()
    if running.done():
        running.result()
        return False
    running.cancel()
    await asyncio.wait((running,))
    return True


def _reserved_calls(turn: TurnStart) -> int:
    """The calls a turn reserves on its key: each tool round's and the answer's."""
    return turn.limits.maximum_tool_rounds + 1


async def _reject(
    turn: TurnStart, refusal: Refusal | DmwError, message_id: str, channel: TurnChannel
) -> None:
    await channel.send(
        "turn.rejected",
        {
            "turn_id": turn.turn_id,
            "attempt": turn.attempt,
            "retriable": False,
            "problem": _problem(refusal, message_id),
        },
        in_reply_to=message_id,
    )


def _problem(refusal: Refusal | DmwError, message_id: str) -> dict[str, JsonValue]:
    if isinstance(refusal, DmwError):
        error = refusal
    elif refusal is Refusal.BUDGET_EXHAUSTED:
        error = DmwError(
            ErrorCode.RATE_LIMITED,
            "This server key's budget is used up for this month.",
            details={"reason": "server_budget_exhausted"},
        )
    elif refusal is Refusal.KEY_CHANGED:
        error = DmwError(
            ErrorCode.ILLEGAL_STATE_TRANSITION,
            "The DMW server's key changed while this turn started; start it again.",
            details={"reason": "server_key_changed"},
        )
    elif refusal is Refusal.NOT_A_KEY_USER:
        error = DmwError(
            ErrorCode.PERMISSION_DENIED,
            "Only members of the groups this project names in its settings run on the DMW "
            "server's keys. Ask a project administrator to add you, or run on your own "
            "connector.",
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
