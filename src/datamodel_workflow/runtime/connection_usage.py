"""Durable guards and observed usage for configured connection/resource scopes.

All charged aggregates and one small receipt per transport attempt change in a
MongoDB transaction. A missing policy records usage without imposing a new limit.
"""

from __future__ import annotations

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
    ResourceUsagePolicy,
    UsageContext,
    UsagePolicyUpdate as UsagePolicyUpdate,
    UsageSummary as UsageSummary,
)
from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.errors import IntegrityViolation
from datamodel_workflow.runtime.provider import estimated_request_tokens
from datamodel_workflow.core.completion import (
    Message as RecordedMessage,
    ToolDefinition as RecordedToolDefinition,
    Usage as RecordedUsage,
)
from datamodel_workflow.connections.usage_policy import (
    UsageReservation,
    UsageLimitExceeded,
    UsagePolicyConflict,
    initial_usage,
    normalize_usage,
    build_usage_summary,
    calculate_reservation_tokens,
    check_usage_allowance,
    reconcile_reported_usage,
    build_resource_scopes,
    check_usage_policy_update,
)

RESOURCE_COLLECTION = "dmw_resource_usage"


async def _update_usage(
    collection: Any,
    identity: dict[str, Any],
    document: dict[str, Any],
    increments: dict[str, int],
    *,
    session: Any,
) -> None:
    usage = normalize_usage(document)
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
        return build_usage_summary(document)

    async def set_policy(
        self,
        owner_id: str,
        connection_id: str,
        update: UsagePolicyUpdate,
    ) -> UsageSummary:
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
            policy = check_usage_policy_update(document, update)
            identity: dict[str, Any] = {
                "_id": connection_id,
                "owner_id": owner_id,
                "status": "active",
            }
            if "usage" not in document:
                initial = initial_usage() | {
                    "policy": policy.model_dump(),
                    "policy_version": 1,
                }
                identity["usage"] = {"$exists": False}
                mutation: dict[str, Any] = {"$set": {"usage": initial}}
            else:
                identity["usage.policy_version"] = update.expected_version
                mutation = {
                    "$set": {"usage.policy": policy.model_dump()},
                    "$inc": {"usage.policy_version": 1},
                }
            result = await self.connections.update_one(
                identity, mutation, session=session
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
            return build_usage_summary(updated)

        async with self.database.client.start_session() as session:
            return cast(UsageSummary, await session.with_transaction(change))

    async def resource_summary(self, scope: dict[str, Any]) -> UsageSummary:
        """Operator/caller-authorized projection; this method grants no access."""
        document = await self.resources.find_one(scope, {"usage": 1})
        summary = build_usage_summary(document or {})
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
        guard_tokens = calculate_reservation_tokens(
            reservation.reservation_id,
            reservation.estimated_tokens,
            reservation.max_output_tokens,
            reservation.estimated_output_tokens,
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
        scopes = build_resource_scopes(owner_id, context) if context is not None else ()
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
                usage = normalize_usage(document)
                policy = getattr(self.resource_policy, scope["kind"])
                usage["policy"] = policy.model_dump() if policy is not None else None
                document = {**document, "usage": usage}
                targets.append((self.resources, scope, document))
            receipt = {
                "_id": reservation.reservation_id,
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
                "request_sha256": reservation.request_sha256,
                "requested_model": reservation.requested_model,
                "max_output_tokens": reservation.max_output_tokens,
                "estimated_output_tokens": (
                    reservation.estimated_output_tokens
                    if reservation.max_output_tokens is None
                    else None
                ),
            }
            await self.receipts.insert_one(receipt, session=session)
            for _, _, document in targets:
                check_usage_allowance(
                    document, guard_tokens, reservation.max_output_tokens
                )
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
            complete, increments = reconcile_reported_usage(
                receipt["guard_tokens"],
                RecordedUsage.model_validate(usage.model_dump())
                if usage is not None
                else None,
            )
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
