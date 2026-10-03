"""Single-use pairing and revocable owner-bound device credentials."""

from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, UTC
from typing import Any
from uuid import uuid4

from pymongo import ReturnDocument

from datamodel_workflow.runners.config import RunnerPolicy
from .runner_dispatch import ClaimIsCurrent, DispatchStore, provider_ready


def _now() -> datetime:
    return datetime.now(UTC)


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def _public(
    document: dict[str, Any], *, now: datetime, policy: RunnerPolicy
) -> dict[str, Any]:
    last_seen = document.get("last_seen_at")
    providers = []
    for observed in document.get("reported_providers", []):
        ready = any(
            provider_ready(
                document,
                observed.get("provider", ""),
                model.get("id", ""),
                policy=policy,
                now=now,
            )
            for model in observed.get("models", [])
        )
        providers.append({**observed, "ready": ready})
    return {
        "id": document["_id"],
        "label": document["label"],
        "status": document["status"],
        "online": document["status"] == "active"
        and last_seen is not None
        and _utc(last_seen) >= now - policy.online_ttl,
        "ready": any(item["ready"] for item in providers),
        "created_at": document["created_at"],
        "last_seen_at": last_seen,
        "revoked_at": document.get("revoked_at"),
        "confirmation_expires_at": document.get("confirmation_expires_at"),
        "reported_providers": providers,
    }


