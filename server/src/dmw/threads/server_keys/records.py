"""`threads_server_keys` and `threads_server_key_grants` (provider-routes.md, Owns).

A server key keeps its API key only sealed (base64 of the vault's nonce and ciphertext);
revoking it deletes the ciphertext. A grant keeps its server host's device key sealed and
its budget counters for the current period. States move along their machines by
conditional updates on the state the writer read; the budget moves by conditional `$inc`,
so two turns cannot both take the last calls.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, final

from pydantic import ValidationError

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.persistence.documents import IndexDefinition, InsertOutcome, SortDirection
from dmw.kernel.secret_vault.stored import StoredSealed
from dmw.threads.server_keys.grants import (
    GRANT_STATE_MACHINE,
    KEY_STATE_MACHINE,
    Budget,
    GrantEvent,
    GrantKind,
    GrantState,
    KeyEvent,
    KeyState,
    Reservation,
    reservation_fits,
)
from dmw.threads.server_keys.model import ServerKey, ServerKeyGrant

if TYPE_CHECKING:
    import uuid
    from datetime import datetime

    from dmw.kernel.persistence.documents import Document, DocumentCollection
    from dmw.kernel.persistence.ports import DatabaseConnection
    from dmw.threads.server_keys.grants import Settlement

KEYS_COLLECTION_NAME: Final = "threads_server_keys"
_OPEN_STATES: Final = [GrantState.ACTIVE.value, GrantState.SUSPENDED.value]
GRANTS_COLLECTION_NAME: Final = "threads_server_key_grants"


_SEALED_FIELD: Final = {ServerKey: "sealed", ServerKeyGrant: "device_key"}
"""Each record's one sealed secret, stored as base64 (`StoredSealed`)."""


def _document(record: ServerKey | ServerKeyGrant, id_field: str) -> Document:
    """The record as stored: its ID as `_id`, first, then its other fields."""
    fields = record.model_dump(mode="python")
    sealed_field = _SEALED_FIELD[type(record)]
    sealed = getattr(record, sealed_field)
    fields[sealed_field] = None if sealed is None else StoredSealed.of(sealed).to_document()
    return {"_id": fields.pop(id_field), **fields}


