"""`threads_turns`: the delivery state of each agent or tool turn (threads.md T-4, T-11;
processes.md P-1). A tool turn has no agent session; a built-in one runs on the server.

The log says what was requested and what came back; this record says where delivery
stands. It moves only along the turn state machine, by conditional updates on its current
state, so two tasks can never both move it. Startup completes a record whose
`turn_finished` entry exists.

A built-in turn is claimed with a lease and a fencing token (ADR-0026-D5): the claim sets
`lease_token` and `lease_expires_at`, its holder renews the lease while it runs, and once
it has run out another process may take the turn over with a newer token. Tokens come from
one counter in `threads_claim_tokens`, so they grow across turns and processes.

A tool turn's result is kept here first, in one write conditional on the claim's token,
and its entries are written from it after (`recorded_run`, ADR-0026 option A). It is
cleared once the result entry is recorded.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, Final, final

from pydantic import Field, JsonValue

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.fencing import FencingToken
from dmw.kernel.ids import AgentSessionKey, ConnectorId, ProjectId, ThreadId, TurnId, UserId
from dmw.kernel.persistence.documents import IndexDefinition, InsertOutcome, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument
from dmw.threads.domain.lifecycles import TURN_STATE_MACHINE, TurnState
from dmw.threads.domain.thread_status import TurnWait, WaitKind
from dmw.threads.domain.tool_turn_entries import ToolRunOutcome
from dmw.threads.protocol.tool_approval_messages import PendingToolApproval
from dmw.threads.protocol.turns import AgentSessionMode

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.kernel.persistence.documents import DocumentCollection
    from dmw.kernel.persistence.ports import DatabaseConnection
    from dmw.threads.domain.lifecycles import TurnEvent

TURNS_COLLECTION_NAME: Final = "threads_turns"
CLAIM_TOKENS_COLLECTION_NAME: Final = "threads_claim_tokens"
_BUILTIN_TURN_TOKENS: Final = "built_in_turns"
_CLAIMED_STATES: Final = [TurnState.DISPATCHED.value, TurnState.CANCELLING.value]
"""A built-in turn's claim holds until its result is recorded; a cancel lets it finish."""


class StoredTurn(StoredDocument):
    turn_id: uuid.UUID = Field(alias="_id")
    thread_id: uuid.UUID
    project_id: uuid.UUID
    request_entry: int
    host: uuid.UUID
    """The host when the turn was requested; the agent acts with their rights (Q-42)."""
    state: TurnState
    attempt: int
    connector_id: uuid.UUID | None
    """The connector it was last sent to."""
    session_key: uuid.UUID | None
    """`None` for a tool turn."""
    session_mode: AgentSessionMode | None
    runs_on_server: bool = False
    """A built-in tool turn: never sent to a connector (processes.md P-3)."""
    created_at: datetime
    dispatched_at: datetime | None
    accepted_at: datetime | None
    finished_entry: int | None
    cancel_reason: str | None
    updated_at: datetime
    lease_token: int | None = None
    """A built-in turn's fencing token, from its newest claim."""
    lease_expires_at: datetime | None = None
    """When a built-in turn's claim runs out unless its holder renews it."""
    recorded_run: dict[str, JsonValue] | None = None
    """A tool turn's result, kept until its result entry is recorded; absent before
    option A of ADR-0026."""
    awaiting_approval: bool = False
    """The host's connector waits for its owner to approve the tool version (TR-B1-01): the
    turn is queued and sent again, not failed; cleared once it is accepted."""
    pending_approval: dict[str, JsonValue] | None = None
    """While `awaiting_approval`: the request as the connector last reported it, for the
    Thread to show (connector.md TA-6). A copy for display; the connector decides whether it
    still waits. Absent from connectors without `tool_approvals/1`."""
    waiting_for_slot_since: datetime | None = None
    """The host's connector had no free slot for it (`connector_busy`) when it was offered,
    from then on (X-2): it is queued and offered again, and starts by itself once a slot is
    free. Cleared once it is accepted, or once it waits for its tool's approval instead; a
    turn waits for one of the two at a time."""


