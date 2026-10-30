"""Accepting a turn's result exactly once (threads.md T-11, invariant 5).

The `turn_finished` entry is the commit point, appended under the key
`turn-finished:<turn id>`: a result delivered twice, after a reconnect or after a server
restart, finds the entry written the first time and is acknowledged with its number. The
turn record's final state is written after the entry; `finish_record` completes a record
whose entry exists, so startup can repair one the server stopped before writing.
"""

from __future__ import annotations

import asyncio
import contextlib
from typing import TYPE_CHECKING, Final, Protocol, final

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import TurnId
from dmw.threads.capabilities.route_status import route_label
from dmw.threads.connector_ownership import require_connector_owner
from dmw.threads.domain.entries import AgentAuthor
from dmw.threads.domain.lifecycles import TurnEvent, TurnState
from dmw.threads.domain.turn_entries import (
    RecordedProblem,
    TurnFinishedPayload,
    TurnRequestedPayload,
)
from dmw.threads.events import publish_state_changed
from dmw.threads.protocol.turns import (
    ProviderContact,
    TurnOutcome,
    TurnUsage,
    UsageTotals,
)
from dmw.threads.services.thread_log.log import EntryDraft

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import datetime

    from dmw.kernel.events import EventBus
    from dmw.kernel.ids import ConnectorId
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.persistence.turns import TurnRecord
    from dmw.threads.protocol.turns import TurnFinished, TurnRoute
    from dmw.threads.protocol.values import Problem
    from dmw.threads.screening import SecretScreening
    from dmw.threads.services.thread_log.log import ThreadLog

TURN_FINISHED_KEY_PREFIX: Final = "turn-finished:"
STEP_OUTPUT_KIND: Final = "step_output"
EMPTY_USAGE: Final = TurnUsage(
    records=[],
    total=UsageTotals(
        input_tokens=None,
        output_tokens=None,
        cached_input_tokens=None,
        reasoning_tokens=None,
        cost=None,
    ),
)

_FINISHING_EVENTS: Final = {
    TurnOutcome.COMPLETED: TurnEvent.FINISHED_COMPLETED,
    TurnOutcome.FAILED: TurnEvent.FINISHED_FAILED,
    TurnOutcome.CANCELLED: TurnEvent.FINISHED_CANCELLED,
}


def turn_finished_key(turn_id: TurnId) -> str:
    return f"{TURN_FINISHED_KEY_PREFIX}{turn_id}"


class ToolTurnFailures(Protocol):
    """Writes a tool turn's result when the server ends it (`tool_turn_results.py`)."""

    async def fail(
        self,
        turn: TurnRecord,
        error: DmwError,
        *,
        provider_contact: ProviderContact,
        outcome: TurnOutcome = TurnOutcome.FAILED,
    ) -> int: ...


