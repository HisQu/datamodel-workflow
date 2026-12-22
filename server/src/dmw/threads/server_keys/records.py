"""`threads_server_keys` and `threads_server_hosts` (provider-routes.md, Owns).

A server key keeps its API key only sealed (base64 of the vault's nonce and ciphertext);
revoking it deletes the ciphertext. It keeps its budget counters for the current month,
which move by conditional `$inc` on the revision read, so two turns cannot both take the
last calls. A server host keeps one person's device key sealed.

`threads_server_key_grants`, the per-user grants and the pool retired on 2026-10-28
(MA-C4), is no longer read.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, final

from pydantic import ValidationError

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.persistence.documents import IndexDefinition, InsertOutcome, SortDirection
from dmw.kernel.secret_vault.stored import StoredSealed
from dmw.threads.server_keys.budgets import KEY_STATE_MACHINE, KeyEvent, KeyState, Reservation
from dmw.threads.server_keys.model import NO_USAGE, ServerHostRecord, ServerKey

if TYPE_CHECKING:
    import uuid
    from datetime import datetime

    from dmw.kernel.persistence.documents import Document, DocumentCollection
    from dmw.kernel.persistence.ports import DatabaseConnection
    from dmw.threads.server_keys.budgets import Budget, Settlement

KEYS_COLLECTION_NAME: Final = "threads_server_keys"
HOSTS_COLLECTION_NAME: Final = "threads_server_hosts"


_SEALED_FIELD: Final = {ServerKey: "sealed", ServerHostRecord: "device_key"}
"""Each record's one sealed secret, stored as base64 (`StoredSealed`)."""


def _document(record: ServerKey | ServerHostRecord, id_field: str) -> Document:
    """The record as stored: its ID as `_id`, first, then its other fields."""
    fields = record.model_dump(mode="python")
    sealed_field = _SEALED_FIELD[type(record)]
    sealed = getattr(record, sealed_field)
    fields[sealed_field] = None if sealed is None else StoredSealed.of(sealed).to_document()
    return {"_id": fields.pop(id_field), **fields}


def _read[RecordT: (ServerKey, ServerHostRecord)](
    model: type[RecordT], id_field: str, document: Document
) -> RecordT:
    fields = dict(document)
    fields[id_field] = fields.pop("_id")
    sealed_field = _SEALED_FIELD[model]
    stored = fields.get(sealed_field)
    if isinstance(stored, dict):
        fields[sealed_field] = StoredSealed.from_document(stored).sealed()
    try:
        return model.model_validate(fields)
    except ValidationError as error:
        raise DmwError(
            ErrorCode.INTERNAL_ERROR,
            f"A stored {model.__name__} does not match its schema.",
            details={"schema": model.__name__},
            cause=error,
        ) from error


def _key(document: Document) -> ServerKey:
    return _read(ServerKey, "key_id", document)


def _host(document: Document) -> ServerHostRecord:
    return _read(ServerHostRecord, "user_id", document)


def _unchanged(read: ServerKey, current: ServerKey, period: str) -> bool:
    """The key still has the revision read and counts `period`."""
    return current.revision == read.revision and current.usage.period == period


