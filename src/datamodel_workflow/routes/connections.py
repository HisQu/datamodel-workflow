"""Owner-only metadata and on-demand checks for personal API connections."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from datetime import datetime, UTC
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from gta.capabilities import list_registered_model_capabilities
from gta.completion.errors import GTAProviderError

from .provider_responses import ConnectionPage, ConnectionTestResult

from ..auth import get_authorized_user
from ..connections.models import (
    ConnectionKeyUnavailable,
    ConnectionMetadata,
    ConnectionUnavailable,
    CreateConnection,
)
from datamodel_workflow.runtime.connections import ConnectionService
from datamodel_workflow.runtime.connection_usage import (
    ConnectionUsageService,
    UsagePolicyConflict,
    UsagePolicyUpdate,
    UsageSummary,
)
from ..runtime.credentials import configured_provider_base_urls


def create_connections_router(
    collection_factory: Callable[[], Awaitable[Any]],
) -> APIRouter:
    router = APIRouter(prefix="/api/connections", tags=["personal API connections"])

    async def service() -> ConnectionService:
        return ConnectionService(
            await collection_factory(),
            provider_base_urls=configured_provider_base_urls(),
        )

    async def usage_service() -> ConnectionUsageService:
        return ConnectionUsageService((await collection_factory()).database)

    @router.get("", response_model=ConnectionPage, response_model_exclude_unset=True)
    async def list_connections(
        after: str | None = None,
        limit: int = Query(default=100, ge=1, le=100),
        status: Literal["active"] | None = None,
        user: dict[str, Any] = Depends(get_authorized_user),
        connections: ConnectionService = Depends(service),
    ) -> ConnectionPage:
        items, next_cursor = await connections.list_page(
            str(user["_id"]),
            after=after,
            limit=limit,
            status=status,
        )
        return ConnectionPage.model_validate(
            {"items": items, "next_cursor": next_cursor}
        )

    @router.post(
        "",
        status_code=201,
        response_model=ConnectionMetadata,
        response_model_exclude_unset=True,
    )
    async def create_connection(
        body: CreateConnection,
        user: dict[str, Any] = Depends(get_authorized_user),
        connections: ConnectionService = Depends(service),
    ) -> ConnectionMetadata:
        try:
            return await connections.create(str(user["_id"]), body)
        except ConnectionKeyUnavailable as error:
            raise HTTPException(503, "Connection encryption is unavailable") from error

    @router.delete("/{connection_id}", status_code=204)
    async def revoke_connection(
        connection_id: str,
        user: dict[str, Any] = Depends(get_authorized_user),
        connections: ConnectionService = Depends(service),
    ) -> None:
        if not await connections.revoke(str(user["_id"]), connection_id):
            raise HTTPException(404, "Connection not found")

    @router.post(
        "/{connection_id}/test",
        response_model=ConnectionTestResult,
        response_model_exclude_unset=True,
    )
    async def test_connection(
        connection_id: str,
        user: dict[str, Any] = Depends(get_authorized_user),
        connections: ConnectionService = Depends(service),
    ) -> ConnectionTestResult:
        owner_id = str(user["_id"])
        metadata = await connections.metadata(owner_id, connection_id)
        if metadata is None or metadata.status != "active":
            raise HTTPException(404, "Connection not found")
        try:
            credentials = await connections.credentials(
                owner_id, connection_id, metadata.provider
            )
            models = await list_registered_model_capabilities(
                credentials_by_provider={metadata.provider: credentials},
                prefer_live=True,
                text_generation_only=True,
            )
        except ConnectionUnavailable as error:
            raise HTTPException(404, "Connection not found") from error
        except ConnectionKeyUnavailable as error:
            raise HTTPException(503, "Connection encryption is unavailable") from error
        except GTAProviderError:
            models = None
        current = await connections.metadata(owner_id, connection_id)
        if current is None or current.status != "active":
            raise HTTPException(404, "Connection not found")
        return ConnectionTestResult.model_validate(
            {
                "status": "unavailable" if models is None else "available",
                "model_count": None if models is None else len(models),
                "checked_at": datetime.now(UTC),
            }
        )

    @router.get(
        "/{connection_id}/usage",
        response_model=UsageSummary,
        response_model_exclude_unset=True,
    )
    async def connection_usage(
        connection_id: str,
        user: dict[str, Any] = Depends(get_authorized_user),
        usage: ConnectionUsageService = Depends(usage_service),
    ) -> UsageSummary:
        try:
            return await usage.summary(str(user["_id"]), connection_id)
        except ConnectionUnavailable as error:
            raise HTTPException(404, "Connection not found") from error

    @router.put(
        "/{connection_id}/usage-policy",
        response_model=UsageSummary,
        response_model_exclude_unset=True,
    )
    async def update_usage_policy(
        connection_id: str,
        body: UsagePolicyUpdate,
        user: dict[str, Any] = Depends(get_authorized_user),
        usage: ConnectionUsageService = Depends(usage_service),
    ) -> UsageSummary:
        try:
            return await usage.set_policy(str(user["_id"]), connection_id, body)
        except ConnectionUnavailable as error:
            raise HTTPException(404, "Connection not found") from error
        except UsagePolicyConflict as error:
            raise HTTPException(
                409, {"code": error.code, "message": error.public_message}
            ) from error

    return router
