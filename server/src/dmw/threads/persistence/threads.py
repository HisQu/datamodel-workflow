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
from typing import TYPE_CHECKING, Final, final

from dmw.kernel.ids import ConnectorId, ItemId, ProjectId, ThreadId, UserId
from dmw.kernel.persistence.documents import (
    IndexDefinition,
    InsertOutcome,
    SortDirection,
    TextIndexDefinition,
)
from dmw.threads.domain.entries import EntryKind
from dmw.threads.domain.lifecycles import ThreadState
from dmw.threads.persistence.thread_projection import PROJECTION_VERSION, projection_fields
from dmw.threads.persistence.thread_records import (
    QuietPosition,
    StoredThread,
    ThreadRecord,
    run_scope_query,
)

if TYPE_CHECKING:
    from collections.abc import Sequence
    from datetime import datetime

    from pydantic import JsonValue

    from dmw.kernel.persistence.documents import Document, DocumentCollection
    from dmw.kernel.persistence.ports import DatabaseConnection
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.domain.path_types import PathView
    from dmw.threads.domain.run_scope import RunScope
    from dmw.threads.domain.thread_status import FoldedStatus

THREADS_COLLECTION_NAME: Final = "threads_threads"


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

    async def list_of_project(
        self,
        project_id: ProjectId,
        *,
        runs: RunScope,
        limit: int,
        following: ItemId | None = None,
    ) -> list[ThreadRecord]:
        """The project's Threads `runs` covers, most recently active first; with `following`,
        only those that follow that Workflow now (`_following`)."""
        found = await self._collection.find_many(
            _following(project_id, following, runs),
            sort=[("last_entry_at", SortDirection.DESCENDING)],
            limit=limit,
        )
        return [ThreadRecord.of(StoredThread.from_document(document)) for document in found]

    async def count_following(
        self, project_id: ProjectId, workflow: ItemId, *, runs: RunScope
    ) -> int:
        """Of the project's Threads that `runs` covers, how many follow `workflow` now."""
        return await self._collection.count(_following(project_id, workflow, runs))

    async def count_runs(
        self,
        project_id: ProjectId,
        *,
        completed_only: bool = False,
        among: Sequence[uuid.UUID] | None = None,
    ) -> int:
        """How many of the project's Threads are Runs: their projection names a Workflow,
        whether they follow it now or ended it (forks and batch items are Threads too). With
        `completed_only`, those that completed it; with `among`, only those Threads."""
        query: Document = {"project_id": project_id.value, "workflow": {"$type": "string"}}
        if completed_only:
            query["workflow_completed"] = True
        if among is not None:
            query["_id"] = {"$in": list(among)}
        return await self._collection.count(query)

    async def recent_workflow_items(
        self, project_id: ProjectId, among: frozenset[ItemId], *, runs: RunScope, limit: int
    ) -> list[ItemId]:
        """Of the Workflow items `among`, those the project's Threads `runs` covers were started
        from, newest start first, each once, up to `limit`: forks and free Threads start none. One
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
                    **run_scope_query(runs, run_field="_id"),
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
        settle checks that and the folded log. A closed Run asks no one, whatever request it
        left open (`thread_activity`). A start or import cut off before its first entry is none:
        it has no log to settle by (a fork counts from its fork point, so it is never at 0)."""
        asks_no_one: list[Document] = [
            {"open_human_step_entry": None},
            {"state": ThreadState.CLOSED.value},
        ]
        conditions: list[Document] = [{"$or": asks_no_one}]
        if after is not None:
            conditions.append(
                {
                    "$or": [
                        {"last_entry_at": {"$gt": after.last_entry_at}},
                        {
                            "last_entry_at": after.last_entry_at,
                            "_id": {"$gt": after.thread_id.value},
                        },
                    ]
                }
            )
        query: Document = {
            "project_id": project_id.value,
            "last_entry_at": {"$lt": before},
            "last_entry_number": {"$gt": 0},
            "$and": conditions,
        }
        found = await self._collection.find_many(
            query,
            sort=[("last_entry_at", SortDirection.ASCENDING), ("_id", SortDirection.ASCENDING)],
            limit=limit,
        )
        return [ThreadRecord.of(StoredThread.from_document(document)) for document in found]

    async def list_forks_of(self, thread_id: ThreadId, *, runs: RunScope) -> list[ThreadRecord]:
        found = await self._collection.find_many(
            {"parent_thread_id": thread_id.value, **run_scope_query(runs, run_field="_id")},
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

    async def taken_part_in(
        self, project_ids: Sequence[ProjectId], reader: UserId
    ) -> frozenset[ThreadId]:
        """The projects' Threads the reader started or hosts."""
        found = await self._collection.find_many(
            {
                "project_id": {"$in": [project_id.value for project_id in project_ids]},
                "$or": [{"created_by": reader.value}, {"host": reader.value}],
            },
            sort=[("_id", SortDirection.ASCENDING)],
            limit=None,
            fields=("_id",),
        )
        return frozenset(ThreadId.parse(str(document["_id"])) for document in found)

    async def search_titles(
        self,
        runs: RunScope,
        query: str,
        *,
        limit: int,
        offset: int = 0,
        exclude_thread: ThreadId | None = None,
    ) -> list[ThreadRecord]:
        found = await self._collection.find_text(
            query,
            _search_filter(runs, exclude_thread),
            limit=limit,
            offset=offset,
        )
        return [ThreadRecord.of(StoredThread.from_document(document)) for document in found]

    async def count_title_matches(
        self, runs: RunScope, query: str, *, exclude_thread: ThreadId | None
    ) -> int:
        return await self._collection.count(
            {**_search_filter(runs, exclude_thread), "$text": {"$search": query}}
        )


def _search_filter(runs: RunScope, excluded: ThreadId | None) -> dict[str, object]:
    filters: dict[str, object] = run_scope_query(runs, run_field="_id")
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


def _following(project_id: ProjectId, workflow: ItemId | None, runs: RunScope) -> Document:
    """The project's Threads `runs` covers; with `workflow`, those whose projection follows it
    now, at any of its versions: one that switched away (F126) or ended its Workflow does not
    (#192). The list and the count both read it, so they hold the same Runs."""
    query: Document = {"project_id": project_id.value}
    if workflow is not None:
        query["workflow"] = {"$regex": f"^{re.escape(str(workflow))}@"}
        query["workflow_active"] = True
    return {"$and": [query, run_scope_query(runs, run_field="_id")]}