@final
class TurnResults:
    __slots__ = (
        "_events",
        "_log",
        "_now",
        "_screening",
        "_storage",
        "_tool_failures",
        "_waiting",
    )

    def __init__(
        self,
        storage: ThreadsStorage,
        log: ThreadLog,
        screening: SecretScreening,
        *,
        events: EventBus,
        now: Callable[[], datetime],
    ) -> None:
        self._storage = storage
        self._log = log
        self._screening = screening
        self._events = events
        self._now = now
        self._tool_failures: ToolTurnFailures | None = None
        self._waiting: dict[TurnId, asyncio.Event] = {}

    def connect_tool_failures(self, tool_failures: ToolTurnFailures) -> None:
        self._tool_failures = tool_failures

    async def accept(self, result: TurnFinished, connector_id: ConnectorId) -> int:
        """Record a connector's result; the number of its `turn_finished` entry."""
        turn = await self._turn(TurnId.parse(result.turn_id))
        require_connector_owner(turn.connector_id, connector_id)
        if turn.finished_entry is not None:
            return turn.finished_entry
        messages: list[str] = []
        redacted: set[str] = set()
        for message in result.agent_messages:
            screened = self._screening.redact(message)
            messages.append(screened.text)
            redacted.update(screened.pattern_names)
        problem = result.problem
        request = await self._request(turn)
        payload = TurnFinishedPayload(
            kind="turn_finished",
            turn_id=str(turn.turn_id),
            request_entry=turn.request_entry,
            outcome=result.outcome,
            stop_reason=result.stop_reason,
            agent_messages=tuple(messages),
            local_tool_calls=tuple(result.local_tool_calls),
            output_entry=await self._last_output_entry(turn),
            usage=result.usage,
            agent=result.agent,
            session_use=result.session_use,
            agent_compacted_context=result.agent_compacted_context,
            provider_contact=result.provider_contact,
            problem=recorded_problem(problem, request.next_route) if problem is not None else None,
            connector_id=str(connector_id),
            permission_profile=request.permission_profile,
            started_at=result.started_at,
            finished_at=result.finished_at,
            redacted_patterns=tuple(sorted(redacted)),
            reported_by="connector",
            agent_setup=result.agent_setup,
        )
        return await self._record(turn, payload, search_text=messages[-1] if messages else None)

    async def fail(
        self,
        turn: TurnRecord,
        error: DmwError,
        *,
        provider_contact: ProviderContact,
        outcome: TurnOutcome = TurnOutcome.FAILED,
    ) -> int:
        """Record a result the server writes itself: a turn cancelled before dispatch,
        rejected, interrupted or orphaned (T-11). Unknown stays unknown: `possible`."""
        if turn.finished_entry is not None:
            return turn.finished_entry
        if turn.session_key is None and self._tool_failures is not None:
            return await self._tool_failures.fail(
                turn, error, provider_contact=provider_contact, outcome=outcome
            )
        payload = TurnFinishedPayload(
            kind="turn_finished",
            turn_id=str(turn.turn_id),
            request_entry=turn.request_entry,
            outcome=outcome,
            stop_reason=None,
            agent_messages=(),
            local_tool_calls=(),
            output_entry=None,
            usage=EMPTY_USAGE,
            agent=None,
            session_use=None,
            agent_compacted_context=False,
            provider_contact=provider_contact,
            problem=RecordedProblem.of(error) if outcome is not TurnOutcome.CANCELLED else None,
            connector_id=str(turn.connector_id) if turn.connector_id is not None else None,
            permission_profile=(await self._request(turn)).permission_profile,
            started_at=None,
            finished_at=None,
            redacted_patterns=(),
            reported_by="server",
        )
        return await self._record(turn, payload, search_text=None)

    async def finish_record(self, turn: TurnRecord, outcome: TurnOutcome, entry: int) -> None:
        """Move the record to its final state along the machine, and note the entry. Its
        result entry came first, so a list line read in between still showed what the record
        waited for: the change is announced (W-22)."""
        current: TurnRecord | None = turn
        for event in _events_to_finish(turn.state, outcome):
            if current is None:
                break
            current = await self._storage.turns.transition(current, event, now=self._now())
        await self._storage.turns.set_finished_entry(turn.turn_id, entry, self._now())
        await publish_state_changed(self._events, self._storage.threads, turn.thread_id)
        waiting = self._waiting.get(turn.turn_id)
        if waiting is not None:
            waiting.set()

    async def finished_entry(self, turn_id: TurnId, *, within_seconds: float) -> int | None:
        """The number of the turn's result entry once it is recorded, waiting at most
        `within_seconds`; `None` if the turn is still open then. For the agent's `run_tool`
        call, which answers with its run's result (W2-6). In memory: the MVP runs one
        server process (kernel events)."""
        waiting = self._waiting.setdefault(turn_id, asyncio.Event())
        loop = asyncio.get_running_loop()
        deadline = loop.time() + within_seconds
        try:
            while True:
                waiting.clear()
                turn = await self._storage.turns.find(turn_id)
                if turn is not None and turn.finished_entry is not None:
                    return turn.finished_entry
                remaining = deadline - loop.time()
                if remaining <= 0:
                    return None
                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(waiting.wait(), remaining)
        finally:
            if self._waiting.get(turn_id) is waiting:
                del self._waiting[turn_id]

    async def _record(
        self, turn: TurnRecord, payload: TurnFinishedPayload, *, search_text: str | None
    ) -> int:
        thread = await self._storage.threads.find(turn.thread_id)
        if thread is None:
            raise DmwError(ErrorCode.THREAD_LOG_INVALID, "A turn's Thread is missing.")
        appended = await self._log.append(
            thread,
            EntryDraft(
                author=AgentAuthor(kind="agent", turn_id=str(turn.turn_id)),
                payload=payload,
                idempotency_key=turn_finished_key(turn.turn_id),
                search_text=search_text,
                turn_id=turn.turn_id,
            ),
            expected_last=None,
        )
        recorded = appended.entry.payload
        outcome = recorded.outcome if isinstance(recorded, TurnFinishedPayload) else payload.outcome
        await self.finish_record(turn, outcome, appended.entry.number)
        return appended.entry.number

    async def _turn(self, turn_id: TurnId) -> TurnRecord:
        turn = await self._storage.turns.find(turn_id)
        if turn is None:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "No turn has this ID.",
                details={"resource_kind": "turn", "turn_id": str(turn_id)},
            )
        return turn

    async def _last_output_entry(self, turn: TurnRecord) -> int | None:
        last = await self._storage.entries.last_of_turn(turn.turn_id, STEP_OUTPUT_KIND)
        return last.number if last is not None else None

    async def _request(self, turn: TurnRecord) -> TurnRequestedPayload:
        request = await self._storage.entries.find(turn.thread_id, turn.request_entry)
        if request is None:
            raise DmwError(ErrorCode.THREAD_LOG_INVALID, "A turn's request entry is missing.")
        payload = request.entry().payload
        if not isinstance(payload, TurnRequestedPayload):
            raise DmwError(ErrorCode.THREAD_LOG_INVALID, "A turn names no request entry.")
        return payload


