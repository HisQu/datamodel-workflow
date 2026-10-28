"""Where each person last ran a Thread they host (F55), so the automatic host is decided on the
server for every browser alike (BA12-02). Two records per person, kept apart so a run without
an LLM is remembered without erasing the LLM (Sol R3 S3):

- `threads_last_hosts`, the last LLM: the connector a Thread went live on with a route, the
  route and its permission profile;
- `threads_last_pcs`, the last PC: the connector a Thread went live on, with a route or none.

Written from the Thread log (`LastHostRecorder`), as they were at the entry that chose them. A
write sets the whole record, and only over one from an earlier entry (`_earlier`): by the
entries' times, and where the clock gave two entries the same millisecond, by Thread and entry
number, so the later entry of one Thread wins and two Threads tie the same way every time
(BA14-01).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, Final, final

from pydantic import Field

from dmw.kernel.ids import ConnectorId, UserId
from dmw.kernel.persistence.documents import InsertOutcome
from dmw.kernel.persistence.stored_documents import StoredDocument
from dmw.threads.protocol.turns import TurnRoute

if TYPE_CHECKING:
    from dmw.kernel.persistence.documents import Document, DocumentCollection
    from dmw.kernel.persistence.ports import DatabaseConnection
    from dmw.kernel.refs import ThreadEntryRef

LAST_HOSTS_COLLECTION_NAME: Final = "threads_last_hosts"
LAST_PCS_COLLECTION_NAME: Final = "threads_last_pcs"


@dataclass(frozen=True, slots=True, kw_only=True)
class LastHost:
    """The connector, route and permission profile a person last ran a Thread with."""

    connector_id: ConnectorId
    route: TurnRoute
    permission_profile: str


class StoredLastPc(StoredDocument):
    user_id: uuid.UUID = Field(alias="_id")
    connector_id: uuid.UUID
    at: datetime
    """When the entry that made it the last PC was appended."""
    thread_id: uuid.UUID
    entry_number: int


class StoredLastHost(StoredDocument):
    user_id: uuid.UUID = Field(alias="_id")
    connector_id: uuid.UUID
    route: TurnRoute
    permission_profile: str
    at: datetime
    """When the entry that made it the last host was appended."""
    thread_id: uuid.UUID
    entry_number: int
    """That entry: what orders two records whose entries share a millisecond."""


def _earlier(user_id: UserId, at: datetime, entry: ThreadEntryRef) -> Document:
    """The person's record, if its entry comes before `entry` at time `at`."""
    thread = entry.thread_id.value
    return {
        "_id": user_id.value,
        "$or": [
            {"at": {"$lt": at}},
            {"at": at, "thread_id": {"$lt": thread}},
            {"at": at, "thread_id": thread, "entry_number": {"$lt": entry.entry_number}},
        ],
    }


@final
class LastHostRepository:
    __slots__ = ("_collection", "_pcs")

    def __init__(self, connection: DatabaseConnection) -> None:
        self._collection: DocumentCollection = connection.document_collection(
            LAST_HOSTS_COLLECTION_NAME
        )
        self._pcs: DocumentCollection = connection.document_collection(LAST_PCS_COLLECTION_NAME)

    async def ensure_indexes(self) -> None:
        """Both keyed by the person's ID alone; no index of their own."""

    async def find_pc(self, user_id: UserId) -> ConnectorId | None:
        """The connector the person last ran a Thread on, with an LLM or without."""
        found = await self._pcs.find_one({"_id": user_id.value})
        return (
            None if found is None else ConnectorId(StoredLastPc.from_document(found).connector_id)
        )

    async def save_pc(
        self, user_id: UserId, connector_id: ConnectorId, *, at: datetime, entry: ThreadEntryRef
    ) -> None:
        """`connector_id` as the person's last PC, unless the record comes from a later entry."""
        stored = StoredLastPc(
            user_id=user_id.value,
            connector_id=connector_id.value,
            at=at,
            thread_id=entry.thread_id.value,
            entry_number=entry.entry_number,
        )
        await _save_latest(self._pcs, user_id, stored.to_document(), at=at, entry=entry)

    async def find(self, user_id: UserId) -> LastHost | None:
        found = await self._collection.find_one({"_id": user_id.value})
        if found is None:
            return None
        stored = StoredLastHost.from_document(found)
        return LastHost(
            connector_id=ConnectorId(stored.connector_id),
            route=stored.route,
            permission_profile=stored.permission_profile,
        )

    async def save(
        self, user_id: UserId, last: LastHost, *, at: datetime, entry: ThreadEntryRef
    ) -> None:
        """`last` as the person's last host, chosen by `entry` at `at`, unless the record
        already comes from a later entry: observations may arrive in either order."""
        stored = StoredLastHost(
            user_id=user_id.value,
            connector_id=last.connector_id.value,
            route=last.route,
            permission_profile=last.permission_profile,
            at=at,
            thread_id=entry.thread_id.value,
            entry_number=entry.entry_number,
        )
        await _save_latest(self._collection, user_id, stored.to_document(), at=at, entry=entry)


async def _save_latest(
    collection: DocumentCollection,
    user_id: UserId,
    document: Document,
    *,
    at: datetime,
    entry: ThreadEntryRef,
) -> None:
    """The person's record set to `document`, unless it already comes from a later entry."""
    fields = {name: value for name, value in document.items() if name != "_id"}
    earlier = _earlier(user_id, at, entry)
    if await collection.update_one(earlier, {"$set": fields}):
        return
    if await collection.insert_one(document) is InsertOutcome.DUPLICATE_KEY:
        await collection.update_one(earlier, {"$set": fields})
