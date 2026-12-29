"""The log's storage: `threads_entries` (threads.md T-1).

The unique index on (thread, number) is the sequencer: of two writers inserting the same
number, one wins and the other sees a duplicate key. The partial unique index on (thread,
idempotency key) makes a repeated write find the entry it made before. Entries are never
updated or deleted, so every read screens a recorded problem's agent words again (D-4):
connectors of 21 Oct to 15 Nov sent them unchecked.
"""

from __future__ import annotations

import re
import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Final, final

from pydantic import Field, JsonValue

from dmw.kernel.ids import ThreadId
from dmw.kernel.json_forms import JcsDigest, jcs_digest
from dmw.kernel.persistence.documents import IndexDefinition, SortDirection, TextIndexDefinition
from dmw.kernel.persistence.stored_documents import StoredDocument
from dmw.threads.domain.entries import ThreadEntry
from dmw.threads.domain.turn_entries import without_echoed_words
from dmw.threads.persistence.thread_records import run_scope_query

if TYPE_CHECKING:
    from collections.abc import Collection, Sequence

    from dmw.kernel.ids import ProjectId, TurnId, UserId
    from dmw.kernel.persistence.documents import Document, DocumentCollection, InsertOutcome
    from dmw.kernel.persistence.ports import DatabaseConnection
    from dmw.threads.domain.run_scope import RunScope
    from dmw.threads.screening import SecretScreening

ENTRIES_COLLECTION_NAME: Final = "threads_entries"


class StoredEntry(StoredDocument):
    entry_key: str = Field(alias="_id")
    """`<thread id>#<number>`: one document per entry number, whoever writes it."""
    thread_id: uuid.UUID
    number: int
    project_id: uuid.UUID
    kind: str
    at: datetime
    author: dict[str, JsonValue]
    payload: dict[str, JsonValue]
    idempotency_key: str | None
    payload_digest: JcsDigest
    search_text: str | None
    turn_id: uuid.UUID | None
    """Set for entries about one turn, to count its tool calls."""

    def screened(self, screening: SecretScreening) -> StoredEntry:
        """This entry with its problem as a Run may show it (`RecordedProblem.screened`)."""
        problem = self.payload.get("problem")
        if not isinstance(problem, dict):
            return self
        details, detail = problem.get("details"), problem.get("detail")
        if not isinstance(details, dict) or not isinstance(detail, str):
            return self
        screened = {
            **problem,
            "detail": without_echoed_words(detail),
            "details": screening.screen_agent_words(details),
        }
        if screened == problem:
            return self
        return self.model_copy(update={"payload": {**self.payload, "problem": screened}})

    def entry(self) -> ThreadEntry:
        return ThreadEntry.model_validate(
            {
                "thread_id": str(self.thread_id),
                "number": self.number,
                "at": self.at,
                "author": self.author,
                "payload": self.payload,
            }
        )


class StoredSearchEntry(StoredDocument):
    """Only search evidence crosses the port, not a matched entry's full payload."""

    entry_key: str = Field(alias="_id")
    thread_id: uuid.UUID
    number: int
    author: dict[str, JsonValue]
    at: datetime
    search_text: str | None


def payload_digest(entry: ThreadEntry) -> str:
    """What an idempotent write must repeat exactly: author and payload, not the time.
    Stored with each entry (`sha256-jcs:`, Q-133)."""
    return jcs_digest(
        {
            "author": entry.author.model_dump(mode="json"),
            "payload": entry.payload.model_dump(mode="json"),
        }
    )


def stored_entry(
    entry: ThreadEntry,
    *,
    project_id: ProjectId,
    idempotency_key: str | None,
    search_text: str | None,
    turn_id: TurnId | None,
) -> StoredEntry:
    return StoredEntry(
        entry_key=f"{entry.thread_id}#{entry.number}",
        thread_id=uuid.UUID(entry.thread_id),
        number=entry.number,
        project_id=project_id.value,
        kind=entry.payload.kind,
        at=entry.at,
        author=entry.author.model_dump(mode="json"),
        payload=entry.payload.model_dump(mode="json"),
        idempotency_key=idempotency_key,
        payload_digest=payload_digest(entry),
        search_text=search_text,
        turn_id=turn_id.value if turn_id is not None else None,
    )


