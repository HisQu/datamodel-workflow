"""`threads_turns`: the delivery state of each agent or tool turn (threads.md T-4, T-11;
processes.md P-1). A tool turn has no agent session; a built-in one runs on the server.

This repository is the only writer of a turn record. `apply` decides a command on the record
as it is now (`turn_control.decide`) and writes what it decides in one write conditional on
the record's `revision`; a lost write reads and decides again. Startup completes a record
whose `turn_finished` entry exists, or whose result is kept on it.

A built-in turn is claimed with a lease and a fencing token (ADR-0026-D5). Tokens come from
one counter in `threads_claim_tokens`, so they grow across turns and processes.

Shape 2 (`TURN_RECORD_VERSION`, 1 Nov) added `revision`, `completion` (the kept result,
which was a tool turn's `recorded_run`) and `last_start`; `upgrade` writes every record
stored in an older shape in it at startup, and `apply` writes it for any record it writes.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, replace
from datetime import datetime
from typing import TYPE_CHECKING, Final, final

from pydantic import Field, JsonValue

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.fencing import FencingToken
from dmw.kernel.ids import AgentSessionKey, ConnectorId, ProjectId, ThreadId, TurnId, UserId
from dmw.kernel.persistence.documents import IndexDefinition, InsertOutcome, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument
from dmw.threads.domain.lifecycles import TurnState
from dmw.threads.domain.tool_turn_entries import ToolRunOutcome
from dmw.threads.domain.turn_control import Verdict, decide
from dmw.threads.domain.turn_entries import TurnFinishedPayload
from dmw.threads.domain.turn_record import TurnRecord
from dmw.threads.protocol.tool_approval_messages import PendingToolApproval
from dmw.threads.protocol.turns import AgentSessionMode

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.kernel.persistence.documents import Document, DocumentCollection
    from dmw.kernel.persistence.ports import DatabaseConnection
    from dmw.threads.domain.turn_control import TurnCommand, TurnDecision
    from dmw.threads.domain.turn_record import TurnCompletion

TURNS_COLLECTION_NAME: Final = "threads_turns"
CLAIM_TOKENS_COLLECTION_NAME: Final = "threads_claim_tokens"
TURN_RECORD_VERSION: Final = 2
"""The stored shape of a turn record; see the module's notes."""
_BUILTIN_TURN_TOKENS: Final = "built_in_turns"
_CLAIMED_STATES: Final = [TurnState.DISPATCHED.value, TurnState.CANCELLING.value]
_OLDER_SHAPE: Final[Document] = {"turn_record_version": {"$not": {"$gte": TURN_RECORD_VERSION}}}
_UNFINISHED: Final[Document] = {"finished_entry": {"$type": "null"}}
"""The partial index `unfinished_turns` holds exactly these records; a query must say so."""
_WRITE_TRIES: Final = 10
_UPGRADE_BATCH: Final = 200


class StoredTurn(StoredDocument):
    turn_id: uuid.UUID = Field(alias="_id")
    thread_id: uuid.UUID
    project_id: uuid.UUID
    request_entry: int
    host: uuid.UUID
    state: TurnState
    attempt: int
    connector_id: uuid.UUID | None
    session_key: uuid.UUID | None
    session_mode: AgentSessionMode | None
    runs_on_server: bool = False
    created_at: datetime
    dispatched_at: datetime | None
    accepted_at: datetime | None
    finished_entry: int | None
    cancel_reason: str | None
    updated_at: datetime
    lease_token: int | None = None
    lease_expires_at: datetime | None = None
    turn_record_version: int = 1
    """Missing: shape 1, from before 1 Nov."""
    revision: int | None = None
    completion: dict[str, JsonValue] | None = None
    last_start: str | None = None
    recorded_run: dict[str, JsonValue] | None = Field(default=None, exclude=True)
    """Shape 1's kept tool result: read as `completion`, never written."""
    awaiting_approval: bool = False
    pending_approval: dict[str, JsonValue] | None = None
    waiting_for_slot_since: datetime | None = None


