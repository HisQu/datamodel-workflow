"""`threads_last_hosts`: where each person last ran a Thread they host (F55), one record per
person, so the automatic host is decided on the server for every browser alike (BA12-02).

Written from the Thread log (`LastHostRecorder`): the connector the Thread went live on, its
route and its permission profile, as they were at the entry that chose them. A write sets the
whole record, and only over one from an earlier entry (`_earlier`): by the entries' times, and
where the clock gave two entries the same millisecond, by Thread and entry number, so the later
entry of one Thread wins and two Threads tie the same way every time (BA14-01).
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


@dataclass(frozen=True, slots=True, kw_only=True)
class LastHost:
    """The connector, route and permission profile a person last ran a Thread with."""

    connector_id: ConnectorId
    route: TurnRoute
    permission_profile: str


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
    __slots__ = ("_collection",)

    def __init__(self, connection: DatabaseConnection) -> None:
        self._collection: DocumentCollection = connection.document_collection(
            LAST_HOSTS_COLLECTION_NAME
        )

    async def ensure_indexes(self) -> None:
        """Keyed by the person's ID alone; no index of its own."""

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
        document = stored.to_document()
        fields = {name: value for name, value in document.items() if name != "_id"}
        earlier = _earlier(user_id, at, entry)
        if await self._collection.update_one(earlier, {"$set": fields}):
            return
        if await self._collection.insert_one(document) is InsertOutcome.DUPLICATE_KEY:
            await self._collection.update_one(earlier, {"$set": fields})