@final
class EntryRepository:
    __slots__ = ("_collection", "_screening")

    def __init__(self, connection: DatabaseConnection, screening: SecretScreening) -> None:
        self._collection: DocumentCollection = connection.document_collection(
            ENTRIES_COLLECTION_NAME
        )
        self._screening = screening

    def _read(self, document: Document) -> StoredEntry:
        return StoredEntry.from_document(document).screened(self._screening)

    async def ensure_indexes(self) -> None:
        await self._collection.ensure_indexes(
            [
                IndexDefinition(
                    name="thread_number_unique",
                    keys=(
                        ("thread_id", SortDirection.ASCENDING),
                        ("number", SortDirection.ASCENDING),
                    ),
                    unique=True,
                ),
                IndexDefinition(
                    name="thread_idempotency_key_unique",
                    keys=(
                        ("thread_id", SortDirection.ASCENDING),
                        ("idempotency_key", SortDirection.ASCENDING),
                    ),
                    unique=True,
                    partial_filter={"idempotency_key": {"$type": "string"}},
                ),
                IndexDefinition(
                    name="turn_kind",
                    keys=(("turn_id", SortDirection.ASCENDING), ("kind", SortDirection.ASCENDING)),
                    partial_filter={"turn_id": {"$type": "binData"}},
                ),
                IndexDefinition(
                    name="person_writer",
                    keys=(
                        ("author.user_id", SortDirection.ASCENDING),
                        ("project_id", SortDirection.ASCENDING),
                        ("thread_id", SortDirection.ASCENDING),
                    ),
                    partial_filter={"author.user_id": {"$type": "string"}},
                ),
                TextIndexDefinition(name="search_text", fields=("search_text",)),
            ]
        )

    async def written_in(
        self, project_ids: Sequence[ProjectId], writer: UserId
    ) -> frozenset[ThreadId]:
        """The projects' Threads the person wrote an entry in."""
        return await self._written(
            writer, {"project_id": {"$in": [project_id.value for project_id in project_ids]}}
        )

    async def written_among(
        self, runs: Collection[tuple[ProjectId, ThreadId]], writer: UserId
    ) -> frozenset[ThreadId]:
        """Those of these Threads, each named with its project, the person wrote an entry in."""
        if not runs:
            return frozenset()
        pairs = [{"project_id": project.value, "thread_id": run.value} for project, run in runs]
        return await self._written(writer, {"$or": pairs})

    async def _written(self, writer: UserId, where: Document) -> frozenset[ThreadId]:
        found = await self._collection.find_many(
            {"author.user_id": str(writer), **where},
            sort=[("_id", SortDirection.ASCENDING)],
            limit=None,
            fields=("thread_id",),
        )
        return frozenset(ThreadId.parse(str(document["thread_id"])) for document in found)

    async def wrote_in(self, thread_id: ThreadId, project_id: ProjectId, writer: UserId) -> bool:
        """Whether the person wrote an entry in the Thread itself, not on its fork's path."""
        return bool(
            await self._collection.count(
                {
                    "author.user_id": str(writer),
                    "project_id": project_id.value,
                    "thread_id": thread_id.value,
                }
            )
        )

    async def last_number(self, thread_id: ThreadId) -> int | None:
        """The highest own entry number, read from the primary."""
        found = await self._collection.find_many(
            {"thread_id": thread_id.value},
            sort=[("number", SortDirection.DESCENDING)],
            limit=1,
        )
        return StoredEntry.from_document(found[0]).number if found else None

    async def insert(self, entry: StoredEntry) -> InsertOutcome:
        return await self._collection.insert_one(entry.to_document())

    async def find_by_key(self, thread_id: ThreadId, idempotency_key: str) -> StoredEntry | None:
        found = await self._collection.find_one(
            {"thread_id": thread_id.value, "idempotency_key": idempotency_key}
        )
        return self._read(found) if found is not None else None

    async def with_key_prefix(self, thread_id: ThreadId, prefix: str) -> list[StoredEntry]:
        """Own entries whose idempotency key starts with `prefix`, in order: an anchored
        prefix on the (thread, idempotency key) index, so the log itself is not read."""
        found = await self._collection.find_many(
            {
                "thread_id": thread_id.value,
                "idempotency_key": {"$type": "string", "$regex": f"^{re.escape(prefix)}"},
            },
            sort=[("number", SortDirection.ASCENDING)],
            limit=None,
        )
        return [self._read(document) for document in found]

    async def find(self, thread_id: ThreadId, number: int) -> StoredEntry | None:
        found = await self._collection.find_one({"thread_id": thread_id.value, "number": number})
        return self._read(found) if found is not None else None

    async def read_range(
        self, thread_id: ThreadId, *, after: int, up_to: int | None, limit: int | None
    ) -> list[StoredEntry]:
        """Own entries numbered after `after` and up to `up_to`, in order."""
        number_filter: dict[str, object] = {"$gt": after}
        if up_to is not None:
            number_filter["$lte"] = up_to
        found = await self._collection.find_many(
            {"thread_id": thread_id.value, "number": number_filter},
            sort=[("number", SortDirection.ASCENDING)],
            limit=limit,
        )
        return [self._read(document) for document in found]

    async def last_of_turn(self, turn_id: TurnId, kind: str) -> StoredEntry | None:
        found = await self._collection.find_many(
            {"turn_id": turn_id.value, "kind": kind},
            sort=[("number", SortDirection.DESCENDING)],
            limit=1,
        )
        return self._read(found[0]) if found else None

    async def count_of_turn(self, turn_id: TurnId, kind: str) -> int:
        return await self._collection.count({"turn_id": turn_id.value, "kind": kind})

    async def search(
        self,
        runs: RunScope,
        query: str,
        *,
        limit: int,
        offset: int = 0,
        exclude_thread: ThreadId | None = None,
    ) -> list[StoredSearchEntry]:
        """Entries whose search text matches, best first, without decoding their payloads."""
        filters: dict[str, object] = run_scope_query(runs, run_field="thread_id")
        if exclude_thread is not None:
            filters["thread_id"] = {"$ne": exclude_thread.value}
        found = await self._collection.find_text(
            query,
            filters,
            limit=limit,
            offset=offset,
            fields=("thread_id", "number", "author", "at", "search_text"),
        )
        return [StoredSearchEntry.from_document(document) for document in found]
