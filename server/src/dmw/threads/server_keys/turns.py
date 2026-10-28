"""One agent turn on a server key (PR-1, PR-4, PR-5, PR-7).

The turn is admitted and its calls reserved before any provider contact; a refused turn
is rejected, not retried. GTA's `completion.tool_loop` then runs the model with DMW's MCP
tools under the turn's Thread-scoped token. Its text and tool calls stream as progress;
its new messages extend the agent session's history, which lives here in memory as it
does on a connector (sessions are caches, T-5).

The user who caused the turn pays (`payer_candidates`): their own grant, the host's where
the key and the Thread allow it, or the pool; the first with budget left is charged what
GTA reported, unknown token counts at the configured estimate, never 0; a turn that may
have reached the provider but reported nothing stays charged at its reservation, as
unknown (Q-50). Every usage record names the payer.
"""

from __future__ import annotations

import asyncio
import hashlib
import uuid
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final, final

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads.protocol.capabilities import ApiKind
from dmw.threads.protocol.codec import problem_about_message, turn_input_digest
from dmw.threads.protocol.turns import (
    AgentSessionMode,
    ApiKeyRoute,
    InputPurpose,
    StopReason,
    TurnOutcome,
    UsagePayer,
)
from dmw.threads.server_keys.grants import (
    GrantTerms,
    Refusal,
    Reservation,
    TurnParties,
    budget_period,
    payer_candidates,
    settled_usage,
)
from dmw.threads.server_keys.gta_client import GtaCallError
from dmw.threads.server_keys.model import server_key_associated_data
from dmw.threads.server_keys.report import GTA_PROVIDERS, route_host
from dmw.threads.server_keys.turn_execution import TurnChannel, _Execution

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable
    from datetime import datetime

    from pydantic import JsonValue

    from dmw.kernel.secret_vault import KeyVault
    from dmw.threads.protocol.turns import TurnStart
    from dmw.threads.server_keys.gta_client import GtaGateway
    from dmw.threads.server_keys.model import ServerKey, ServerKeyGrant
    from dmw.threads.server_keys.ports import GrantRecords, ServerKeyRecords

_ADMISSION_READS: Final = 2
"""A grant changed while a turn was admitted: its terms are read and checked once more."""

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
            settlement = settled_usage(
                [(usage.input_tokens, usage.output_tokens) for usage in execution.usage],
                contact=execution.provider_contact,
                reserved_calls=reserved,
                unknown_tokens_per_call=self._policy.unknown_usage_tokens_per_call,
            )
            await self._grants.settle(
                uuid.UUID(payer.grant_id), reserved_calls=reserved, settlement=settlement
            )
        await channel.send(
            "turn.finished",
            execution.finished(key.route_id, message_id, started_at, self._now()).model_dump(
                mode="json", by_alias=True
            ),
        )

    async def _admit(self, turn: TurnStart) -> tuple[ServerKey, UsagePayer] | Refusal | DmwError:
        """The key the turn runs on and who pays, with the calls reserved on the paying
        grant; or why the turn may not start."""
        if turn_input_digest(turn.input) != turn.input_digest:
            return DmwError(ErrorCode.TURN_INPUT_DIGEST_MISMATCH, "The turn's input changed.")
        if not isinstance(turn.route, ApiKeyRoute):
            return DmwError(ErrorCode.AGENT_UNAVAILABLE, "The DMW server runs no agents.")
        key = await self._keys.active_by_route(turn.route.route_id)
        if key is None:
            return Refusal.KEY_REVOKED
        payer = await self._reserved_payer(
            key, await self._parties(turn), turn.limits.maximum_tool_rounds + 1
        )
        return payer if isinstance(payer, Refusal) else (key, payer)

    async def _reserved_payer(
        self, key: ServerKey, parties: TurnParties, calls: int
    ) -> UsagePayer | Refusal:
        """Who pays, with `calls` reserved on their grant. A grant that changed after it was
        read is read and checked again, once."""
        for _ in range(_ADMISSION_READS):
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
            changed = False
            for kind, grant in candidates:
                reservation = await self._grants.reserve(
                    grant, budget_period(grant.kind, now), calls
                )
                if reservation is Reservation.RESERVED:
                    return UsagePayer(
                        kind=kind,
                        user_id=str(grant.user_id) if grant.user_id is not None else None,
                        grant_id=str(grant.grant_id),
                    )
                changed = changed or reservation is Reservation.GRANT_CHANGED
            if not changed:
                return Refusal.BUDGET_EXHAUSTED
        return Refusal.GRANT_CHANGED

    async def _grant_of(self, user_id: str) -> tuple[ServerKeyGrant, GrantTerms] | None:
        return _with_terms(await self._grants.open_of_user(uuid.UUID(user_id)))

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
            run.fail(DmwError(ErrorCode.TURN_TIMED_OUT, "The turn ran past its time limit."))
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


def _with_terms(grant: ServerKeyGrant | None) -> tuple[ServerKeyGrant, GrantTerms] | None:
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
    elif refusal is Refusal.GRANT_CHANGED:
        error = DmwError(
            ErrorCode.ILLEGAL_STATE_TRANSITION,
            "Your key-use grant changed while this turn started; start it again.",
            details={"reason": "server_grant_changed"},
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
