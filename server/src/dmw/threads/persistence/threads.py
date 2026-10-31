"""`threads_threads`: what never changes about a Thread, and a projection of its log.

The insert of an entry is the commit point (T-1). Fields derived from the log are a
projection written afterwards and tagged with the entry number they reflect
(`projected_through`); a write only moves it forward, so a crash leaves it behind, never
ahead, and a reader who needs it current folds the missing entries.

`last_entry_number` and `last_entry_at` move forward with every append (`note_appended`),
so the Thread list knows the newest entry without folding (Q-61). The status fields
(`thread_projection.projection_fields`) change only through entries after which the runner
writes the projection (messages, turns, human steps, hosting, Workflow events); tool calls,
step outputs and fork offers change none of them.

`revision` orders what readers show of a Thread (W-22): it moves in the same write as every
append, every projection write, and every change of a turn's record or the connector's
presence that the log does not show (`note_runtime_changed`). A reader reads it first, so
what it shows holds every change counted up to it.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import TYPE_CHECKING, Final, final

from pydantic import Field, JsonValue

from dmw.kernel.ids import ConnectorId, ItemId, ProjectId, ThreadId, UserId
from dmw.kernel.persistence.documents import (
    IndexDefinition,
    InsertOutcome,
    SortDirection,
    TextIndexDefinition,
)
from dmw.kernel.persistence.stored_documents import StoredDocument
from dmw.kernel.refs import ThreadEntryRef
from dmw.threads.domain.entries import EntryKind
from dmw.threads.domain.lifecycles import ThreadState
from dmw.threads.domain.placements import ThreadActivity
from dmw.threads.persistence.thread_projection import (
    PROJECTION_VERSION,
    StoredStep,
    StoredWorkflowResult,
    projection_fields,
    record_status,
)

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.kernel.persistence.documents import Document, DocumentCollection
    from dmw.kernel.persistence.ports import DatabaseConnection
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.domain.path_types import PathView
    from dmw.threads.domain.thread_status import FoldedStatus, FoldedStep

THREADS_COLLECTION_NAME: Final = "threads_threads"


class StoredThread(StoredDocument):
    thread_id: uuid.UUID = Field(alias="_id")
    project_id: uuid.UUID
    title: str
    parent: str | None
    """The fork point `<thread id>#<number>`, or `None` for a started Thread."""
    parent_thread_id: uuid.UUID | None
    first_own_number: int
    created_at: datetime
    created_by: uuid.UUID
    creation_key: str | None
    """The client's idempotency key of the start or fork."""
    projected_through: int
    state: ThreadState
    host: uuid.UUID
    attached_connector: uuid.UUID | None
    workflow: str | None
    open_turn_id: uuid.UUID | None
    open_human_step_entry: int | None
    last_turn_failed: bool
    """The last finished turn failed, and no turn was requested since."""
    workflow_step_failed: bool
    last_entry_number: int
    """The newest entry's number on the path, whether or not projected yet."""
    last_entry_at: datetime
    subject: str | None = None
    latest_turn_requested_at: datetime | None = None
    latest_turn_finished_at: datetime | None = None
    latest_person_written_at: datetime | None = None
    """A person's message or answer: T3 Code's "user-authored message" (F44's list order)."""
    start_intent: dict[str, JsonValue] | None = None
    """A start's entry 1 (`thread_started`) as the start meant it, written with the record so
    a start cut off before its first entry is completed as it was meant (BA15D-01); `None`
    for a fork, or a record from before starts kept it."""
    edited_item: str | None = None
    """What an "Edit an item" Thread edits, as its start named it (ADR-0031 D2); `None` for
    any other Thread. Its list line is filed under that item."""
    revision: int = 0
    projection_version: int = 0
    """`thread_projection.PROJECTION_VERSION` when the status fields were written."""
    workflow_active: bool = False
    workflow_completed: bool = False
    open_turn_step_key: str | None = None
    open_run_steps: dict[str, str | None] = Field(default_factory=dict)
    """Each open tool run an agent asked for → the step of its agent turn (W2-6)."""
    open_human_step_key: str | None = None
    current_step: StoredStep | None = None
    workflow_result: StoredWorkflowResult | None = None


