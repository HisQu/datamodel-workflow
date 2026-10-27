"""`threads_server_keys` and `threads_server_key_grants` (provider-routes.md, Owns).

A server key keeps its API key only sealed (base64 of the vault's nonce and ciphertext);
revoking it deletes the ciphertext. A grant keeps its server host's device key sealed and
its budget counters for the current period. States move along their machines by
conditional updates on the state the writer read; the budget moves by conditional `$inc`,
so two turns cannot both take the last calls.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Final, final

from pydantic import Field, JsonValue

from dmw.kernel.persistence.documents import IndexDefinition, InsertOutcome, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument
from dmw.kernel.secret_vault import StoredSealed
from dmw.threads.server_keys.grants import (
    GRANT_STATE_MACHINE,
    KEY_STATE_MACHINE,
    Budget,
    GrantEvent,
    GrantKind,
    GrantState,
    GrantTerms,
    KeyEvent,
    KeyState,
    KeyTerms,
    Usage,
    reservation_fits,
)

if TYPE_CHECKING:
    from dmw.kernel.persistence.documents import DocumentCollection
    from dmw.kernel.persistence.ports import DatabaseConnection
    from dmw.threads.server_keys.grants import Settlement

KEYS_COLLECTION_NAME: Final = "threads_server_keys"
_OPEN_STATES: Final = [GrantState.ACTIVE.value, GrantState.SUSPENDED.value]
GRANTS_COLLECTION_NAME: Final = "threads_server_key_grants"


def server_key_associated_data(key_id: str) -> str:
    """Binds an API key's ciphertext to its server key record."""
    return f"dmw-server-key/1|{key_id}"


def device_key_associated_data(connector_id: str) -> str:
    """Binds a server host's device key to its connector."""
    return f"dmw-server-host/1|{connector_id}"


class StoredServerKey(StoredDocument):
    key_id: uuid.UUID = Field(alias="_id")
    route_id: str
    api: str
    """`openai`, `anthropic`, `gemini` or `openai_compatible` (the connector's `ApiKind`)."""
    base_url: str | None
    trial_allowed: bool
    host_pays_allowed: bool = False
    """The provider's terms allow a Thread's host to pay for others' turns on this key."""
    models: list[dict[str, JsonValue]]
    """`OfferedModel`s as GTA listed them when the key was added."""
    facts: list[dict[str, JsonValue]]
    """`CapabilityFact`s of the route and its models, from GTA's listing."""
    hint: str
    """The key's last four characters, as providers' consoles show them."""
    key_fingerprint: str
    sealed: StoredSealed | None
    """`None` once revoked: the ciphertext is gone."""
    state: KeyState
    added_by: uuid.UUID
    added_at: datetime
    revoked_at: datetime | None

    def terms(self) -> KeyTerms:
        return KeyTerms(
            route_id=self.route_id,
            state=self.state,
            trial_allowed=self.trial_allowed,
            host_pays_allowed=self.host_pays_allowed,
        )


class StoredUsage(StoredDocument):
    period: str
    used_calls: int
    used_tokens: int
    reserved_calls: int
    unknown_calls: int = 0
    """Of `used_calls`, those charged at a turn's reservation because its usage is unknown
    (Q-50), not reported; late usage can lower them (provider-loops PL-01)."""

    def usage(self) -> Usage:
        return Usage(
            period=self.period,
            used_calls=self.used_calls,
            used_tokens=self.used_tokens,
            reserved_calls=self.reserved_calls,
        )


class StoredGrant(StoredDocument):
    grant_id: uuid.UUID = Field(alias="_id")
    user_id: uuid.UUID | None
    """`None` for the pool."""
    kind: GrantKind
    state: GrantState
    routes: list[str] | None
    budget_calls: int | None
    budget_tokens: int | None
    expires_at: datetime | None
    connector_id: uuid.UUID | None
    """The user's server host; `None` for the pool, which hosts nothing."""
    device_key: StoredSealed | None
    device_public_key: str | None
    usage: StoredUsage
    issued_by: uuid.UUID
    issued_at: datetime
    updated_at: datetime
    revision: int

    def terms(self) -> GrantTerms:
        return GrantTerms(
            kind=self.kind,
            state=self.state,
            routes=frozenset(self.routes) if self.routes is not None else None,
            expires_at=self.expires_at,
        )

    def budget(self) -> Budget:
        return Budget(calls=self.budget_calls, tokens=self.budget_tokens)