class RunnerService:
    def __init__(
        self, database: Any, *, policy: RunnerPolicy, claim_is_current: ClaimIsCurrent
    ) -> None:
        self.pairings = database["dmw_runner_pairings"]
        self.devices = database["dmw_runner_devices"]
        self.policy = policy
        self.dispatch = DispatchStore(
            database, policy=policy, claim_is_current=claim_is_current
        )

    async def ensure_indexes(self) -> None:
        await self.pairings.create_index("code_hash", unique=True)
        # Authority grants outlive the short-lived code; never TTL-delete them.
        indexes = await self.pairings.index_information()
        if "expireAfterSeconds" in indexes.get("expires_at_1", {}):
            await self.pairings.drop_index("expires_at_1")
        await self.devices.create_index([("owner_id", 1), ("_id", 1)])
        await self.devices.create_index(
            "credential_hash",
            unique=True,
            partialFilterExpression={"credential_hash": {"$type": "string"}},
        )
        await self.dispatch.ensure_indexes()

    async def create_pairing(self, owner_id: str) -> dict[str, Any]:
        code = secrets.token_urlsafe(24)
        expires_at = _now() + timedelta(seconds=self.policy.pairing_ttl_seconds)
        previous = await self.pairings.find_one_and_update(
            {"_id": owner_id},
            {
                "$set": {
                    "owner_id": owner_id,
                    "attempt_id": uuid4().hex,
                    "code_hash": _digest(code),
                    "expires_at": expires_at,
                    "consumed_at": None,
                    "device_id": None,
                },
                "$setOnInsert": {"confirmed_devices": {}},
            },
            upsert=True,
            return_document=ReturnDocument.BEFORE,
        )
        if (
            previous is not None
            and previous.get("device_id") is not None
            and previous["device_id"] not in previous.get("confirmed_devices", {})
        ):
            await self.devices.update_one(
                {"_id": previous["device_id"], "status": "pending_confirmation"},
                {
                    "$set": {"status": "revoked", "revoked_at": _now()},
                    "$unset": {"credential_hash": ""},
                },
            )
        return {"code": code, "expires_at": expires_at}

    async def exchange(self, code: str, label: str) -> dict[str, Any] | None:
        """Consume first; if device insertion fails, issue a fresh pairing code.

        A failed insert never makes the consumed code reusable. This favors a
        recoverable extra setup step over issuing two credentials from one code.
        """
        now = _now()
        device_id = uuid4().hex
        challenge = secrets.token_urlsafe(24)
        pairing = await self.pairings.find_one_and_update(
            {
                "code_hash": _digest(code),
                "consumed_at": None,
                "expires_at": {"$gt": now},
            },
            {
                "$set": {
                    "consumed_at": now,
                    "device_id": device_id,
                    "challenge_hash": _digest(challenge),
                }
            },
            return_document=ReturnDocument.BEFORE,
        )
        if pairing is None:
            return None
        credential = secrets.token_urlsafe(32)
        await self.devices.insert_one(
            {
                "_id": device_id,
                "owner_id": pairing["owner_id"],
                "label": label,
                "credential_hash": _digest(credential),
                "status": "pending_confirmation",
                "pairing_attempt_id": pairing["attempt_id"],
                "challenge_hash": _digest(challenge),
                "confirmation_expires_at": pairing["expires_at"],
                "created_at": now,
                "last_seen_at": None,
                "revoked_at": None,
                "reported_providers": [],
            }
        )
        return {
            "device_id": device_id,
            "credential": credential,
            "status": "pending_confirmation",
            "confirmation_challenge": challenge,
            "confirmation_expires_at": pairing["expires_at"],
        }

    async def confirm(self, owner_id: str, device_id: str, challenge: str) -> bool:
        device = await self.devices.find_one({"_id": device_id, "owner_id": owner_id})
        challenge_hash = _digest(challenge)
        if device is None or device.get("challenge_hash") != challenge_hash:
            return False
        if device["status"] == "revoked":
            return False
        grant = f"confirmed_devices.{device_id}"
        authority = await self.pairings.find_one_and_update(
            {
                "_id": owner_id,
                "attempt_id": device["pairing_attempt_id"],
                "device_id": device_id,
                "challenge_hash": challenge_hash,
                "expires_at": {"$gt": _now()},
                "$expr": {
                    "$lt": [
                        {"$size": {"$objectToArray": "$confirmed_devices"}},
                        self.policy.max_confirmed_devices,
                    ]
                },
            },
            {"$set": {grant: challenge_hash}},
            return_document=ReturnDocument.AFTER,
        )
        # A retry keeps the original device grant, even after a later renewal.
        if authority is None and not await self.pairings.find_one(
            {"_id": owner_id, grant: challenge_hash}
        ):
            return False
        await self.devices.update_one(
            {"_id": device_id, "status": "pending_confirmation"},
            {"$set": {"status": "active"}},
        )
        return await self.dispatch.device_confirmed(owner_id, device_id)

    async def pairing_status(self, credential: str) -> dict[str, Any] | None:
        device = await self.devices.find_one({"credential_hash": _digest(credential)})
        if device is None:
            return None
        status = await self._device_status(device)
        return {"device_id": device["_id"], "status": status}

    async def _device_status(self, device: dict[str, Any]) -> str:
        if await self.dispatch.device_confirmed(device["owner_id"], device["_id"]):
            return "active"
        authority = await self.pairings.find_one(
            {
                "_id": device["owner_id"],
                "attempt_id": device["pairing_attempt_id"],
                "device_id": device["_id"],
                "expires_at": {"$gt": _now()},
            }
        )
        return "pending_confirmation" if authority is not None else "revoked"

    async def claim_session(
        self, credential: str, session_id: str
    ) -> dict[str, Any] | None:
        return await self.dispatch.claim_session(_digest(credential), session_id)

    async def list_page(
        self,
        owner_id: str,
        *,
        after: str | None = None,
        limit: int = 100,
    ) -> tuple[list[dict[str, Any]], str | None]:
        query: dict[str, Any] = {"owner_id": owner_id}
        if after:
            query["_id"] = {"$gt": after}
        rows = (
            await self.devices.find(
                query,
                {"credential_hash": 0},
            )
            .sort("_id", 1)
            .limit(limit + 1)
            .to_list(limit + 1)
        )
        now = _now()
        items = [
            _public(
                {**row, "status": await self._device_status(row)},
                now=now,
                policy=self.policy,
            )
            for row in rows[:limit]
        ]
        return items, items[-1]["id"] if len(rows) > limit else None

    async def catalogue(self, owner_id: str, device_id: str) -> dict[str, Any] | None:
        row = await self.devices.find_one(
            {"_id": device_id, "owner_id": owner_id}, {"credential_hash": 0}
        )
        return (
            _public(
                {**row, "status": await self._device_status(row)},
                now=_now(),
                policy=self.policy,
            )
            if row is not None
            else None
        )

    async def revoke(self, owner_id: str, device_id: str) -> bool:
        owned = await self.devices.find_one(
            {"_id": device_id, "owner_id": owner_id}, {"_id": 1}
        )
        if owned is None:
            return False
        # This single atomic authority write blocks both future confirmation and work.
        await self.pairings.update_one(
            {"_id": owner_id},
            [
                {
                    "$set": {
                        "confirmed_devices": {
                            "$arrayToObject": {
                                "$filter": {
                                    "input": {"$objectToArray": "$confirmed_devices"},
                                    "cond": {"$ne": ["$$this.k", device_id]},
                                }
                            }
                        },
                        "device_id": {
                            "$cond": [
                                {"$eq": ["$device_id", device_id]},
                                None,
                                "$device_id",
                            ]
                        },
                    }
                }
            ],
        )
        await self.devices.update_one(
            {"_id": device_id, "owner_id": owner_id},
            {
                "$set": {
                    "status": "revoked",
                    "revoked_at": _now(),
                    "reported_providers": [],
                },
                "$unset": {"credential_hash": ""},
            },
        )
        await self.dispatch.revoke_device(owner_id, device_id)
        return True