@dataclass(frozen=True, slots=True)
class TurnUpgrade:
    upgraded: int
    """Records written in shape 2."""
    leases: int
    """Built-in turns claimed without a lease or token, given one that ran out (S8)."""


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
                IndexDefinition(
                    name="unfinished_turns",
                    keys=(
                        ("created_at", SortDirection.ASCENDING),
                        ("_id", SortDirection.ASCENDING),
                    ),
                    partial_filter=_UNFINISHED,
                ),
            ]
        )
        # The counter exists before the first claim; a second process finds it.
        await self._tokens.insert_one({"_id": _BUILTIN_TURN_TOKENS, "last": 0})

    async def insert(self, stored: StoredTurn) -> TurnRecord:
        """Insert the record, or return the existing one: a turn ID is inserted once."""
        current = stored.model_copy(
            update={"turn_record_version": TURN_RECORD_VERSION, "revision": 0}
        )
        if await self._collection.insert_one(current.to_document()) is InsertOutcome.INSERTED:
            return _record(current)
        existing = await self.find(TurnId(stored.turn_id))
        if existing is None:
            raise DmwError(ErrorCode.INTERNAL_ERROR, "A turn record vanished after its insert.")
        return existing

    async def find(self, turn_id: TurnId) -> TurnRecord | None:
        found = await self._collection.find_one({"_id": turn_id.value})
        return _record(StoredTurn.from_document(found)) if found is not None else None

    async def apply(self, turn_id: TurnId, command: TurnCommand, *, now: datetime) -> TurnDecision:
        """Decide `command` on the record as it is now and write what it decides, conditional
        on the record's revision; read and decide again when another write came first."""
        for _ in range(_WRITE_TRIES):
            read = await self.find(turn_id)
            if read is None:
                raise DmwError(
                    ErrorCode.RESOURCE_NOT_FOUND,
                    "No turn has this ID.",
                    details={"resource_kind": "turn", "turn_id": str(turn_id)},
                )
            decision = decide(read, command, now)
            if decision.verdict is not Verdict.APPLIED:
                return decision
            written = replace(decision.record, revision=(read.revision or 0) + 1, updated_at=now)
            stored = await self._collection.find_one_and_update(
                {"_id": turn_id.value, **_same_revision(read)}, _update(read, written)
            )
            if stored is not None:
                return replace(decision, record=_record(StoredTurn.from_document(stored)))
        raise DmwError(
            ErrorCode.ILLEGAL_STATE_TRANSITION,
            "The turn kept moving on while it was being written; read it again.",
            details={"turn_id": str(turn_id)},
        )

    async def upgrade(self) -> TurnUpgrade:
        """Write each record stored in an older shape in shape 2, one write each conditional on
        its shape, so a stopped upgrade resumes. A built-in turn claimed without a lease or a
        token (before 27 Oct) gets one that ran out when the record was last written, so the
        next sweep takes it over and recovers it as any other (S8)."""
        upgraded = leases = 0
        while found := await self._collection.find_many(
            _OLDER_SHAPE, sort=[("_id", SortDirection.ASCENDING)], limit=_UPGRADE_BATCH
        ):
            for document in found:
                read = _record(StoredTurn.from_document(document))
                written = replace(read, revision=1)
                if (
                    read.runs_on_server
                    and read.state.value in _CLAIMED_STATES
                    and read.lease_expires_at is None
                ):
                    token = read.lease_token or await self.next_fencing_token()
                    expired = read.updated_at
                    written = replace(written, lease_token=token, lease_expires_at=expired)
                    leases += 1
                if await self._collection.update_one(
                    {"_id": read.turn_id.value, **_OLDER_SHAPE}, _update(read, written)
                ):
                    upgraded += 1
        return TurnUpgrade(upgraded=upgraded, leases=leases)

    async def unfinished(self, *, kept_only: bool = False) -> list[TurnRecord]:
        """Records with no entry noted: open turns, and final ones whose entry's number a stop
        kept off them before shape 2, oldest first, by the partial index `unfinished_turns`.
        `kept_only`: those whose result is kept, still to be delivered."""
        query: Document = {**_UNFINISHED}
        if kept_only:
            query["completion"] = {"$ne": None}
        found = await self._collection.find_many(
            query,
            sort=[("created_at", SortDirection.ASCENDING), ("_id", SortDirection.ASCENDING)],
            limit=None,
        )
        return [_record(StoredTurn.from_document(document)) for document in found]

    async def expired_claims(self, now: datetime) -> list[TurnRecord]:
        """Built-in turns whose claim's lease ran out by `now`, with no result kept."""
        found = await self._collection.find_many(
            {
                "state": {"$in": _CLAIMED_STATES},
                "runs_on_server": True,
                "finished_entry": None,
                "completion": None,
                "lease_token": {"$ne": None},
                "lease_expires_at": {"$lte": now},
            },
            sort=[("created_at", SortDirection.ASCENDING)],
            limit=None,
        )
        return [_record(StoredTurn.from_document(document)) for document in found]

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

    async def list_in_states(
        self, states: Sequence[TurnState], *, connector_id: ConnectorId | None = None
    ) -> list[TurnRecord]:
        query: dict[str, object] = {"state": {"$in": [state.value for state in states]}}
        if connector_id is not None:
            query["connector_id"] = connector_id.value
        found = await self._collection.find_many(
            query, sort=[("created_at", SortDirection.ASCENDING)], limit=None
        )
        return [_record(StoredTurn.from_document(document)) for document in found]

    async def list_of_thread(
        self, thread_id: ThreadId, states: Sequence[TurnState]
    ) -> list[TurnRecord]:
        found = await self._collection.find_many(
            {"thread_id": thread_id.value, "state": {"$in": [state.value for state in states]}},
            sort=[("created_at", SortDirection.ASCENDING)],
            limit=None,
        )
        return [_record(StoredTurn.from_document(document)) for document in found]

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
        return [_record(StoredTurn.from_document(document)) for document in found]

    async def find_many(self, turn_ids: Sequence[TurnId]) -> list[TurnRecord]:
        """The records of these turns that exist, in one read."""
        if not turn_ids:
            return []
        found = await self._collection.find_many(
            {"_id": {"$in": [turn_id.value for turn_id in turn_ids]}},
            sort=[("_id", SortDirection.ASCENDING)],
            limit=None,
        )
        return [_record(StoredTurn.from_document(document)) for document in found]