@final
class ServerKeyRecords:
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

    async def insert(self, key: StoredServerKey) -> InsertOutcome:
        return await self._collection.insert_one(key.to_document())

    async def find(self, key_id: uuid.UUID) -> StoredServerKey | None:
        found = await self._collection.find_one({"_id": key_id})
        return StoredServerKey.from_document(found) if found is not None else None

    async def active_by_route(self, route_id: str) -> StoredServerKey | None:
        found = await self._collection.find_one(
            {"route_id": route_id, "state": KeyState.ACTIVE.value}
        )
        return StoredServerKey.from_document(found) if found is not None else None

    async def list_all(self) -> list[StoredServerKey]:
        found = await self._collection.find_many(
            {}, sort=(("added_at", SortDirection.DESCENDING),), limit=None
        )
        return [StoredServerKey.from_document(document) for document in found]

    async def change_flags(
        self, key: StoredServerKey, *, trial_allowed: bool, host_pays_allowed: bool
    ) -> bool:
        return await self._collection.update_one(
            {"_id": key.key_id, "state": KeyState.ACTIVE.value},
            {"$set": {"trial_allowed": trial_allowed, "host_pays_allowed": host_pays_allowed}},
        )

    async def revoke(self, key: StoredServerKey, now: datetime) -> bool:
        """Revoke and delete the ciphertext at once (PR-2)."""
        target = KEY_STATE_MACHINE.apply(key.state, KeyEvent.REVOKE)
        return await self._collection.update_one(
            {"_id": key.key_id, "state": key.state.value},
            {"$set": {"state": target.value, "sealed": None, "revoked_at": now}},
        )


@final
class GrantRecords:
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

    async def insert(self, grant: StoredGrant) -> InsertOutcome:
        return await self._collection.insert_one(grant.to_document())

    async def find(self, grant_id: uuid.UUID) -> StoredGrant | None:
        found = await self._collection.find_one({"_id": grant_id})
        return StoredGrant.from_document(found) if found is not None else None

    async def open_of_user(self, user_id: uuid.UUID) -> StoredGrant | None:
        """The user's grant that is not revoked, if any."""
        found = await self._collection.find_one(
            {"user_id": user_id, "state": {"$in": _OPEN_STATES}}
        )
        return StoredGrant.from_document(found) if found is not None else None

    async def open_pool(self) -> StoredGrant | None:
        found = await self._collection.find_one(
            {"kind": GrantKind.POOL.value, "state": {"$in": _OPEN_STATES}}
        )
        return StoredGrant.from_document(found) if found is not None else None

    async def of_connector(self, connector_id: uuid.UUID) -> StoredGrant | None:
        found = await self._collection.find_one({"connector_id": connector_id})
        return StoredGrant.from_document(found) if found is not None else None

    async def list_all(self) -> list[StoredGrant]:
        found = await self._collection.find_many(
            {}, sort=(("issued_at", SortDirection.DESCENDING),), limit=None
        )
        return [StoredGrant.from_document(document) for document in found]

    async def list_open(self) -> list[StoredGrant]:
        found = await self._collection.find_many(
            {"state": {"$ne": GrantState.REVOKED.value}},
            sort=(("issued_at", SortDirection.ASCENDING),),
            limit=None,
        )
        return [StoredGrant.from_document(document) for document in found]

    async def transition(
        self, grant: StoredGrant, event: GrantEvent, now: datetime
    ) -> StoredGrant | None:
        target = GRANT_STATE_MACHINE.apply(grant.state, event)
        found = await self._collection.find_one_and_update(
            {"_id": grant.grant_id, "revision": grant.revision},
            {"$set": {"state": target.value, "updated_at": now}, "$inc": {"revision": 1}},
        )
        return StoredGrant.from_document(found) if found is not None else None

    async def change_terms(
        self,
        grant: StoredGrant,
        *,
        routes: list[str] | None,
        budget: Budget,
        expires_at: datetime | None,
        now: datetime,
    ) -> StoredGrant | None:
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
        return StoredGrant.from_document(found) if found is not None else None

    async def reserve(self, grant: StoredGrant, period: str, calls: int) -> bool:
        """Reserve `calls` within the budget, in one conditional update; a new period
        starts its counters first. False when the budget does not allow it."""
        if grant.usage.period != period:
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
            if current is None:
                return False
            grant = current
        if not reservation_fits(grant.budget(), grant.usage.usage(), calls):
            return False
        query: dict[str, object] = {"_id": grant.grant_id, "usage.period": period}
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
        return await self._collection.update_one(query, {"$inc": {"usage.reserved_calls": calls}})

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