ROUTE_BLOCKING_PROBLEMS: Final = frozenset(
    {
        ErrorCode.PROVIDER_INSUFFICIENT_CREDITS.identifier,
        ErrorCode.PROVIDER_AUTHENTICATION_FAILED.identifier,
    }
)
"""Problems after which the route's status blocks it (`ProviderRouteState.blocks_turns`)."""


def recorded_problem(problem: Problem, next_route: TurnRoute | None) -> RecordedProblem:
    """The connector's problem as the log keeps it. A route out of credit, or whose key was
    refused, names the next route the Thread allows, which the next turn runs on (Q-93)."""
    recorded = RecordedProblem.of_reported(problem)
    if problem.code not in ROUTE_BLOCKING_PROBLEMS:
        return recorded
    detail = recorded.detail + (
        f" The next route this Thread allows is {route_label(next_route)}."
        if next_route is not None
        else " This Thread allows no other route; the host can add a fallback route."
    )
    details = {
        **recorded.details,
        "next_route": next_route.model_dump(mode="json") if next_route else None,
    }
    return recorded.model_copy(update={"detail": detail, "details": details})


def _events_to_finish(  # noqa: PLR0911 - one path per state
    state: TurnState, outcome: TurnOutcome
) -> list[TurnEvent]:
    """The events from `state` to the final state of `outcome`."""
    if state.is_final:
        return []
    finishing = _FINISHING_EVENTS[outcome]
    match state:
        case TurnState.QUEUED if outcome is TurnOutcome.CANCELLED:
            return [TurnEvent.CANCEL]
        case TurnState.QUEUED:
            return [TurnEvent.DISPATCH, TurnEvent.ACCEPTED, finishing]
        case TurnState.DISPATCHED if outcome is TurnOutcome.CANCELLED:
            return [TurnEvent.CANCEL, finishing]
        case TurnState.DISPATCHED:
            return [TurnEvent.ACCEPTED, finishing]
        case TurnState.RUNNING if outcome is TurnOutcome.CANCELLED:
            return [TurnEvent.CANCEL, finishing]
        case _:
            return [finishing]
