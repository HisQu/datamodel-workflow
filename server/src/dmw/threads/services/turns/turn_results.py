"""Accepting a turn's result exactly once (threads.md T-11, Turn; ADR-0026 option A).

Every finisher, the connector's result, a built-in tool's and the server's own end of a turn,
first keeps its result on the turn's record (`Keep`): the first keep wins, and it blocks every
start. Then `deliver` writes the kept result as the `turn_finished` entry, the commit point,
under the key `turn-finished:<turn id>`, and the record's final state with that entry's
number in one write (`Finish`). A result delivered twice, after a reconnect or a restart, is
acknowledged with the entry written the first time. A stop anywhere in between leaves a
record `recover` completes, at startup and in each maintenance sweep.

Writing a tool turn's entries runs its result's effects, such as a save's commit on its change
set, so a turn is delivered by one caller at a time: another waits, then finds its entry, and
the sweep passes over a delivery under way. A cancelled caller ends the write it started before
it lets the turn go. The guard is in memory: the MVP runs one server process (kernel events).
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, Protocol, final

from dmw.kernel.background_tasks import finish_despite_cancellation
from dmw.kernel.errors import DmwError, ErrorCode, to_dmw_error
from dmw.kernel.ids import TurnId
from dmw.kernel.keyed_locks import KeyedLocks
from dmw.kernel.structured_logging import log_fields
from dmw.threads.capabilities.route_status import ROUTE_BLOCKING_PROBLEMS, route_label
from dmw.threads.connector_ownership import require_connector_owner
from dmw.threads.domain.entries import AgentAuthor
from dmw.threads.domain.tool_turn_entries import (
    ToolRunOutcome,
    ToolTurnFinishedPayload,
)
from dmw.threads.domain.turn_control import (
    Finish,
    FromConnector,
    Keep,
    ServerEnd,
    Verdict,
)
from dmw.threads.domain.turn_entries import (
    RecordedProblem,
    TimeLimitStop,
    TurnFinishedPayload,
    TurnRequestedPayload,
)
from dmw.threads.domain.turn_record import screened_completion
from dmw.threads.events import publish_state_changed
from dmw.threads.protocol.turns import (
    ProviderContact,
    StopReason,
    TurnOutcome,
    TurnUsage,
    UsageTotals,
)
from dmw.threads.services.thread_log.log import EntryDraft

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import datetime

    from dmw.kernel.events import EventBus
    from dmw.kernel.ids import ConnectorId, ThreadId
    from dmw.threads.domain.turn_control import KeepSource
    from dmw.threads.domain.turn_record import TurnCompletion, TurnRecord
    from dmw.threads.persistence.storage import ThreadsStorage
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

_logger: Final = logging.getLogger(__name__)


def turn_finished_key(turn_id: TurnId) -> str:
    return f"{TURN_FINISHED_KEY_PREFIX}{turn_id}"


@dataclass(frozen=True, slots=True)
class RecordedResult:
    """A turn's `turn_finished` or `tool_turn_finished` entry, as the final write needs it."""

    number: int
    outcome: TurnOutcome
    by_server: bool

    @classmethod
    def of(
        cls, number: int, payload: TurnFinishedPayload | ToolTurnFinishedPayload
    ) -> RecordedResult:
        return cls(number, payload.outcome, by_server=payload.reported_by == "server")


@dataclass(frozen=True, slots=True)
class TurnEnding:
    """A connector's turn as its `turn_finished` entry records its end."""

    outcome: TurnOutcome
    stop_reason: StopReason | TimeLimitStop | None
    problem: RecordedProblem | None


class ToolTurnEntries(Protocol):
    """Writes a tool turn's kept run as its entries (`tool_turn_results.py`)."""

    async def write_entries(self, turn: TurnRecord, run: ToolRunOutcome) -> RecordedResult: ...


class CheckedDrafts(Protocol):
    """The instance-data submission's own path for the draft a turn last checked clean
    (`InstanceDataSubmissions`, threads.md T-3b)."""

    async def hand_in_checked_draft(
        self, turn: TurnRecord, request: TurnRequestedPayload
    ) -> bool: ...

    def forget_checked_draft(self, turn_id: TurnId) -> None: ...


