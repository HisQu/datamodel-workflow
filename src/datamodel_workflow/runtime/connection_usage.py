"""Durable guards and observed usage for configured connection/resource scopes.

All charged aggregates and one small receipt per transport attempt change in a
MongoDB transaction. A missing policy records usage without imposing a new limit.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, UTC
from typing import Any, cast
from uuid import uuid4

from gta.completion import (
    CompletionAdapter,
    CompletionRequest,
    CompletionResponse,
    Credentials,
    Usage,
)
from pymongo.errors import DuplicateKeyError

from datamodel_workflow.connections.models import ConnectionUnavailable
from .connection_receipts import RECEIPTS_COLLECTION, ProviderResponseFacts
from .connections import COLLECTION
from datamodel_workflow.core.usage import (
    MAX_BSON_INTEGER,
    ResourceUsagePolicy,
    UsageContext,
    UsagePolicy as UsagePolicy,
    UsagePolicyUpdate as UsagePolicyUpdate,
    UsageSummary as UsageSummary,
)
from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from datamodel_workflow.runtime.provider import estimated_request_tokens
from datamodel_workflow.core.completion import (
    Message as RecordedMessage,
    ToolDefinition as RecordedToolDefinition,
)
from ..generation.token_accounting import (
    output_reservation_tokens,
)

RESOURCE_COLLECTION = "dmw_resource_usage"


@dataclass(frozen=True, kw_only=True)
class UsageReservation:
    """Submission identity, request facts and the token allowance to reserve."""

    reservation_id: str
    estimated_tokens: int
    max_output_tokens: int | None
    estimated_output_tokens: int | None = None
    request_sha256: str | None = None
    requested_model: str | None = None


class UsageLimitExceeded(InvalidRequest):
    """Configured connection or resource allowance denies another transport attempt."""


class UsagePolicyConflict(InvalidRequest):
    """The connection policy changed or cannot be reduced below usage already charged."""


def initial_usage() -> dict[str, Any]:
    """Additive state; the absence of a policy preserves existing dispatch."""
    return {
        "policy": None,
        "policy_version": 0,
        "reserved_calls": 0,
        "completed_calls": 0,
        "pending_calls": 0,
        "unknown_calls": 0,
        "guard_tokens": 0,
        "reported_input_tokens": 0,
        "reported_output_tokens": 0,
        "reported_cached_input_tokens": 0,
        "reported_input_calls": 0,
        "reported_output_calls": 0,
        "reported_cached_input_calls": 0,
        "observed_at": None,
    }


def _summary(document: dict[str, Any]) -> UsageSummary:
    usage = {**initial_usage(), **document.get("usage", {})}
    return UsageSummary(
        policy=usage["policy"],
        policy_version=usage["policy_version"],
        reserved_calls=usage["reserved_calls"],
        completed_calls=usage["completed_calls"],
        pending_calls=usage["pending_calls"],
        unknown_calls=usage["unknown_calls"],
        guard_tokens=usage["guard_tokens"],
        reported_input_tokens=(
            usage["reported_input_tokens"] if usage["reported_input_calls"] else None
        ),
        reported_output_tokens=(
            usage["reported_output_tokens"] if usage["reported_output_calls"] else None
        ),
        reported_cached_input_tokens=(
            usage["reported_cached_input_tokens"]
            if usage["reported_cached_input_calls"]
            else None
        ),
        reported_input_calls=usage["reported_input_calls"],
        reported_output_calls=usage["reported_output_calls"],
        reported_cached_input_calls=usage["reported_cached_input_calls"],
        observed_at=usage["observed_at"],
    )


def _reservation_tokens(
    reservation_id: str,
    estimated_tokens: int,
    max_output_tokens: int | None,
    estimated_output_tokens: int | None,
) -> int:
    if not reservation_id or len(reservation_id) > 120:
        raise InvalidRequest(
            "invalid usage reservation", code="usage.reservation.invalid_id"
        )
    if (
        type(estimated_tokens) is not int
        or not 0 <= estimated_tokens <= MAX_BSON_INTEGER
    ):
        raise InvalidRequest(
            "invalid usage reservation",
            code="usage.reservation.invalid_estimated_tokens",
        )
    if max_output_tokens is not None and (
        type(max_output_tokens) is not int
        or not 1 <= max_output_tokens <= MAX_BSON_INTEGER
    ):
        raise InvalidRequest(
            "invalid usage reservation", code="usage.reservation.invalid_output_cap"
        )
    guard_tokens = estimated_tokens + output_reservation_tokens(
        max_output_tokens, estimated_output_tokens
    )
    if guard_tokens > MAX_BSON_INTEGER:
        raise InvalidRequest(
            "usage reservation exceeds storage integer range",
            code="usage.reservation.storage_limit",
        )
    return guard_tokens


def _check_allowance(
    document: dict[str, Any], guard_tokens: int, max_output_tokens: int | None
) -> None:
    usage = {**initial_usage(), **document.get("usage", {})}
    if (
        usage["reserved_calls"] >= MAX_BSON_INTEGER
        or usage["guard_tokens"] > MAX_BSON_INTEGER - guard_tokens
    ):
        raise UsageLimitExceeded(
            "usage_counter_storage_limit", code="usage.counter.storage_limit"
        )
    policy = usage["policy"]
    if policy is None:
        return
    if policy["max_output_tokens"] is not None and max_output_tokens is None:
        raise UsageLimitExceeded(
            "connection_usage_limit_exceeded", code="usage.limit.output_cap_required"
        )
    if usage["reserved_calls"] + 1 > policy["max_calls"]:
        raise UsageLimitExceeded(
            "connection_usage_limit_exceeded", code="usage.limit.calls"
        )
    if usage["guard_tokens"] + guard_tokens > policy["max_estimated_tokens"]:
        raise UsageLimitExceeded(
            "connection_usage_limit_exceeded", code="usage.limit.tokens"
        )
    if (
        policy["max_output_tokens"] is not None
        and max_output_tokens is not None
        and max_output_tokens > policy["max_output_tokens"]
    ):
        raise UsageLimitExceeded(
            "connection_usage_limit_exceeded", code="usage.limit.output_cap"
        )


def _reconciled_usage(
    guard_tokens: int, usage: Usage | None
) -> tuple[bool, dict[str, int]]:
    actual = (
        usage.input_tokens + usage.output_tokens
        if usage is not None
        and usage.input_tokens is not None
        and usage.output_tokens is not None
        else None
    )
    complete = actual is not None
    increments = {
        "pending_calls": -1,
        "completed_calls": 1,
        "guard_tokens": actual - guard_tokens if actual is not None else 0,
        "unknown_calls": 0 if complete else 1,
    }
    for name in ("input_tokens", "output_tokens", "cached_input_tokens"):
        value = getattr(usage, name) if usage is not None else None
        if value is not None:
            increments[f"reported_{name}"] = value
            increments[f"reported_{name.replace('_tokens', '_calls')}"] = 1
    return complete, increments


async def _update_usage(
    collection: Any,
    identity: dict[str, Any],
    document: dict[str, Any],
    increments: dict[str, int],
    *,
    session: Any,
) -> None:
    usage = {**initial_usage(), **document.get("usage", {})}
    if "usage" not in document:
        for key, value in increments.items():
            usage[key] += value
        result = await collection.update_one(
            {**identity, "usage": {"$exists": False}},
            {"$set": {"usage": usage}},
            session=session,
        )
    else:
        result = await collection.update_one(
            {**identity, "usage.policy_version": usage["policy_version"]},
            {
                "$inc": {f"usage.{key}": value for key, value in increments.items()},
                "$set": {"usage.policy": usage["policy"]},
            },
            session=session,
        )
    if not result.matched_count:
        raise UsagePolicyConflict("usage_policy_changed", code="usage.policy.stale")


class ConnectionUsageService:
    def __init__(
        self, database: Any, *, resource_policy: ResourceUsagePolicy | None = None
    ) -> None:
        self.database = database
        self.resource_policy = resource_policy or ResourceUsagePolicy()
        self.resources = database[RESOURCE_COLLECTION]
        self.connections = database[COLLECTION]
        self.receipts = database[RECEIPTS_COLLECTION]

    async def ensure_indexes(self) -> None:
        await self.receipts.create_index([("owner_id", 1), ("connection_id", 1)])
        await self.receipts.create_index(
            [("owner_id", 1), ("attempt_id", 1), ("created_at", 1)]
        )

    async def summary(self, owner_id: str, connection_id: str) -> UsageSummary:
        document = await self.connections.find_one(
            {"_id": connection_id, "owner_id": owner_id},
            {"usage": 1},
        )
        if document is None:
            raise ConnectionUnavailable(
                "connection_unavailable", code="connection.unavailable"
            )
        return _summary(document)

    async def set_policy(
        self,
        owner_id: str,
        connection_id: str,
        update: UsagePolicyUpdate,
    ) -> UsageSummary:
        policy = UsagePolicy.model_validate(
            update.model_dump(exclude={"expected_version"})
        )

        async def change(session: Any) -> UsageSummary:
            document = await self.connections.find_one(
                {"_id": connection_id, "owner_id": owner_id, "status": "active"},
                {"usage": 1},
                session=session,
            )
            if document is None:
                raise ConnectionUnavailable(
                    "connection_unavailable", code="connection.unavailable"
                )
            usage = {**initial_usage(), **document.get("usage", {})}
            if usage["policy_version"] != update.expected_version:
                raise UsagePolicyConflict(
                    "usage_policy_changed", code="usage.policy.stale"
                )
            if (
                usage["reserved_calls"] > policy.max_calls
                or usage["guard_tokens"] > policy.max_estimated_tokens
            ):
                raise UsagePolicyConflict(
                    "usage_policy_below_charged_usage",
                    code="usage.policy.below_charged",
                )
            result = await self.connections.update_one(
                {
                    "_id": connection_id,
                    "owner_id": owner_id,
                    "status": "active",
                    "usage.policy_version": update.expected_version,
                },
                {
                    "$set": {"usage.policy": policy.model_dump()},
                    "$inc": {"usage.policy_version": 1},
                },
                session=session,
            )
            # Legacy connection records have no usage field yet.
            if (
                not result.matched_count
                and "usage" not in document
                and update.expected_version == 0
            ):
                initial = initial_usage()
                initial["policy"] = policy.model_dump()
                initial["policy_version"] = 1
                result = await self.connections.update_one(
                    {
                        "_id": connection_id,
                        "owner_id": owner_id,
                        "status": "active",
                        "usage": {"$exists": False},
                    },
                    {"$set": {"usage": initial}},
                    session=session,
                )
            if not result.matched_count:
                raise UsagePolicyConflict(
                    "usage_policy_changed", code="usage.policy.stale"
                )
            updated = await self.connections.find_one(
                {"_id": connection_id, "owner_id": owner_id},
                {"usage": 1},
                session=session,
            )
            if updated is None:
                raise IntegrityViolation("Updated connection usage disappeared")
            return _summary(updated)

        async with self.database.client.start_session() as session:
            return cast(UsageSummary, await session.with_transaction(change))

    def resource_scopes(
        self, owner_id: str, context: UsageContext
    ) -> tuple[dict[str, Any], ...]:
        identities = [
            {"kind": "project", "project_id": context.project_id},
            {
                "kind": "thread",
                "project_id": context.project_id,
                "owner_id": owner_id,
                "thread_id": context.thread_id,
            },
        ]
        if context.batch_id is not None:
            identities.append(
                {
                    "kind": "batch",
                    "project_id": context.project_id,
                    "owner_id": owner_id,
                    "batch_id": context.batch_id,
                }
            )
        return tuple(
            {"_id": json_sha256(identity), **identity} for identity in identities
        )

    async def resource_summary(self, scope: dict[str, Any]) -> UsageSummary:
        """Operator/caller-authorized projection; this method grants no access."""
        document = await self.resources.find_one(scope, {"usage": 1})
        summary = _summary(document or {})
        policy = getattr(self.resource_policy, scope["kind"])
        return summary.model_copy(update={"policy": policy})

    async def reserve(
        self,
        owner_id: str,
        connection_id: str,
        provider: str,
        reservation: UsageReservation,
        *,
        context: UsageContext | None = None,
        connection_mode: str = "api",
    ) -> None:
        reservation_id = reservation.reservation_id
        estimated_tokens, max_output_tokens = (
            reservation.estimated_tokens,
            reservation.max_output_tokens,
        )
        estimated_output_tokens = reservation.estimated_output_tokens
        request_sha256, requested_model = (
            reservation.request_sha256,
            reservation.requested_model,
        )
        guard_tokens = _reservation_tokens(
            reservation_id, estimated_tokens, max_output_tokens, estimated_output_tokens
        )
        if context is None and any(
            (
                self.resource_policy.project,
                self.resource_policy.thread,
                self.resource_policy.batch,
            )
        ):
            raise IntegrityViolation("resource_usage_scope_unavailable")
        if (
            context is not None
            and context.batch_work
            and context.batch_id is None
            and self.resource_policy.batch is not None
        ):
            raise IntegrityViolation("batch_usage_scope_unavailable")
        personal = connection_mode == "api" and connection_id != "installation"
        scopes = self.resource_scopes(owner_id, context) if context is not None else ()
        if not personal and not scopes:
            raise IntegrityViolation("resource_usage_scope_unavailable")
        # Bootstrap empty aggregates independently; only the following transaction
        # grants reservations, atomically across every configured scope.
        for scope in scopes:
            await self.resources.update_one(
                {"_id": scope["_id"]},
                {"$setOnInsert": {**scope, "usage": initial_usage()}},
                upsert=True,
            )
        now = datetime.now(UTC)

        async def change(session: Any) -> None:
            targets: list[tuple[Any, dict[str, Any], dict[str, Any]]] = []
            if personal:
                identity = {
                    "_id": connection_id,
                    "owner_id": owner_id,
                    "provider": provider,
                    "status": "active",
                }
                document = await self.connections.find_one(
                    identity, {"usage": 1}, session=session
                )
                if document is None:
                    raise ConnectionUnavailable(
                        "connection_unavailable", code="connection.unavailable"
                    )
                targets.append((self.connections, identity, document))
            for scope in scopes:
                document = await self.resources.find_one(
                    scope, {"usage": 1}, session=session
                )
                if document is None:
                    raise IntegrityViolation(
                        "Authoritative resource usage bucket disappeared"
                    )
                usage = {**initial_usage(), **document.get("usage", {})}
                policy = getattr(self.resource_policy, scope["kind"])
                usage["policy"] = policy.model_dump() if policy is not None else None
                document = {**document, "usage": usage}
                targets.append((self.resources, scope, document))
            receipt = {
                "_id": reservation_id,
                "owner_id": owner_id,
                "connection_id": connection_id,
                "provider": provider,
                "connection_mode": connection_mode,
                "personal_connection": personal,
                "resource_scopes": list(scopes),
                "attempt_id": context.attempt_id if context is not None else None,
                "state": "pending",
                "guard_tokens": guard_tokens,
                "created_at": now,
                "request_sha256": request_sha256,
                "requested_model": requested_model,
                "max_output_tokens": max_output_tokens,
                "estimated_output_tokens": (
                    estimated_output_tokens if max_output_tokens is None else None
                ),
            }
            await self.receipts.insert_one(receipt, session=session)
            for _, _, document in targets:
                _check_allowance(document, guard_tokens, max_output_tokens)
            increments = {
                "reserved_calls": 1,
                "pending_calls": 1,
                "guard_tokens": guard_tokens,
            }
            for collection, identity, document in targets:
                await _update_usage(
                    collection, identity, document, increments, session=session
                )

        try:
            async with self.database.client.start_session() as session:
                await session.with_transaction(change)
        except DuplicateKeyError as error:
            raise UsageLimitExceeded(
                "usage_reservation_replayed", code="usage.reservation.replayed"
            ) from error

    async def finalize(
        self,
        owner_id: str,
        connection_id: str,
        reservation_id: str,
        usage: Usage | None,
        *,
        response_facts: ProviderResponseFacts | None = None,
    ) -> bool:
        """Return false for a repeated finalization; unknown remains charged."""
        now = datetime.now(UTC)

        async def change(session: Any) -> bool:
            receipt = await self.receipts.find_one(
                {
                    "_id": reservation_id,
                    "owner_id": owner_id,
                    "connection_id": connection_id,
                    "state": "pending",
                },
                session=session,
            )
            if receipt is None:
                return False
            complete, increments = _reconciled_usage(receipt["guard_tokens"], usage)
            result = await self.receipts.update_one(
                {
                    "_id": reservation_id,
                    "owner_id": owner_id,
                    "connection_id": connection_id,
                    "state": "pending",
                },
                {
                    "$set": {
                        "state": "reported" if complete else "unknown",
                        "usage": usage.model_dump() if usage is not None else None,
                        "response_facts": response_facts.model_dump(mode="json")
                        if response_facts is not None
                        else None,
                        "finished_at": now,
                    }
                },
                session=session,
            )
            if not result.matched_count:
                return False
            targets = [
                (self.resources, scope) for scope in receipt.get("resource_scopes", ())
            ]
            if receipt.get("personal_connection", True):
                targets.append(
                    (self.connections, {"_id": connection_id, "owner_id": owner_id})
                )
            for collection, identity in targets:
                result = await collection.update_one(
                    identity,
                    {
                        "$inc": {
                            f"usage.{key}": value for key, value in increments.items()
                        },
                        "$set": {"usage.observed_at": now},
                    },
                    session=session,
                )
                if not result.matched_count:
                    raise IntegrityViolation("usage_scope_unavailable")
            return True

        async with self.database.client.start_session() as session:
            return cast(bool, await session.with_transaction(change))


class MeteredAdapter:
    """Reserve logical GTA adapter submissions, including retries and corrections.

    Native clients may perform multiple internal inferences in one submission;
    reported usage can therefore aggregate those inferences.
    """

    def __init__(
        self,
        adapter: CompletionAdapter,
        usage: ConnectionUsageService,
        owner_id: str,
        connection_id: str,
        *,
        context: UsageContext | None = None,
        estimated_output_tokens: int | None = None,
    ) -> None:
        self.adapter, self.usage = adapter, usage
        self.owner_id, self.connection_id = owner_id, connection_id
        self.context = context
        self.estimated_output_tokens = estimated_output_tokens

    async def complete(
        self,
        request: CompletionRequest,
        credentials: Credentials | None,
    ) -> CompletionResponse:
        estimate = estimated_request_tokens(
            tuple(
                RecordedMessage.model_validate_json(message.model_dump_json())
                for message in request.messages
            ),
            tuple(
                RecordedToolDefinition.model_validate_json(tool.model_dump_json())
                for tool in request.tools
            ),
        )
        reservation_id = uuid4().hex
        await self.usage.reserve(
            self.owner_id,
            self.connection_id,
            request.provider,
            UsageReservation(
                reservation_id=reservation_id,
                estimated_tokens=estimate,
                max_output_tokens=request.max_output_tokens,
                estimated_output_tokens=self.estimated_output_tokens,
                request_sha256=json_sha256(request.model_dump(mode="json")),
                requested_model=request.model,
            ),
            context=self.context,
            connection_mode=request.connection_mode,
        )
        try:
            response = await self.adapter.complete(request, credentials)
        except BaseException:
            await self.usage.finalize(
                self.owner_id, self.connection_id, reservation_id, None
            )
            raise
        await self.usage.finalize(
            self.owner_id,
            self.connection_id,
            reservation_id,
            response.usage,
            response_facts=ProviderResponseFacts(
                provider_model=response.provider_model,
                request_id=response.request_id,
                runtime_facts=response.runtime_facts,
            ),
        )
        return response

    async def close(self) -> None:
        await self.adapter.close()
