"""Durable, once-delivered transport for one GTA completion call.

The thread queue remains the only workflow scheduler. A delivered call is never
requeued here, because a socket loss cannot establish whether the provider ran.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Awaitable, Callable
from datetime import datetime, timedelta, UTC
from typing import Any, Literal, Protocol, cast
from uuid import uuid4

from gta.completion import CompletionRequest, CompletionResponse, Credentials
from gta.completion.models import response_from_dict
from pymongo import ReturnDocument

from datamodel_workflow.core.completion import RunnerFacts
from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from datamodel_workflow.runners.config import RunnerPolicy


class LocalCompletionResponse(CompletionResponse):
    """Server-recorded runner facts travel with this response through GTA."""

    runner: RunnerFacts


class ExecutionContextLike(Protocol):
    @property
    def owner_id(self) -> str: ...

    @property
    def thread_id(self) -> str: ...

    @property
    def attempt_id(self) -> str: ...

    @property
    def claim_token(self) -> str: ...


ClaimIsCurrent = Callable[[ExecutionContextLike], Awaitable[bool]]


class RemoteOutcomeUnknown(RuntimeError):
    """A remote completion may have incurred cost; do not retry automatically."""


class RunnerNotReady(RuntimeError):
    """The selected device lacks a verified, enabled local capability."""


class RunnerSessionBusy(RuntimeError):
    """A valid device credential has an unexpired, exclusive socket lease."""


def _now() -> datetime:
    return datetime.now(UTC)


def _utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def _json_size(value: dict[str, Any]) -> int:
    return len(json.dumps(value, ensure_ascii=False, allow_nan=False).encode("utf-8"))


def provider_ready(
    device: dict[str, Any],
    provider: str,
    model: str,
    *,
    policy: RunnerPolicy,
    now: datetime,
) -> bool:
    seen = device.get("last_seen_at")
    if (
        device.get("status") != "active"
        or seen is None
        or _utc(seen) < now - policy.online_ttl
        or provider not in policy.enabled_completion_providers
    ):
        return False
    return any(
        observed.get("provider") == provider
        and observed.get("auth_state") == "signed_in"
        and observed.get("capability_state") == "ready"
        and any(item.get("id") == model for item in observed.get("models", []))
        for observed in device.get("reported_providers", [])
    )


class DispatchStore:
    def __init__(
        self, database: Any, *, policy: RunnerPolicy, claim_is_current: ClaimIsCurrent
    ) -> None:
        self.devices = database["dmw_runner_devices"]
        self.pairings = database["dmw_runner_pairings"]
        self.dispatches = database["dmw_runner_dispatches"]
        self.policy = policy
        self.claim_is_current = claim_is_current

    async def device_confirmed(self, owner_id: str, device_id: str) -> bool:
        return bool(
            await self.pairings.find_one(
                {"_id": owner_id, f"confirmed_devices.{device_id}": {"$exists": True}}
            )
        )

    async def ensure_indexes(self) -> None:
        await self.dispatches.create_index(
            [("device_id", 1), ("status", 1), ("created_at", 1)]
        )
        await self.dispatches.create_index("purge_at", expireAfterSeconds=0)

    async def submit(
        self, context: ExecutionContextLike, device_id: str, request: CompletionRequest
    ) -> str:
        if request.connection_mode != "local":
            raise IntegrityViolation(
                "remote runner accepts only local completion requests"
            )
        if not await self.claim_is_current(context):
            raise RemoteOutcomeUnknown("claim_changed_before_remote_dispatch")
        device = await self.devices.find_one(
            {
                "_id": device_id,
                "owner_id": context.owner_id,
                "status": "active",
            }
        )
        if (
            device is None
            or not await self.device_confirmed(context.owner_id, device_id)
            or not provider_ready(
                device,
                request.provider,
                request.model,
                policy=self.policy,
                now=_now(),
            )
        ):
            raise RunnerNotReady("runner_not_ready")
        wire = request.to_dict()
        now = _now()
        request_id = uuid4().hex
        frame = {
            "version": 1,
            "type": "complete",
            "request_id": request_id,
            "expires_at": (
                now + timedelta(seconds=self.policy.completion_deadline_seconds)
            ).isoformat(),
            "request": wire,
        }
        if _json_size(frame) > self.policy.max_completion_frame_bytes:
            raise InvalidRequest(
                "completion request exceeds runner frame limit",
                code="runner.request.frame_limit",
            )
        await self.dispatches.insert_one(
            {
                "_id": request_id,
                "owner_id": context.owner_id,
                "device_id": device_id,
                "thread_id": context.thread_id,
                "attempt_id": context.attempt_id,
                "claim_token": context.claim_token,
                "provider": request.provider,
                "model": request.model,
                "request": wire,
                "response": None,
                "status": "pending",
                "session_id": None,
                "created_at": now,
                "expires_at": now
                + timedelta(seconds=self.policy.completion_deadline_seconds),
                "purge_at": now
                + timedelta(seconds=self.policy.payload_retention_seconds),
            }
        )
        return request_id

    async def claim_session(
        self, credential_hash: str, session_id: str
    ) -> dict[str, Any] | None:
        now = _now()
        candidate = await self.devices.find_one(
            {"credential_hash": credential_hash, "status": "active"}
        )
        if candidate is None or not await self.device_confirmed(
            candidate["owner_id"], candidate["_id"]
        ):
            return None
        previous = cast(
            dict[str, Any] | None,
            await self.devices.find_one_and_update(
                {
                    "credential_hash": credential_hash,
                    "status": "active",
                    "$or": [
                        {"session_expires_at": None},
                        {"session_expires_at": {"$lte": now}},
                        {"session_expires_at": {"$exists": False}},
                    ],
                },
                {
                    "$set": {
                        "session_id": session_id,
                        "session_expires_at": now + self.policy.online_ttl,
                    },
                    # A reconnect can be a different Connect installation. Until
                    # its heartbeat reports a version, this session is unknown.
                    "$unset": {"connect_version": ""},
                },
                projection={"credential_hash": 0},
                return_document=ReturnDocument.BEFORE,
            ),
        )
        if previous is None:
            # Preserve the authentication distinction: a valid credential must
            # retry after a competing lease, not be treated as revoked.
            active = await self.devices.find_one(
                {"credential_hash": credential_hash, "status": "active"},
                {"_id": 1},
            )
            if active is not None:
                raise RunnerSessionBusy("runner session is already active")
            return None
        old_session = previous.get("session_id")
        if old_session is not None:
            await self.dispatches.update_many(
                {
                    "device_id": previous["_id"],
                    "owner_id": previous["owner_id"],
                    "session_id": old_session,
                    "status": "delivered",
                },
                {
                    "$set": {"status": "uncertain", "ended_at": _now()},
                    "$unset": {"request": ""},
                },
            )
        if not await self.device_confirmed(previous["owner_id"], previous["_id"]):
            return None
        return {**previous, "session_id": session_id}

    async def touch_session(
        self,
        owner_id: str,
        device_id: str,
        session_id: str,
        providers: list[dict[str, Any]],
        *,
        connect_version: str | None = None,
    ) -> bool:
        if not await self.device_confirmed(owner_id, device_id):
            return False
        now = _now()
        result = await self.devices.update_one(
            {
                "_id": device_id,
                "owner_id": owner_id,
                "status": "active",
                "session_id": session_id,
                "session_expires_at": {"$gt": now},
            },
            {
                "$set": {
                    "session_expires_at": now + self.policy.online_ttl,
                    "last_seen_at": now,
                    "reported_providers": providers,
                    "connect_version": connect_version,
                }
            },
        )
        return bool(result.matched_count)

    async def session_active(
        self, owner_id: str, device_id: str, session_id: str
    ) -> bool:
        if not await self.device_confirmed(owner_id, device_id):
            return False
        count = await self.devices.count_documents(
            {
                "_id": device_id,
                "owner_id": owner_id,
                "status": "active",
                "session_id": session_id,
                "session_expires_at": {"$gt": _now()},
            },
            limit=1,
        )
        return bool(count)

    async def release_session(
        self, owner_id: str, device_id: str, session_id: str
    ) -> None:
        await self.dispatches.update_many(
            {
                "device_id": device_id,
                "owner_id": owner_id,
                "session_id": session_id,
                "status": "delivered",
            },
            {
                "$set": {"status": "uncertain", "ended_at": _now()},
                "$unset": {"request": ""},
            },
        )
        await self.devices.update_one(
            {"_id": device_id, "owner_id": owner_id, "session_id": session_id},
            {"$set": {"session_expires_at": _now()}, "$unset": {"session_id": ""}},
        )

    async def next_delivery(
        self, owner_id: str, device_id: str, session_id: str
    ) -> dict[str, Any] | None:
        if not await self.session_active(owner_id, device_id, session_id):
            return None
        active = await self.dispatches.count_documents(
            {
                "device_id": device_id,
                "session_id": session_id,
                "status": "delivered",
            },
            limit=1,
        )
        if active:
            return None
        now = _now()
        candidate = await self.dispatches.find_one(
            {
                "owner_id": owner_id,
                "device_id": device_id,
                "status": "pending",
                "expires_at": {"$gt": now},
            },
            sort=[("created_at", 1)],
        )
        if candidate is None:
            return None
        device = await self.devices.find_one(
            {
                "_id": device_id,
                "owner_id": owner_id,
                "status": "active",
                "session_id": session_id,
                "session_expires_at": {"$gt": _now()},
            }
        )
        if device is None or not provider_ready(
            device,
            candidate["provider"],
            candidate["model"],
            policy=self.policy,
            now=_now(),
        ):
            await self.cancel(candidate["_id"])
            return None
        if not await self.claim_is_current(_StoredContext(candidate)):
            await self.cancel(candidate["_id"])
            return None
        if not await self.session_active(owner_id, device_id, session_id):
            return None
        delivered = await self.dispatches.find_one_and_update(
            {
                "_id": candidate["_id"],
                "owner_id": owner_id,
                "device_id": device_id,
                "status": "pending",
                "expires_at": {"$gt": _now()},
            },
            {
                "$set": {
                    "status": "delivered",
                    "session_id": session_id,
                    "delivered_at": _now(),
                    "runner": RunnerFacts(
                        device_id=device_id,
                        connect_version=device.get("connect_version"),
                    ).model_dump(exclude_none=True),
                }
            },
            return_document=ReturnDocument.AFTER,
        )
        if delivered is None:
            return None
        return {
            "version": 1,
            "type": "complete",
            "request_id": delivered["_id"],
            "expires_at": _utc(delivered["expires_at"]).isoformat(),
            "request": delivered["request"],
        }

    async def accept_result(
        self,
        owner_id: str,
        device_id: str,
        session_id: str,
        request_id: str,
        response: dict[str, Any],
    ) -> tuple[bool, bool]:
        parsed = response_from_dict(response)
        return await self._settle_delivery(
            owner_id,
            device_id,
            session_id,
            request_id,
            status="completed",
            value={"response": parsed.to_dict()},
        )

    async def accept_failure(
        self,
        owner_id: str,
        device_id: str,
        session_id: str,
        request_id: str,
        error_code: str,
    ) -> tuple[bool, bool]:
        return await self._settle_delivery(
            owner_id,
            device_id,
            session_id,
            request_id,
            status="failed",
            value={"error_code": error_code},
        )

    async def _settle_delivery(
        self,
        owner_id: str,
        device_id: str,
        session_id: str,
        request_id: str,
        *,
        status: Literal["completed", "failed"],
        value: dict[str, Any],
    ) -> tuple[bool, bool]:
        current = await self.dispatches.find_one(
            {"_id": request_id, "owner_id": owner_id, "device_id": device_id}
        )
        if current is None or current.get("session_id") != session_id:
            return False, False
        if current["status"] == status:
            return True, True
        if current["status"] != "delivered" or _utc(current["expires_at"]) <= _now():
            return False, False
        if not await self.session_active(owner_id, device_id, session_id):
            return False, False
        if not await self.claim_is_current(_StoredContext(current)):
            await self.cancel(request_id)
            return False, False
        result = await self.dispatches.update_one(
            {
                "_id": request_id,
                "owner_id": owner_id,
                "device_id": device_id,
                "session_id": session_id,
                "status": "delivered",
                "expires_at": {"$gt": _now()},
            },
            {
                "$set": {"status": status, **value, "ended_at": _now()},
                "$unset": {"request": ""},
            },
        )
        if result.matched_count:
            return True, False
        settled = await self.dispatches.find_one(
            {"_id": request_id, "owner_id": owner_id, "device_id": device_id}
        )
        return (
            (True, True) if settled and settled["status"] == status else (False, False)
        )

    async def cancel(self, request_id: str) -> None:
        await self.dispatches.update_one(
            {"_id": request_id, "status": {"$in": ["pending", "delivered"]}},
            {
                "$set": {"status": "cancelled", "ended_at": _now()},
                "$unset": {"request": ""},
            },
        )

    async def revoke_device(self, owner_id: str, device_id: str) -> None:
        await self.dispatches.update_many(
            {
                "owner_id": owner_id,
                "device_id": device_id,
                "status": {"$in": ["pending", "delivered"]},
            },
            {
                "$set": {"status": "cancelled", "ended_at": _now()},
                "$unset": {"request": ""},
            },
        )

    async def next_cancel(self, device_id: str, session_id: str) -> str | None:
        cancelled = await self.dispatches.find_one_and_update(
            {
                "device_id": device_id,
                "session_id": session_id,
                "status": {"$in": ["cancelled", "expired"]},
                "cancel_sent_at": None,
            },
            {"$set": {"cancel_sent_at": _now()}},
            return_document=ReturnDocument.AFTER,
        )
        return cancelled["_id"] if cancelled else None

    async def wait(self, request_id: str) -> CompletionResponse:
        while True:
            row = await self.dispatches.find_one({"_id": request_id})
            if row is None:
                raise RemoteOutcomeUnknown("remote_dispatch_missing")
            if row["status"] == "completed":
                response = response_from_dict(row["response"])
                if "runner" not in row:
                    return response
                return LocalCompletionResponse(
                    **response.model_dump(),
                    runner=RunnerFacts.model_validate(row["runner"]),
                )
            if row["status"] in {"cancelled", "uncertain", "expired", "failed"}:
                if row["status"] == "failed":
                    raise RemoteOutcomeUnknown(f"remote_{row['error_code']}")
                raise RemoteOutcomeUnknown(f"remote_dispatch_{row['status']}")
            if _utc(row["expires_at"]) <= _now():
                await self.dispatches.update_one(
                    {"_id": request_id, "status": {"$in": ["pending", "delivered"]}},
                    {
                        "$set": {"status": "expired", "ended_at": _now()},
                        "$unset": {"request": ""},
                    },
                )
                continue
            await asyncio.sleep(self.policy.dispatch_poll_seconds)


class _StoredContext:
    def __init__(self, row: dict[str, Any]) -> None:
        self.owner_id = row["owner_id"]
        self.thread_id = row["thread_id"]
        self.attempt_id = row["attempt_id"]
        self.claim_token = row["claim_token"]


class RemoteCompletionAdapter:
    """GTA adapter that hands a single completion to the owner's device."""

    def __init__(
        self, store: DispatchStore, *, context: ExecutionContextLike, device_id: str
    ) -> None:
        self.store = store
        self.context = context
        self.device_id = device_id

    async def complete(
        self, request: CompletionRequest, credentials: Credentials | None
    ) -> CompletionResponse:
        if credentials is not None:
            raise IntegrityViolation("local runner must not receive API credentials")
        request_id = await self.store.submit(self.context, self.device_id, request)
        try:
            return await self.store.wait(request_id)
        except asyncio.CancelledError:
            await self.store.cancel(request_id)
            raise

    async def close(self) -> None:
        return None