@dataclass(frozen=True, slots=True)
class ThreadRecord:
    thread_id: ThreadId
    project_id: ProjectId
    title: str
    parent: ThreadEntryRef | None
    first_own_number: int
    created_at: datetime
    created_by: UserId
    projected_through: int
    state: ThreadState
    host: UserId
    attached_connector: ConnectorId | None
    workflow: str | None
    open_turn_id: uuid.UUID | None
    open_human_step_entry: int | None
    last_turn_failed: bool
    workflow_step_failed: bool
    last_entry_number: int
    last_entry_at: datetime
    subject: str | None = None
    latest_turn_requested_at: datetime | None = None
    latest_turn_finished_at: datetime | None = None
    latest_person_written_at: datetime | None = None
    edited_item: str | None = None
    revision: int = 0
    workflow_active: bool = False
    workflow_completed: bool = False
    open_turn_step_key: str | None = None
    open_run_steps: Mapping[str, str | None] = field(default_factory=dict)
    open_human_step_key: str | None = None
    current_step: FoldedStep | None = None
    workflow_result: StoredWorkflowResult | None = None

    @property
    def folded(self) -> FoldedStatus:
        """The status its projection holds, through `projected_through`."""
        return record_status(self)

    def activity(self, *, turn_awaits_approval: bool) -> ThreadActivity:
        """What it does now, as its projection has it: settling and snoozing ask (F44)."""
        return ThreadActivity(
            working=self.open_turn_id is not None and not turn_awaits_approval,
            asks_for_input=self.open_human_step_entry is not None,
        )

    @classmethod
    def of(cls, stored: StoredThread) -> ThreadRecord:
        return cls(
            thread_id=ThreadId(stored.thread_id),
            project_id=ProjectId(stored.project_id),
            title=stored.title,
            parent=ThreadEntryRef.parse(stored.parent) if stored.parent is not None else None,
            first_own_number=stored.first_own_number,
            created_at=stored.created_at,
            created_by=UserId(stored.created_by),
            projected_through=stored.projected_through,
            state=stored.state,
            host=UserId(stored.host),
            attached_connector=(
                ConnectorId(stored.attached_connector)
                if stored.attached_connector is not None
                else None
            ),
            workflow=stored.workflow,
            subject=stored.subject,
            open_turn_id=stored.open_turn_id,
            open_human_step_entry=stored.open_human_step_entry,
            last_turn_failed=stored.last_turn_failed,
            workflow_step_failed=stored.workflow_step_failed,
            last_entry_number=max(stored.last_entry_number, stored.projected_through),
            last_entry_at=stored.last_entry_at,
            latest_turn_requested_at=stored.latest_turn_requested_at,
            latest_turn_finished_at=stored.latest_turn_finished_at,
            latest_person_written_at=stored.latest_person_written_at,
            edited_item=stored.edited_item,
            revision=stored.revision,
            workflow_active=stored.workflow_active,
            workflow_completed=stored.workflow_completed,
            open_turn_step_key=stored.open_turn_step_key,
            open_run_steps=stored.open_run_steps,
            open_human_step_key=stored.open_human_step_key,
            current_step=stored.current_step.folded() if stored.current_step else None,
            workflow_result=stored.workflow_result,
        )

    @property
    def quiet_position(self) -> QuietPosition:
        """Where it stands in `quiet_page`'s order."""
        return QuietPosition(last_entry_at=self.last_entry_at, thread_id=self.thread_id)


@dataclass(frozen=True, slots=True, kw_only=True)
class QuietPosition:
    """A place in `quiet_page`'s order: oldest newest entry first, then by ID."""

    last_entry_at: datetime
    thread_id: ThreadId