@final
class MongoServerKeyRecords:
    __slots__ = ("_collection",)

    def __init__(self, connection: DatabaseConnection) -> None:
        self._collection: DocumentCollection = connection.document_collection(KEYS_COLLECTION_NAME)

    async def ensure_indexes(self) -> None:
        await self._collection.ensure_indexes(
            [
                IndexDefinition(
                    name="active_route",
                    keys=(("route_id", SortDirection.ASCENDING),),
                    unique=True,
                    partial_filter={"state": KeyState.ACTIVE.value},
                )
            ]
        )
        # Keys stored before budgets moved onto them (28 Oct 2026) get their counters and
        # revision, which reservations and budget changes match on.
        await self._collection.update_many(
            {"revision": {"$exists": False}},
            {"$set": {"revision": 1, "usage": NO_USAGE.model_dump(mode="python")}},
        )

    async def insert(self, key: ServerKey) -> bool:
        return await self._collection.insert_one(_document(key, "key_id")) is InsertOutcome.INSERTED

    async def find(self, key_id: uuid.UUID) -> ServerKey | None:
        found = await self._collection.find_one({"_id": key_id})
        return _key(found) if found is not None else None

    async def active_by_route(self, route_id: str) -> ServerKey | None:
        found = await self._collection.find_one(
            {"route_id": route_id, "state": KeyState.ACTIVE.value}
        )
        return _key(found) if found is not None else None

    async def list_all(self) -> list[ServerKey]:
        found = await self._collection.find_many(
            {}, sort=(("added_at", SortDirection.DESCENDING),), limit=None
        )
        return [_key(document) for document in found]

    async def change_budget(self, key: ServerKey, budget: Budget) -> ServerKey | None:
        found = await self._collection.find_one_and_update(
            {"_id": key.key_id, "revision": key.revision, "state": KeyState.ACTIVE.value},
            {
                "$set": {"budget_calls": budget.calls, "budget_tokens": budget.tokens},
                "$inc": {"revision": 1},
            },
        )
        return _key(found) if found is not None else None

    async def revoke(self, key: ServerKey, now: datetime) -> bool:
        """Revoke and delete the ciphertext at once (PR-2)."""
        target = KEY_STATE_MACHINE.apply(key.state, KeyEvent.REVOKE)
        return await self._collection.update_one(
            {"_id": key.key_id, "state": key.state.value},
            {
                "$set": {"state": target.value, "sealed": None, "revoked_at": now},
                "$inc": {"revision": 1},
            },
        )

    async def reserve(self, key: ServerKey, period: str, calls: int) -> Reservation:
        """Reserve `calls` within the budget, in one conditional update on the revision read.
        A later period starts its counters first; a period only ever moves forward."""
        if period < key.usage.period:
            return Reservation.KEY_CHANGED
        if period != key.usage.period:
            await self._collection.update_one(
                {"_id": key.key_id, "usage.period": key.usage.period},
                {
                    "$set": {
                        "usage.period": period,
                        "usage.used_calls": 0,
                        "usage.used_tokens": 0,
                        "usage.unknown_calls": 0,
                    }
                },
            )
            current = await self.find(key.key_id)
            if current is None or not _unchanged(key, current, period):
                return Reservation.KEY_CHANGED
            key = current
        query: dict[str, object] = {
            "_id": key.key_id,
            "revision": key.revision,
            "usage.period": period,
        }
        conditions: list[object] = []
        if key.budget_calls is not None:
            conditions.append(
                {
                    "$lte": [
                        {"$add": ["$usage.used_calls", "$usage.reserved_calls", calls]},
                        key.budget_calls,
                    ]
                }
            )
        if key.budget_tokens is not None:
            conditions.append({"$lt": ["$usage.used_tokens", key.budget_tokens]})
        if conditions:
            query["$expr"] = {"$and": conditions}
        if await self._collection.update_one(query, {"$inc": {"usage.reserved_calls": calls}}):
            return Reservation.RESERVED
        current = await self.find(key.key_id)
        if current is None or not _unchanged(key, current, period):
            return Reservation.KEY_CHANGED
        return Reservation.OVER_BUDGET

    async def settle(
        self, key_id: uuid.UUID, *, reserved_calls: int, settlement: Settlement
    ) -> None:
        """Release a turn's reservation and count what it is charged."""
        await self._collection.update_one(
            {"_id": key_id},
            {
                "$inc": {
                    "usage.reserved_calls": -reserved_calls,
                    "usage.used_calls": settlement.calls,
                    "usage.used_tokens": settlement.tokens,
                    "usage.unknown_calls": settlement.unknown_calls,
                }
            },
        )


@final
class MongoServerHostRecords:
    __slots__ = ("_collection",)

    def __init__(self, connection: DatabaseConnection) -> None:
        self._collection: DocumentCollection = connection.document_collection(HOSTS_COLLECTION_NAME)

    async def ensure_indexes(self) -> None:
        await self._collection.ensure_indexes(
            [
                IndexDefinition(
                    name="connector",
                    keys=(("connector_id", SortDirection.ASCENDING),),
                    unique=True,
                )
            ]
        )

    async def insert(self, host: ServerHostRecord) -> bool:
        return (
            await self._collection.insert_one(_document(host, "user_id")) is InsertOutcome.INSERTED
        )

    async def of_connector(self, connector_id: uuid.UUID) -> ServerHostRecord | None:
        found = await self._collection.find_one({"connector_id": connector_id})
        return _host(found) if found is not None else None

    async def replace(self, host: ServerHostRecord, *, previous: uuid.UUID) -> bool:
        document = _document(host, "user_id")
        person = document.pop("_id")
        return await self._collection.update_one(
            {"_id": person, "connector_id": previous}, {"$set": document}
        )

    async def list_all(self) -> list[ServerHostRecord]:
        found = await self._collection.find_many(
            {}, sort=(("paired_at", SortDirection.ASCENDING),), limit=None
        )
        return [_host(document) for document in found]