@dataclass(frozen=True, slots=True)
class TurnRecord:
    turn_id: TurnId
    thread_id: ThreadId
    project_id: ProjectId
    request_entry: int
    host: UserId
    state: TurnState
    attempt: int
    connector_id: ConnectorId | None
    session_key: AgentSessionKey | None
    session_mode: AgentSessionMode | None
    runs_on_server: bool
    created_at: datetime
    dispatched_at: datetime | None
    accepted_at: datetime | None
    finished_entry: int | None
    cancel_reason: str | None
    updated_at: datetime
    lease_token: FencingToken | None
    lease_expires_at: datetime | None
    recorded_run: ToolRunOutcome | None = None
    awaiting_approval: bool = False
    pending_approval: PendingToolApproval | None = None
    waiting_for_slot_since: datetime | None = None

    @classmethod
    def of(cls, stored: StoredTurn) -> TurnRecord:
        return cls(
            turn_id=TurnId(stored.turn_id),
            thread_id=ThreadId(stored.thread_id),
            project_id=ProjectId(stored.project_id),
            request_entry=stored.request_entry,
            host=UserId(stored.host),
            state=stored.state,
            attempt=stored.attempt,
            connector_id=(
                ConnectorId(stored.connector_id) if stored.connector_id is not None else None
            ),
            session_key=(
                AgentSessionKey(stored.session_key) if stored.session_key is not None else None
            ),
            session_mode=stored.session_mode,
            runs_on_server=stored.runs_on_server,
            created_at=stored.created_at,
            dispatched_at=stored.dispatched_at,
            accepted_at=stored.accepted_at,
            finished_entry=stored.finished_entry,
            cancel_reason=stored.cancel_reason,
            updated_at=stored.updated_at,
            lease_token=(
                FencingToken(stored.lease_token) if stored.lease_token is not None else None
            ),
            lease_expires_at=stored.lease_expires_at,
            recorded_run=(
                ToolRunOutcome.model_validate(stored.recorded_run)
                if stored.recorded_run is not None
                else None
            ),
            awaiting_approval=stored.awaiting_approval,
            pending_approval=(
                PendingToolApproval.model_validate(stored.pending_approval)
                if stored.awaiting_approval and stored.pending_approval is not None
                else None
            ),
            waiting_for_slot_since=stored.waiting_for_slot_since,
        )

    @property
    def wait(self) -> TurnWait | None:
        """What it waits for, if it is open and waits (TR-B1-01, X-2): one at a time."""
        if self.state.is_final:
            return None
        if self.awaiting_approval:
            return TurnWait(
                kind=WaitKind.APPROVAL,
                turn_id=str(self.turn_id),
                request_entry=self.request_entry,
                since=None,
                approval=self.pending_approval,
            )
        if self.waiting_for_slot_since is not None:
            return TurnWait(
                kind=WaitKind.SLOT,
                turn_id=str(self.turn_id),
                request_entry=self.request_entry,
                since=self.waiting_for_slot_since,
                approval=None,
            )
        return None


