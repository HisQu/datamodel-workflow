"""Owner-scoped, durable guards and observed usage for personal API calls.

The connection aggregate and one small receipt per transport attempt change in a
MongoDB transaction. A missing policy records usage without imposing a new limit.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal, cast
from uuid import uuid4

from gta.completion import (
    CompletionAdapter, CompletionRequest, CompletionResponse, Credentials,
    Message, Usage, estimate_tokens,
)
from pydantic import BaseModel, ConfigDict, Field
from pymongo.errors import DuplicateKeyError

from .models import ConnectionUnavailable
from .service import COLLECTION

RECEIPTS_COLLECTION = "dmw_api_connection_usage"
MAX_BSON_INTEGER = (1 << 63) - 1


class UsageLimitExceeded(ValueError):
    """Configured personal connection allowance denies another transport attempt."""


class UsagePolicyConflict(ValueError):
    """The connection policy changed or cannot be reduced below usage already charged."""


class UsagePolicy(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    max_calls: int = Field(ge=1, le=MAX_BSON_INTEGER, strict=True)
    max_estimated_tokens: int = Field(ge=1, le=MAX_BSON_INTEGER, strict=True)
    max_output_tokens: int = Field(ge=1, le=MAX_BSON_INTEGER, strict=True)


class UsagePolicyUpdate(UsagePolicy):
    expected_version: int = Field(ge=0, le=MAX_BSON_INTEGER, strict=True)


class UsageSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    policy: UsagePolicy | None
    policy_version: int
    reserved_calls: int
    completed_calls: int
    pending_calls: int
    unknown_calls: int
    guard_tokens: int
    reported_input_tokens: int | None
    reported_output_tokens: int | None
    reported_cached_input_tokens: int | None
    reported_input_calls: int
    reported_output_calls: int
    reported_cached_input_calls: int
    source: Literal["local_provider_response"] = "local_provider_response"
    observed_at: datetime | None
    provider_quota_remaining: None = None
    provider_cost: None = None


def initial_usage() -> dict[str, Any]:
    """Additive state; the absence of a policy preserves existing dispatch."""
    return {
        "policy": None, "policy_version": 0, "reserved_calls": 0,
        "completed_calls": 0, "pending_calls": 0, "unknown_calls": 0,
        "guard_tokens": 0, "reported_input_tokens": 0,
        "reported_output_tokens": 0, "reported_cached_input_tokens": 0,
        "reported_input_calls": 0, "reported_output_calls": 0,
        "reported_cached_input_calls": 0, "observed_at": None,
    }


def _summary(document: dict[str, Any]) -> UsageSummary:
    usage = {**initial_usage(), **document.get("usage", {})}
    return UsageSummary(
        policy=usage["policy"], policy_version=usage["policy_version"],
        reserved_calls=usage["reserved_calls"],
        completed_calls=usage["completed_calls"],
        pending_calls=usage["pending_calls"],
        unknown_calls=usage["unknown_calls"], guard_tokens=usage["guard_tokens"],
        reported_input_tokens=(usage["reported_input_tokens"]
                               if usage["reported_input_calls"] else None),
        reported_output_tokens=(usage["reported_output_tokens"]
                                if usage["reported_output_calls"] else None),
        reported_cached_input_tokens=(usage["reported_cached_input_tokens"]
                                      if usage["reported_cached_input_calls"] else None),
        reported_input_calls=usage["reported_input_calls"],
        reported_output_calls=usage["reported_output_calls"],
        reported_cached_input_calls=usage["reported_cached_input_calls"],
        observed_at=usage["observed_at"],
    )


class ConnectionUsageService:
    def __init__(self, database: Any) -> None:
        self.database = database
        self.connections = database[COLLECTION]
        self.receipts = database[RECEIPTS_COLLECTION]

    async def ensure_indexes(self) -> None:
        await self.receipts.create_index([("owner_id", 1), ("connection_id", 1)])

    async def summary(self, owner_id: str, connection_id: str) -> UsageSummary:
        document = await self.connections.find_one(
            {"_id": connection_id, "owner_id": owner_id}, {"usage": 1},
        )
        if document is None:
            raise ConnectionUnavailable("connection_unavailable")
        return _summary(document)

    async def set_policy(
        self, owner_id: str, connection_id: str, update: UsagePolicyUpdate,
    ) -> UsageSummary:
        policy = UsagePolicy.model_validate(update.model_dump(exclude={"expected_version"}))

        async def change(session: Any) -> UsageSummary:
            document = await self.connections.find_one(
                {"_id": connection_id, "owner_id": owner_id, "status": "active"},
                {"usage": 1}, session=session,
            )
            if document is None:
                raise ConnectionUnavailable("connection_unavailable")
            usage = {**initial_usage(), **document.get("usage", {})}
            if usage["policy_version"] != update.expected_version:
                raise UsagePolicyConflict("usage_policy_changed")
            if (usage["reserved_calls"] > policy.max_calls
                    or usage["guard_tokens"] > policy.max_estimated_tokens):
                raise UsagePolicyConflict("usage_policy_below_charged_usage")
            result = await self.connections.update_one(
                {"_id": connection_id, "owner_id": owner_id, "status": "active",
                 "usage.policy_version": update.expected_version},
                {"$set": {"usage.policy": policy.model_dump()},
                 "$inc": {"usage.policy_version": 1}},
                session=session,
            )
            # Legacy connection records have no usage field yet.
            if not result.matched_count and "usage" not in document and update.expected_version == 0:
                initial = initial_usage()
                initial["policy"] = policy.model_dump()
                initial["policy_version"] = 1
                result = await self.connections.update_one(
                    {"_id": connection_id, "owner_id": owner_id, "status": "active",
                     "usage": {"$exists": False}},
                    {"$set": {"usage": initial}}, session=session,
                )
            if not result.matched_count:
                raise UsagePolicyConflict("usage_policy_changed")
            updated = await self.connections.find_one(
                {"_id": connection_id, "owner_id": owner_id},
                {"usage": 1}, session=session,
            )
            assert updated is not None
            return _summary(updated)

        async with self.database.client.start_session() as session:
            return cast(UsageSummary, await session.with_transaction(change))

    async def reserve(
        self, owner_id: str, connection_id: str, provider: str,
        reservation_id: str, estimated_tokens: int, max_output_tokens: int | None,
    ) -> None:
        if (not reservation_id or len(reservation_id) > 120
                or type(estimated_tokens) is not int
                or not 0 <= estimated_tokens <= MAX_BSON_INTEGER
                or (max_output_tokens is not None and (
                    type(max_output_tokens) is not int
                    or not 1 <= max_output_tokens <= MAX_BSON_INTEGER))):
            raise ValueError("invalid usage reservation")
        guard_tokens = estimated_tokens + (max_output_tokens or 0)
        if guard_tokens > MAX_BSON_INTEGER:
            raise ValueError("usage reservation exceeds storage integer range")
        now = datetime.now(timezone.utc)

        async def change(session: Any) -> None:
            document = await self.connections.find_one(
                {"_id": connection_id, "owner_id": owner_id,
                 "provider": provider, "status": "active"},
                {"usage": 1}, session=session,
            )
            if document is None:
                raise ConnectionUnavailable("connection_unavailable")
            usage = {**initial_usage(), **document.get("usage", {})}
            policy = usage["policy"]
            if (usage["reserved_calls"] >= MAX_BSON_INTEGER
                    or usage["guard_tokens"] > MAX_BSON_INTEGER - guard_tokens):
                raise UsageLimitExceeded("usage_counter_storage_limit")
            if policy is not None and (
                max_output_tokens is None
                or usage["reserved_calls"] + 1 > policy["max_calls"]
                or usage["guard_tokens"] + guard_tokens > policy["max_estimated_tokens"]
                or (max_output_tokens is not None
                    and max_output_tokens > policy["max_output_tokens"])
            ):
                raise UsageLimitExceeded("connection_usage_limit_exceeded")
            receipt = {
                "_id": reservation_id, "owner_id": owner_id,
                "connection_id": connection_id, "provider": provider,
                "state": "pending", "guard_tokens": guard_tokens,
                "created_at": now,
            }
            await self.receipts.insert_one(receipt, session=session)
            changes = {"usage.reserved_calls": 1, "usage.pending_calls": 1,
                       "usage.guard_tokens": guard_tokens}
            if "usage" not in document:
                first = initial_usage()
                first["reserved_calls"] = 1
                first["pending_calls"] = 1
                first["guard_tokens"] = guard_tokens
                result = await self.connections.update_one(
                    {"_id": connection_id, "owner_id": owner_id,
                     "provider": provider, "status": "active",
                     "usage": {"$exists": False}},
                    {"$set": {"usage": first}}, session=session,
                )
            else:
                result = await self.connections.update_one(
                    {"_id": connection_id, "owner_id": owner_id,
                     "provider": provider, "status": "active",
                     "usage.policy_version": usage["policy_version"]},
                    {"$inc": changes}, session=session,
                )
            if not result.matched_count:
                raise UsagePolicyConflict("usage_policy_changed")

        try:
            async with self.database.client.start_session() as session:
                await session.with_transaction(change)
        except DuplicateKeyError as error:
            # A repeated receipt never grants another provider dispatch.
            raise UsageLimitExceeded("usage_reservation_replayed") from error

    async def finalize(
        self, owner_id: str, connection_id: str, reservation_id: str,
        usage: Usage | None,
    ) -> bool:
        """Return false for a repeated finalization; unknown remains charged."""
        now = datetime.now(timezone.utc)

        async def change(session: Any) -> bool:
            receipt = await self.receipts.find_one(
                {"_id": reservation_id, "owner_id": owner_id,
                 "connection_id": connection_id, "state": "pending"}, session=session,
            )
            if receipt is None:
                return False
            actual = (
                usage.input_tokens + usage.output_tokens
                if usage is not None and usage.input_tokens is not None
                and usage.output_tokens is not None else None
            )
            complete = actual is not None
            delta = actual - receipt["guard_tokens"] if actual is not None else 0
            increments = {
                "usage.pending_calls": -1, "usage.completed_calls": 1,
                "usage.guard_tokens": delta,
                "usage.unknown_calls": 0 if complete else 1,
            }
            for name in ("input_tokens", "output_tokens", "cached_input_tokens"):
                value = getattr(usage, name) if usage is not None else None
                if value is not None:
                    increments[f"usage.reported_{name}"] = value
                    increments[f"usage.reported_{name.replace('_tokens', '_calls')}"] = 1
            result = await self.receipts.update_one(
                {"_id": reservation_id, "owner_id": owner_id,
                 "connection_id": connection_id, "state": "pending"},
                {"$set": {"state": "reported" if complete else "unknown",
                          "usage": usage.model_dump() if usage is not None else None,
                          "finished_at": now}}, session=session,
            )
            if not result.matched_count:
                return False
            result = await self.connections.update_one(
                {"_id": connection_id, "owner_id": owner_id},
                {"$inc": increments, "$set": {"usage.observed_at": now}}, session=session,
            )
            if not result.matched_count:
                raise ConnectionUnavailable("connection_unavailable")
            return True

        async with self.database.client.start_session() as session:
            return cast(bool, await session.with_transaction(change))


class MeteredAdapter:
    """Reserve each actual adapter attempt, including GTA retries and corrections."""

    def __init__(self, adapter: CompletionAdapter, usage: ConnectionUsageService,
                 owner_id: str, connection_id: str) -> None:
        self.adapter, self.usage = adapter, usage
        self.owner_id, self.connection_id = owner_id, connection_id

    async def complete(
        self, request: CompletionRequest, credentials: Credentials | None,
    ) -> CompletionResponse:
        messages = request.messages
        if request.tools:
            import json

            messages = (*messages, Message(role="system", content=json.dumps(
                [definition.to_dict() for definition in request.tools],
                ensure_ascii=False, sort_keys=True,
            )))
        estimate = estimate_tokens(messages).tokens
        reservation_id = uuid4().hex
        await self.usage.reserve(
            self.owner_id, self.connection_id, request.provider,
            reservation_id, estimate, request.max_output_tokens,
        )
        try:
            response = await self.adapter.complete(request, credentials)
        except BaseException:
            await self.usage.finalize(self.owner_id, self.connection_id, reservation_id, None)
            raise
        await self.usage.finalize(
            self.owner_id, self.connection_id, reservation_id, response.usage,
        )
        return response

    async def close(self) -> None:
        await self.adapter.close()