@final
class TurnResults:
    __slots__ = (
        "_checked_drafts",
        "_deliveries",
        "_events",
        "_log",
        "_now",
        "_screening",
        "_storage",
        "_tool_entries",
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
        self._tool_entries: ToolTurnEntries | None = None
        self._checked_drafts: CheckedDrafts | None = None
        self._waiting: dict[TurnId, asyncio.Event] = {}
        self._deliveries = KeyedLocks()

    def connect_tool_entries(self, tool_entries: ToolTurnEntries) -> None:
        self._tool_entries = tool_entries

    def connect_checked_drafts(self, checked_drafts: CheckedDrafts) -> None:
        self._checked_drafts = checked_drafts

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
        request = await self._request(turn)
        ending = await self._ending(turn, request, result)
        payload = TurnFinishedPayload(
            kind="turn_finished",
            turn_id=str(turn.turn_id),
            request_entry=turn.request_entry,
            outcome=ending.outcome,
            stop_reason=ending.stop_reason,
            agent_messages=tuple(messages),
            local_tool_calls=tuple(result.local_tool_calls),
            output_entry=await self._last_output_entry(turn),
            usage=result.usage,
            agent=result.agent,
            session_use=result.session_use,
            agent_compacted_context=result.agent_compacted_context,
            provider_contact=result.provider_contact,
            problem=ending.problem,
            connector_id=str(connector_id),
            permission_profile=request.permission_profile,
            started_at=result.started_at,
            finished_at=result.finished_at,
            redacted_patterns=tuple(sorted(redacted)),
            reported_by="connector",
            agent_setup=result.agent_setup,
        )
        number = await self.keep(turn, payload, FromConnector(connector_id))
        if number is None:
            raise DmwError(
                ErrorCode.ILLEGAL_STATE_TRANSITION,
                "This turn's result can no longer come from this connector.",
                details={"turn_id": str(turn.turn_id)},
            )
        return number

    async def _ending(
        self, turn: TurnRecord, request: TurnRequestedPayload, result: TurnFinished
    ) -> TurnEnding:
        """How the connector's turn ended, as the log records it. When its time limit ended a
        turn whose step writes a draft, the draft its last check passed is handed in through
        the submission's own path (T-3b): the turn completed, stopped by its time limit.
        Without one it failed as the connector said, naming that nothing was handed in."""
        problem = (
            recorded_problem(result.problem, request.next_route, self._screening)
            if result.problem is not None
            else None
        )
        if (
            problem is None
            or problem.code != ErrorCode.TURN_TIMED_OUT.identifier
            or request.draft is None
            or self._checked_drafts is None
            or turn.completion is not None  # another end was kept first: it counts, not this
        ):
            return TurnEnding(result.outcome, result.stop_reason, problem)
        if await self._checked_drafts.hand_in_checked_draft(turn, request):
            return TurnEnding(TurnOutcome.COMPLETED, "time_limit", None)
        not_handed_in = problem.model_copy(
            update={
                "detail": f"{problem.detail} No draft had passed its last check, so nothing "
                "was handed in.",
                "details": {**problem.details, "draft_handed_in": False},
            }
        )
        return TurnEnding(result.outcome, result.stop_reason, not_handed_in)

    async def fail(
        self,
        turn: TurnRecord,
        error: DmwError,
        *,
        outcome: TurnOutcome = TurnOutcome.FAILED,
        end: ServerEnd | None = None,
    ) -> int | None:
        """End the turn with a result the server writes itself: cancelled before it was sent,
        refused, interrupted, orphaned (T-11). Its provider contact follows from the record it
        is kept on; unknown stays unknown, `possible`. `None` if the record no longer holds
        the end's evidence (`ServerEnd`)."""
        unsent = await self.server_completion(turn, error, outcome)
        return await self.keep(turn, unsent, end or ServerEnd())

    async def server_completion(
        self, turn: TurnRecord, error: DmwError, outcome: TurnOutcome
    ) -> TurnCompletion:
        """The result the server writes when it ends `turn` itself; its contact is the
        record's to decide."""
        cancelled = outcome is TurnOutcome.CANCELLED
        problem = None if cancelled else RecordedProblem.of(error).screened(self._screening)
        connector = str(turn.connector_id) if turn.connector_id is not None else None
        if turn.session_key is None:
            return ToolRunOutcome(
                outcome=outcome,
                outputs={},
                runtime=None,
                memoized=False,
                usage=EMPTY_USAGE,
                provider_contact=ProviderContact.POSSIBLE,
                problem=problem,
                connector_id=connector,
                started_at=None,
                finished_at=None,
                reported_by="server",
                input_files={},
            )
        return TurnFinishedPayload(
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
            provider_contact=ProviderContact.POSSIBLE,
            problem=problem,
            connector_id=connector,
            permission_profile=(await self._request(turn)).permission_profile,
            started_at=None,
            finished_at=None,
            redacted_patterns=(),
            reported_by="server",
        )

    async def keep(
        self, turn: TurnRecord, completion: TurnCompletion, source: KeepSource
    ) -> int | None:
        """Keep `completion` as the turn's result unless one was kept or recorded before, then
        deliver the one that counts: the number of its entry. `None` if the record refused it:
        an answer to an older start, a claim taken over, an end whose evidence went."""
        decision = await self._storage.turns.apply(
            turn.turn_id, Keep(completion, source), now=self._now()
        )
        if decision.verdict is Verdict.REFUSED:
            return None
        return await self.deliver(decision.record)

    async def deliver(self, turn: TurnRecord) -> int | None:
        """Write the turn's kept result as its entries, unless its entry is in the log already,
        then make the final write: the entry's number. `None` if neither is there. One caller
        at a time per turn: one that waited finds the entry the other wrote. A caller cancelled
        meanwhile ends the write first, since its effects may run on in a worker thread."""
        if turn.finished_entry is not None:
            return turn.finished_entry
        async with self._deliveries.held(turn.turn_id):
            return await finish_despite_cancellation(self._deliver_held(turn))

    async def _deliver_held(self, turn: TurnRecord) -> int | None:
        recorded = await self._recorded(turn)
        if recorded is None:
            kept = turn.completion
            match None if kept is None else screened_completion(kept, self._screening):
                case None:
                    return None
                case TurnFinishedPayload() as finished:
                    recorded = await self._append(turn, finished)
                case ToolRunOutcome() as run:
                    recorded = await self._require_tool_entries().write_entries(turn, run)
        await self.finish(turn, recorded)
        return recorded.number

    async def finish(self, turn: TurnRecord, recorded: RecordedResult) -> None:
        """The final write: the final state, the entry's number, nothing kept. Its result entry
        came first, so a list line read in between still showed what the record waited for:
        the change is announced (W-22)."""
        finish = Finish(recorded.number, recorded.outcome, by_server=recorded.by_server)
        await self._storage.turns.apply(turn.turn_id, finish, now=self._now())
        if self._checked_drafts is not None:
            self._checked_drafts.forget_checked_draft(turn.turn_id)
        await publish_state_changed(self._events, self._storage.threads, turn.thread_id)
        waiting = self._waiting.get(turn.turn_id)
        if waiting is not None:
            waiting.set()

    async def recover(self, *, kept_only: bool = False) -> list[ThreadId]:
        """Complete what a stop or a failed write left: each record whose entry is in the log
        gets its final write, each kept result is delivered; the Threads whose turns it
        completed, to go on from them. At startup every unfinished record is read; a final
        one with neither an entry nor a kept result is left as it is and reported, never given
        a result (Q-4). `kept_only`: the kept results alone, for each maintenance sweep. A
        delivery under way is left to its caller, which goes on from it."""
        completed: list[ThreadId] = []
        unresolved: list[str] = []
        for turn in await self._storage.turns.unfinished(kept_only=kept_only):
            if self._deliveries.in_use(turn.turn_id):
                continue
            try:
                delivered = await self.deliver(turn)
            except Exception as error:
                run, code = str(turn.thread_id), to_dmw_error(error).code.identifier
                _logger.exception(
                    "Could not complete a turn's result; the next sweep tries again",
                    extra=log_fields(thread_id=run, turn_id=str(turn.turn_id), error_code=code),
                )
                continue
            if delivered is not None:
                completed.append(turn.thread_id)
            elif turn.state.is_final:
                unresolved.append(str(turn.turn_id))
        if completed:
            _logger.info("%s turn results completed after a stop", len(completed))
        if unresolved:
            _logger.warning(
                "%s final turn records have no result entry and no kept result; they are left "
                "as they are: %s",
                len(unresolved),
                ", ".join(unresolved),
            )
        return list(dict.fromkeys(completed))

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

    async def _recorded(self, turn: TurnRecord) -> RecordedResult | None:
        """The turn's result entry, if the log has it."""
        stored = await self._storage.entries.find_by_key(
            turn.thread_id, turn_finished_key(turn.turn_id)
        )
        payload = stored.entry().payload if stored is not None else None
        if stored is None or not isinstance(payload, TurnFinishedPayload | ToolTurnFinishedPayload):
            return None
        return RecordedResult.of(stored.number, payload)

    async def _append(self, turn: TurnRecord, payload: TurnFinishedPayload) -> RecordedResult:
        thread = await self._storage.threads.find(turn.thread_id)
        if thread is None:
            raise DmwError(ErrorCode.THREAD_LOG_INVALID, "A turn's Thread is missing.")
        appended = await self._log.append(
            thread,
            EntryDraft(
                author=AgentAuthor(kind="agent", turn_id=str(turn.turn_id)),
                payload=payload,
                idempotency_key=turn_finished_key(turn.turn_id),
                search_text=payload.agent_messages[-1] if payload.agent_messages else None,
                turn_id=turn.turn_id,
            ),
            expected_last=None,
        )
        return RecordedResult.of(appended.entry.number, payload)

    def _require_tool_entries(self) -> ToolTurnEntries:
        if self._tool_entries is None:
            raise DmwError(ErrorCode.INTERNAL_ERROR, "Tool turn results are not connected.")
        return self._tool_entries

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


def recorded_problem(
    problem: Problem, next_route: TurnRoute | None, screening: SecretScreening
) -> RecordedProblem:
    """The connector's problem as the log keeps it. A route out of credit, or whose key was
    refused, names the next route the Thread allows, which the next turn runs on (Q-93)."""
    recorded = RecordedProblem.of_reported(problem, screening)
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