@final
class ThreadRepository:
    __slots__ = ("_collection",)

    def __init__(self, connection: DatabaseConnection) -> None:
        self._collection: DocumentCollection = connection.document_collection(
            THREADS_COLLECTION_NAME
        )

    async def ensure_indexes(self) -> None:
        await self._collection.ensure_indexes(
            [
                IndexDefinition(
                    name="creator_key_unique",
                    keys=(
                        ("created_by", SortDirection.ASCENDING),
                        ("creation_key", SortDirection.ASCENDING),
                    ),
                    unique=True,
                    partial_filter={"creation_key": {"$type": "string"}},
                ),
                IndexDefinition(
                    name="parent_thread",
                    keys=(("parent_thread_id", SortDirection.ASCENDING),),
                ),
                IndexDefinition(
                    name="project_recent",
                    keys=(
                        ("project_id", SortDirection.ASCENDING),
                        ("last_entry_at", SortDirection.DESCENDING),
                    ),
                ),
                IndexDefinition(
                    # The Workflows started most recently (`recent_workflow_items`).
                    name="project_started",
                    keys=(
                        ("project_id", SortDirection.ASCENDING),
                        ("created_at", SortDirection.DESCENDING),
                    ),
                ),
                IndexDefinition(
                    # Auto-settle's pages (`quiet_page`): oldest first, in a stable order.
                    name="project_quiet",
                    keys=(
                        ("project_id", SortDirection.ASCENDING),
                        ("last_entry_at", SortDirection.ASCENDING),
                        ("_id", SortDirection.ASCENDING),
                    ),
                ),
                IndexDefinition(
                    name="connector_state",
                    keys=(
                        ("attached_connector", SortDirection.ASCENDING),
                        ("state", SortDirection.ASCENDING),
                    ),
                ),
                TextIndexDefinition(name="title_text", fields=("title",)),
            ]
        )

    async def insert(self, stored: StoredThread) -> InsertOutcome:
        return await self._collection.insert_one(stored.to_document())

    async def find(self, thread_id: ThreadId) -> ThreadRecord | None:
        found = await self._collection.find_one({"_id": thread_id.value})
        return ThreadRecord.of(StoredThread.from_document(found)) if found is not None else None

    async def find_many(self, thread_ids: Sequence[ThreadId]) -> list[ThreadRecord]:
        """The records of these Threads that exist, in one read."""
        if not thread_ids:
            return []
        found = await self._collection.find_many(
            {"_id": {"$in": [thread_id.value for thread_id in thread_ids]}},
            sort=[("_id", SortDirection.ASCENDING)],
            limit=None,
        )
        return [ThreadRecord.of(StoredThread.from_document(document)) for document in found]

    async def start_intent(self, thread_id: ThreadId) -> dict[str, JsonValue] | None:
        """The start the record was written for (`StoredThread.start_intent`)."""
        found = await self._collection.find_one({"_id": thread_id.value})
        return StoredThread.from_document(found).start_intent if found is not None else None

    async def find_by_creation_key(self, created_by: UserId, key: str) -> ThreadRecord | None:
        found = await self._collection.find_one(
            {"created_by": created_by.value, "creation_key": key}
        )
        return ThreadRecord.of(StoredThread.from_document(found)) if found is not None else None

    async def note_appended(self, thread_id: ThreadId, entry: ThreadEntry) -> None:
        """Move the newest entry's number and time forward, and the time of its kind of
        activity (`activity_field`); never back."""
        moved: dict[str, object] = {"last_entry_number": entry.number, "last_entry_at": entry.at}
        field = activity_field(entry)
        if field is not None:
            moved[field] = entry.at
        await self._collection.update_one(
            {"_id": thread_id.value}, {"$max": moved, "$inc": {"revision": 1}}
        )

    async def note_runtime_changed(self, thread_id: ThreadId) -> None:
        """A turn's record or the connector's presence changed what the Thread shows, with
        no entry (`ThreadStateChanged`): readers after this see a newer revision."""
        await self._collection.update_one({"_id": thread_id.value}, {"$inc": {"revision": 1}})

    async def project(
        self, view: PathView, folded: FoldedStatus, *, last_entry_at: datetime
    ) -> bool:
        """Write the projection of `view`, unless a newer one is stored already, or one as new
        in the current shape (`PROJECTION_VERSION`); True if this write moved it forward."""
        through = folded.through_entry
        return await self._collection.update_one(
            {
                "_id": uuid.UUID(view.thread_id),
                "$or": [
                    {"projected_through": {"$lt": through}},
                    {
                        "projected_through": through,
                        # Also a record from before the field: `$lt` matches no missing field.
                        "projection_version": {"$not": {"$gte": PROJECTION_VERSION}},
                    },
                ],
            },
            {
                "$set": projection_fields(view, folded),
                "$max": {"last_entry_number": through, "last_entry_at": last_entry_at},
                "$inc": {"revision": 1},
            },
        )

    async def list_projected_before(self, version: int) -> list[ThreadId]:
        """The Threads whose status fields an older shape wrote, open ones first."""
        found = await self._collection.find_many(
            {"projection_version": {"$not": {"$gte": version}}},
            sort=[("state", SortDirection.DESCENDING), ("_id", SortDirection.ASCENDING)],
            limit=None,
            fields=("_id",),
        )
        return [ThreadId.parse(str(document["_id"])) for document in found]

    async def list_of_project(self, project_id: ProjectId, *, limit: int) -> list[ThreadRecord]:
        found = await self._collection.find_many(
            {"project_id": project_id.value},
            sort=[("last_entry_at", SortDirection.DESCENDING)],
            limit=limit,
        )
        return [ThreadRecord.of(StoredThread.from_document(document)) for document in found]

    async def recent_workflow_items(
        self, project_id: ProjectId, among: frozenset[ItemId], *, limit: int
    ) -> list[ItemId]:
        """Of the Workflow items `among`, those the project's Threads were started from,
        newest start first, each once, up to `limit`: forks and free Threads start none. One
        read per item found, each among the items still left, so neither many starts of one
        Workflow nor other Threads hide another."""
        left = {str(item) for item in among}
        found: list[ItemId] = []
        while left and len(found) < limit:
            latest = await self._collection.find_many(
                {
                    "project_id": project_id.value,
                    "parent_thread_id": None,
                    "workflow": {"$regex": f"^(?:{'|'.join(map(re.escape, sorted(left)))})@"},
                },
                sort=[("created_at", SortDirection.DESCENDING)],
                limit=1,
                fields=("workflow",),
            )
            if not latest:
                break
            item = str(latest[0]["workflow"]).split("@", 1)[0]
            found.append(ItemId.parse(item))
            left.discard(item)
        return found

    async def quiet_page(
        self,
        project_id: ProjectId,
        *,
        before: datetime,
        after: QuietPosition | None,
        limit: int,
    ) -> list[ThreadRecord]:
        """Up to `limit` of the project's Threads that ask no one for input and whose newest
        entry is older than `before`, oldest first, after `after`: auto-settle's candidates
        (F69), read a page at a time. One with an open turn stays a candidate: a turn waiting
        for its tool's approval is not work (TR-B1-01), and only its record says so; the
        settle checks that and the folded log."""
        query: Document = {
            "project_id": project_id.value,
            "last_entry_at": {"$lt": before},
            "open_human_step_entry": None,
        }
        if after is not None:
            query["$or"] = [
                {"last_entry_at": {"$gt": after.last_entry_at}},
                {"last_entry_at": after.last_entry_at, "_id": {"$gt": after.thread_id.value}},
            ]
        found = await self._collection.find_many(
            query,
            sort=[("last_entry_at", SortDirection.ASCENDING), ("_id", SortDirection.ASCENDING)],
            limit=limit,
        )
        return [ThreadRecord.of(StoredThread.from_document(document)) for document in found]

    async def list_forks_of(self, thread_id: ThreadId) -> list[ThreadRecord]:
        found = await self._collection.find_many(
            {"parent_thread_id": thread_id.value},
            sort=[("created_at", SortDirection.ASCENDING)],
            limit=None,
        )
        return [ThreadRecord.of(StoredThread.from_document(document)) for document in found]

    async def list_in_state(self, state: ThreadState) -> list[ThreadRecord]:
        found = await self._collection.find_many(
            {"state": state.value}, sort=[("_id", SortDirection.ASCENDING)], limit=None
        )
        return [ThreadRecord.of(StoredThread.from_document(document)) for document in found]

    async def list_not_closed(self) -> list[ThreadRecord]:
        found = await self._collection.find_many(
            {"state": {"$ne": ThreadState.CLOSED.value}},
            sort=[("_id", SortDirection.ASCENDING)],
            limit=None,
        )
        return [ThreadRecord.of(StoredThread.from_document(document)) for document in found]

    async def list_attached_to(
        self, connector_id: ConnectorId, states: Sequence[ThreadState]
    ) -> list[ThreadRecord]:
        found = await self._collection.find_many(
            {
                "attached_connector": connector_id.value,
                "state": {"$in": [state.value for state in states]},
            },
            sort=[("_id", SortDirection.ASCENDING)],
            limit=None,
        )
        return [ThreadRecord.of(StoredThread.from_document(document)) for document in found]

    async def search_titles(
        self,
        project_ids: Sequence[ProjectId],
        query: str,
        *,
        limit: int,
        offset: int = 0,
        exclude_thread: ThreadId | None = None,
    ) -> list[ThreadRecord]:
        found = await self._collection.find_text(
            query,
            _search_filter(project_ids, exclude_thread),
            limit=limit,
            offset=offset,
        )
        return [ThreadRecord.of(StoredThread.from_document(document)) for document in found]

    async def count_title_matches(
        self, project_ids: Sequence[ProjectId], query: str, *, exclude_thread: ThreadId | None
    ) -> int:
        return await self._collection.count(
            {**_search_filter(project_ids, exclude_thread), "$text": {"$search": query}}
        )


def _search_filter(
    project_ids: Sequence[ProjectId], excluded: ThreadId | None
) -> dict[str, object]:
    filters: dict[str, object] = {
        "project_id": {"$in": [project_id.value for project_id in project_ids]}
    }
    if excluded is not None:
        filters["_id"] = {"$ne": excluded.value}
    return filters


def activity_field(entry: ThreadEntry) -> str | None:
    """Which of the Thread list's activity times an entry moves (F44, T3 Code's orders): a turn
    requested or finished, or something a person wrote. Others move only the newest entry."""
    match entry.kind:
        case EntryKind.TURN_REQUESTED | EntryKind.TOOL_TURN_REQUESTED:
            return "latest_turn_requested_at"
        case EntryKind.TURN_FINISHED | EntryKind.TOOL_TURN_FINISHED:
            return "latest_turn_finished_at"
        case EntryKind.MESSAGE | EntryKind.HUMAN_INPUT if entry.author.kind == "user":
            return "latest_person_written_at"
        case _:
            return None