@final
class TurnRepository:
    __slots__ = ("_collection", "_tokens")

    def __init__(self, connection: DatabaseConnection) -> None:
        self._collection: DocumentCollection = connection.document_collection(TURNS_COLLECTION_NAME)
        self._tokens: DocumentCollection = connection.document_collection(
            CLAIM_TOKENS_COLLECTION_NAME
        )

    async def ensure_indexes(self) -> None:
        await self._collection.ensure_indexes(
            [
                IndexDefinition(
                    name="state_connector",
                    keys=(
                        ("state", SortDirection.ASCENDING),
                        ("connector_id", SortDirection.ASCENDING),
                    ),
                ),
                IndexDefinition(
                    name="thread_turns",
                    keys=(("thread_id", SortDirection.ASCENDING),),
                ),
            ]
        )
        # The counter exists before the first claim; a second process finds it.
        await self._tokens.insert_one({"_id": _BUILTIN_TURN_TOKENS, "last": 0})

    async def insert(self, stored: StoredTurn) -> TurnRecord:
        """Insert the record, or return the existing one: a turn ID is inserted once."""
        if await self._collection.insert_one(stored.to_document()) is InsertOutcome.INSERTED:
            return TurnRecord.of(stored)
        existing = await self.find(TurnId(stored.turn_id))
        if existing is None:
            raise DmwError(ErrorCode.INTERNAL_ERROR, "A turn record vanished after its insert.")
        return existing

    async def find(self, turn_id: TurnId) -> TurnRecord | None:
        found = await self._collection.find_one({"_id": turn_id.value})
        return TurnRecord.of(StoredTurn.from_document(found)) if found is not None else None

    async def transition(
        self,
        turn: TurnRecord,
        event: TurnEvent,
        *,
        now: datetime,
        changes: dict[str, object] | None = None,
    ) -> TurnRecord | None:
        """Apply `event` if the record is still in `turn.state`; `None` if another task
        moved it first. An event the machine does not allow raises."""
        target = TURN_STATE_MACHINE.apply(turn.state, event)
        updated = await self._collection.find_one_and_update(
            {"_id": turn.turn_id.value, "state": turn.state.value},
            {"$set": {"state": target.value, "updated_at": now, **(changes or {})}},
        )
        return TurnRecord.of(StoredTurn.from_document(updated)) if updated is not None else None

    async def next_fencing_token(self) -> FencingToken:
        """A token larger than every one handed out before, by any process."""
        counter = await self._tokens.find_one_and_update(
            {"_id": _BUILTIN_TURN_TOKENS}, {"$inc": {"last": 1}}
        )
        if counter is None:
            raise DmwError(ErrorCode.INTERNAL_ERROR, "The claim token counter is missing.")
        last = counter["last"]
        if not isinstance(last, int):
            raise DmwError(ErrorCode.STORED_DATA_INVALID, "The claim token counter is invalid.")
        return FencingToken(last)

    async def take_over_lease(
        self, turn: TurnRecord, *, token: FencingToken, expires_at: datetime, now: datetime
    ) -> TurnRecord | None:
        """Claim a built-in turn whose lease ran out, if no one else did since `turn` was
        read; `None` otherwise. It keeps its state, `cancelling` included."""
        updated = await self._collection.find_one_and_update(
            {
                "_id": turn.turn_id.value,
                "state": {"$in": _CLAIMED_STATES},
                "runs_on_server": True,
                "lease_token": turn.lease_token.value if turn.lease_token is not None else None,
                **_lease_run_out(now),
            },
            {
                "$set": {
                    "lease_token": token.value,
                    "lease_expires_at": expires_at,
                    "updated_at": now,
                }
            },
        )
        return TurnRecord.of(StoredTurn.from_document(updated)) if updated is not None else None

    async def renew_lease(
        self, turn_id: TurnId, *, token: FencingToken, expires_at: datetime, now: datetime
    ) -> TurnRecord | None:
        """Extend the lease if `token` still holds it, and return the record as it is now
        (a cancel may have moved it); `None` once another claim holds it."""
        updated = await self._collection.find_one_and_update(
            {"_id": turn_id.value, "state": {"$in": _CLAIMED_STATES}, "lease_token": token.value},
            {"$set": {"lease_expires_at": expires_at, "updated_at": now}},
        )
        return TurnRecord.of(StoredTurn.from_document(updated)) if updated is not None else None

    async def record_run(
        self,
        turn_id: TurnId,
        run: ToolRunOutcome,
        *,
        fence: FencingToken | None,
        now: datetime,
    ) -> TurnRecord | None:
        """Keep a tool turn's result if none is kept or recorded yet and `fence` holds its
        claim (without one, if no claim holds it); `None` otherwise. Taking a claim over
        changes its token, so a holder that stalled past the check cannot keep its result
        (ADR-0026, option A)."""
        updated = await self._collection.find_one_and_update(
            {
                "_id": turn_id.value,
                "finished_entry": None,
                "recorded_run": None,
                "lease_token": fence.value if fence is not None else None,
            },
            {"$set": {"recorded_run": run.model_dump(mode="json"), "updated_at": now}},
        )
        return TurnRecord.of(StoredTurn.from_document(updated)) if updated is not None else None

    async def list_expired_leases(self, now: datetime) -> list[TurnRecord]:
        """Built-in turns claimed and not finished whose lease has run out, or that were
        claimed before leases existed."""
        found = await self._collection.find_many(
            {
                "state": {"$in": _CLAIMED_STATES},
                "runs_on_server": True,
                **_lease_run_out(now),
            },
            sort=[("created_at", SortDirection.ASCENDING)],
            limit=None,
        )
        return [TurnRecord.of(StoredTurn.from_document(document)) for document in found]

    async def update_details(
        self, turn_id: TurnId, changes: dict[str, object], now: datetime
    ) -> None:
        """Change fields other than the state, such as the time of a re-send."""
        await self._collection.update_one(
            {"_id": turn_id.value}, {"$set": {**changes, "updated_at": now}}
        )

    async def set_finished_entry(self, turn_id: TurnId, entry_number: int, now: datetime) -> None:
        await self._collection.update_one(
            {"_id": turn_id.value},
            {"$set": {"finished_entry": entry_number, "recorded_run": None, "updated_at": now}},
        )

    async def list_in_states(
        self, states: Sequence[TurnState], *, connector_id: ConnectorId | None = None
    ) -> list[TurnRecord]:
        query: dict[str, object] = {"state": {"$in": [state.value for state in states]}}
        if connector_id is not None:
            query["connector_id"] = connector_id.value
        found = await self._collection.find_many(
            query, sort=[("created_at", SortDirection.ASCENDING)], limit=None
        )
        return [TurnRecord.of(StoredTurn.from_document(document)) for document in found]

    async def list_of_thread(
        self, thread_id: ThreadId, states: Sequence[TurnState]
    ) -> list[TurnRecord]:
        found = await self._collection.find_many(
            {"thread_id": thread_id.value, "state": {"$in": [state.value for state in states]}},
            sort=[("created_at", SortDirection.ASCENDING)],
            limit=None,
        )
        return [TurnRecord.of(StoredTurn.from_document(document)) for document in found]

    async def list_waiting(self, thread_ids: Sequence[ThreadId]) -> list[TurnRecord]:
        """The turns of these Threads that wait for their tool's approval or a free slot
        (`TurnRecord.wait`), in one read."""
        if not thread_ids:
            return []
        found = await self._collection.find_many(
            {
                "thread_id": {"$in": [thread_id.value for thread_id in thread_ids]},
                "$or": [{"awaiting_approval": True}, {"waiting_for_slot_since": {"$ne": None}}],
                "state": {"$nin": [state.value for state in TurnState if state.is_final]},
            },
            sort=[("created_at", SortDirection.ASCENDING)],
            limit=None,
        )
        return [TurnRecord.of(StoredTurn.from_document(document)) for document in found]

    async def find_many(self, turn_ids: Sequence[TurnId]) -> list[TurnRecord]:
        """The records of these turns that exist, in one read."""
        if not turn_ids:
            return []
        found = await self._collection.find_many(
            {"_id": {"$in": [turn_id.value for turn_id in turn_ids]}},
            sort=[("_id", SortDirection.ASCENDING)],
            limit=None,
        )
        return [TurnRecord.of(StoredTurn.from_document(document)) for document in found]


def _lease_run_out(now: datetime) -> dict[str, object]:
    """Matches a claim whose lease ended by `now`, or one made before leases existed."""
    return {"$or": [{"lease_expires_at": None}, {"lease_expires_at": {"$lte": now}}]}