def _read[RecordT: (ServerKey, ServerKeyGrant)](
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


def _unchanged(read: ServerKeyGrant, current: ServerKeyGrant, period: str) -> bool:
    """The grant still has the revision read and counts `period`."""
    return current.revision == read.revision and current.usage.period == period


def _key(document: Document) -> ServerKey:
    return _read(ServerKey, "key_id", document)


def _grant(document: Document) -> ServerKeyGrant:
    return _read(ServerKeyGrant, "grant_id", document)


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

    async def change_flags(
        self, key: ServerKey, *, trial_allowed: bool, host_pays_allowed: bool
    ) -> bool:
        return await self._collection.update_one(
            {"_id": key.key_id, "state": KeyState.ACTIVE.value},
            {"$set": {"trial_allowed": trial_allowed, "host_pays_allowed": host_pays_allowed}},
        )

    async def revoke(self, key: ServerKey, now: datetime) -> bool:
        """Revoke and delete the ciphertext at once (PR-2)."""
        target = KEY_STATE_MACHINE.apply(key.state, KeyEvent.REVOKE)
        return await self._collection.update_one(
            {"_id": key.key_id, "state": key.state.value},
            {"$set": {"state": target.value, "sealed": None, "revoked_at": now}},
        )


@final
class MongoGrantRecords:
    __slots__ = ("_collection",)

    def __init__(self, connection: DatabaseConnection) -> None:
        self._collection: DocumentCollection = connection.document_collection(
            GRANTS_COLLECTION_NAME
        )

    async def ensure_indexes(self) -> None:
        await self._collection.ensure_indexes(
            [
                IndexDefinition(
                    name="open_grant_of_user",
                    keys=(("user_id", SortDirection.ASCENDING),),
                    unique=True,
                    partial_filter={
                        "state": {"$in": [GrantState.ACTIVE.value, GrantState.SUSPENDED.value]}
                    },
                ),
                IndexDefinition(
                    name="connector", keys=(("connector_id", SortDirection.ASCENDING),)
                ),
            ]
        )

    async def insert(self, grant: ServerKeyGrant) -> bool:
        return (
            await self._collection.insert_one(_document(grant, "grant_id"))
            is InsertOutcome.INSERTED
        )

    async def find(self, grant_id: uuid.UUID) -> ServerKeyGrant | None:
        found = await self._collection.find_one({"_id": grant_id})
        return _grant(found) if found is not None else None

    async def open_of_user(self, user_id: uuid.UUID) -> ServerKeyGrant | None:
        """The user's grant that is not revoked, if any."""
        found = await self._collection.find_one(
            {"user_id": user_id, "state": {"$in": _OPEN_STATES}}
        )
        return _grant(found) if found is not None else None

    async def open_pool(self) -> ServerKeyGrant | None:
        found = await self._collection.find_one(
            {"kind": GrantKind.POOL.value, "state": {"$in": _OPEN_STATES}}
        )
        return _grant(found) if found is not None else None

    async def of_connector(self, connector_id: uuid.UUID) -> ServerKeyGrant | None:
        found = await self._collection.find_one({"connector_id": connector_id})
        return _grant(found) if found is not None else None

    async def list_all(self) -> list[ServerKeyGrant]:
        found = await self._collection.find_many(
            {}, sort=(("issued_at", SortDirection.DESCENDING),), limit=None
        )
        return [_grant(document) for document in found]

    async def list_open(self) -> list[ServerKeyGrant]:
        found = await self._collection.find_many(
            {"state": {"$ne": GrantState.REVOKED.value}},
            sort=(("issued_at", SortDirection.ASCENDING),),
            limit=None,
        )
        return [_grant(document) for document in found]

    async def transition(
        self, grant: ServerKeyGrant, event: GrantEvent, now: datetime
    ) -> ServerKeyGrant | None:
        target = GRANT_STATE_MACHINE.apply(grant.state, event)
        found = await self._collection.find_one_and_update(
            {"_id": grant.grant_id, "revision": grant.revision},
            {"$set": {"state": target.value, "updated_at": now}, "$inc": {"revision": 1}},
        )
        return _grant(found) if found is not None else None

    async def change_terms(
        self,
        grant: ServerKeyGrant,
        *,
        routes: list[str] | None,
        budget: Budget,
        expires_at: datetime | None,
        now: datetime,
    ) -> ServerKeyGrant | None:
        found = await self._collection.find_one_and_update(
            {"_id": grant.grant_id, "revision": grant.revision},
            {
                "$set": {
                    "routes": routes,
                    "budget_calls": budget.calls,
                    "budget_tokens": budget.tokens,
                    "expires_at": expires_at,
                    "updated_at": now,
                },
                "$inc": {"revision": 1},
            },
        )
        return _grant(found) if found is not None else None

    async def reserve(self, grant: ServerKeyGrant, period: str, calls: int) -> Reservation:
        """Reserve `calls` within the budget, in one conditional update on the revision read.
        A later period starts its counters first; a period only ever moves forward."""
        if period < grant.usage.period:
            return Reservation.GRANT_CHANGED
        if period != grant.usage.period:
            await self._collection.update_one(
                {"_id": grant.grant_id, "usage.period": grant.usage.period},
                {
                    "$set": {
                        "usage.period": period,
                        "usage.used_calls": 0,
                        "usage.used_tokens": 0,
                        "usage.unknown_calls": 0,
                    }
                },
            )
            current = await self.find(grant.grant_id)
            if current is None or not _unchanged(grant, current, period):
                return Reservation.GRANT_CHANGED
            grant = current
        if not reservation_fits(grant.budget(), grant.usage.usage(), calls):
            return await self._refused(grant, period)
        query: dict[str, object] = {
            "_id": grant.grant_id,
            "revision": grant.revision,
            "usage.period": period,
        }
        conditions: list[object] = []
        if grant.budget_calls is not None:
            conditions.append(
                {
                    "$lte": [
                        {"$add": ["$usage.used_calls", "$usage.reserved_calls", calls]},
                        grant.budget_calls,
                    ]
                }
            )
        if grant.budget_tokens is not None:
            conditions.append({"$lt": ["$usage.used_tokens", grant.budget_tokens]})
        if conditions:
            query["$expr"] = {"$and": conditions}
        if await self._collection.update_one(query, {"$inc": {"usage.reserved_calls": calls}}):
            return Reservation.RESERVED
        return await self._refused(grant, period)

    async def _refused(self, grant: ServerKeyGrant, period: str) -> Reservation:
        """Why a reservation on `grant` as read did not fit: the grant changed, or its
        budget, unchanged, does not allow it."""
        current = await self.find(grant.grant_id)
        if current is None or not _unchanged(grant, current, period):
            return Reservation.GRANT_CHANGED
        return Reservation.OVER_BUDGET

    async def settle(
        self, grant_id: uuid.UUID, *, reserved_calls: int, settlement: Settlement
    ) -> None:
        """Release a turn's reservation and count what it is charged."""
        await self._collection.update_one(
            {"_id": grant_id},
            {
                "$inc": {
                    "usage.reserved_calls": -reserved_calls,
                    "usage.used_calls": settlement.calls,
                    "usage.used_tokens": settlement.tokens,
                    "usage.unknown_calls": settlement.unknown_calls,
                }
            },
        )
