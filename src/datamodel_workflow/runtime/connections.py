"""Encrypted personal API credentials and owner-only connection metadata."""

from __future__ import annotations

from datetime import datetime, UTC
from typing import Any
from uuid import uuid4

from gta.capabilities import ProviderType
from gta.completion import Credentials
from datamodel_workflow.connections.models import (
    ConnectionMetadata,
    ConnectionUnavailable,
    CreateConnection,
)
from .connection_secrets import ConnectionKeyring

COLLECTION = "dmw_api_connections"


def _public(document: dict[str, Any]) -> ConnectionMetadata:
    return ConnectionMetadata(
        id=document["_id"],
        provider=document["provider"],
        label=document["label"],
        status=document["status"],
        created_at=document["created_at"],
        revoked_at=document.get("revoked_at"),
    )


class ConnectionService:
    def __init__(
        self,
        collection: Any,
        *,
        keyring: ConnectionKeyring | None = None,
        provider_base_urls: dict[ProviderType, str | None] | None = None,
    ) -> None:
        self.collection = collection
        self.keyring = keyring
        self.provider_base_urls = provider_base_urls or {}

    def _keyring(self) -> ConnectionKeyring:
        return self.keyring or ConnectionKeyring.from_environment()

    async def ensure_indexes(self) -> None:
        await self.collection.create_index([("owner_id", 1), ("status", 1)])

    async def create(self, owner_id: str, body: CreateConnection) -> ConnectionMetadata:
        connection_id = uuid4().hex
        now = datetime.now(UTC)
        sealed = self._keyring().encrypt(
            owner_id=owner_id,
            connection_id=connection_id,
            provider=body.provider,
            api_key=body.api_key.get_secret_value(),
        )
        document = {
            "_id": connection_id,
            "owner_id": owner_id,
            "provider": body.provider,
            "label": body.label.strip(),
            "status": "active",
            "created_at": now,
            "revoked_at": None,
            "secret": sealed,
        }
        await self.collection.insert_one(document)
        return _public(document)

    async def list_page(
        self,
        owner_id: str,
        *,
        after: str | None = None,
        limit: int = 100,
        status: str | None = None,
    ) -> tuple[tuple[ConnectionMetadata, ...], str | None]:
        query: dict[str, Any] = {"owner_id": owner_id}
        if status is not None:
            query["status"] = status
        if after:
            query["_id"] = {"$gt": after}
        cursor = (
            self.collection.find(query, {"secret": 0}).sort("_id", 1).limit(limit + 1)
        )
        rows = await cursor.to_list(length=limit + 1)
        items = tuple(_public(row) for row in rows[:limit])
        return items, items[-1].id if len(rows) > limit else None

    async def metadata(
        self, owner_id: str, connection_id: str
    ) -> ConnectionMetadata | None:
        document = await self.collection.find_one(
            {"_id": connection_id, "owner_id": owner_id},
            {"secret": 0},
        )
        return _public(document) if document is not None else None

    async def revoke(self, owner_id: str, connection_id: str) -> bool:
        result = await self.collection.update_one(
            {"_id": connection_id, "owner_id": owner_id, "status": "active"},
            {
                "$set": {"status": "revoked", "revoked_at": datetime.now(UTC)},
                "$unset": {"secret": ""},
            },
        )
        return bool(result.matched_count)

    async def credentials(
        self, owner_id: str, connection_id: str, provider: ProviderType
    ) -> Credentials:
        document = await self.collection.find_one(
            {
                "_id": connection_id,
                "owner_id": owner_id,
                "provider": provider,
                "status": "active",
            }
        )
        if document is None:
            raise ConnectionUnavailable(
                "connection_unavailable", code="connection.unavailable"
            )
        api_key = self._keyring().decrypt(
            owner_id=owner_id,
            connection_id=connection_id,
            provider=document["provider"],
            sealed=document.get("secret", {}),
        )
        return Credentials(
            api_key=api_key, base_url=self.provider_base_urls.get(provider)
        )