def _same_revision(read: TurnRecord) -> Document:
    """Matches the record as `read` saw it; one in an older shape has no revision."""
    return _OLDER_SHAPE if read.revision is None else {"revision": read.revision}


def _update(read: TurnRecord, written: TurnRecord) -> Document:
    """The fields `written` changes from `read`; every field for a record stored in an older
    shape, which this write upgrades."""
    before = {} if read.revision is None else _stored(read).to_document()
    after = _stored(written).to_document()
    changed = {key: value for key, value in after.items() if before.get(key, after) != value}
    changed.pop("_id", None)
    if read.revision is not None:
        return {"$set": changed}
    return {"$set": changed, "$unset": {"recorded_run": ""}}


def _record(stored: StoredTurn) -> TurnRecord:
    kept = stored.completion if stored.completion is not None else stored.recorded_run
    return TurnRecord(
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
        lease_token=FencingToken(stored.lease_token) if stored.lease_token is not None else None,
        lease_expires_at=stored.lease_expires_at,
        revision=stored.revision if stored.turn_record_version >= TURN_RECORD_VERSION else None,
        completion=_completion(kept),
        last_start=stored.last_start,
        awaiting_approval=stored.awaiting_approval,
        pending_approval=(
            PendingToolApproval.model_validate(stored.pending_approval)
            if stored.awaiting_approval and stored.pending_approval is not None
            else None
        ),
        waiting_for_slot_since=stored.waiting_for_slot_since,
    )


def _completion(stored: dict[str, JsonValue] | None) -> TurnCompletion | None:
    if stored is None:
        return None
    if stored.get("kind") == "turn_finished":
        return TurnFinishedPayload.model_validate(stored)
    return ToolRunOutcome.model_validate(stored)


def _stored(turn: TurnRecord) -> StoredTurn:
    return StoredTurn(
        turn_id=turn.turn_id.value,
        thread_id=turn.thread_id.value,
        project_id=turn.project_id.value,
        request_entry=turn.request_entry,
        host=turn.host.value,
        state=turn.state,
        attempt=turn.attempt,
        connector_id=turn.connector_id.value if turn.connector_id is not None else None,
        session_key=turn.session_key.value if turn.session_key is not None else None,
        session_mode=turn.session_mode,
        runs_on_server=turn.runs_on_server,
        created_at=turn.created_at,
        dispatched_at=turn.dispatched_at,
        accepted_at=turn.accepted_at,
        finished_entry=turn.finished_entry,
        cancel_reason=turn.cancel_reason,
        updated_at=turn.updated_at,
        lease_token=turn.lease_token.value if turn.lease_token is not None else None,
        lease_expires_at=turn.lease_expires_at,
        turn_record_version=TURN_RECORD_VERSION,
        revision=turn.revision,
        completion=(
            turn.completion.model_dump(mode="json") if turn.completion is not None else None
        ),
        last_start=turn.last_start,
        awaiting_approval=turn.awaiting_approval,
        pending_approval=(
            turn.pending_approval.model_dump(mode="json")
            if turn.pending_approval is not None
            else None
        ),
        waiting_for_slot_since=turn.waiting_for_slot_since,
    )
