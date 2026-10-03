"""The shared model picker catalogue for installed, personal and local connections."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any, Literal

from ..runtime.model_catalog import InstallationCredentials
from fastapi import APIRouter, Depends, HTTPException, Request

from .provider_responses import ModelCatalogue

from ..http_transport.auth_dependencies import get_authorized_user, get_current_user
from ..connections.models import ConnectionKeyUnavailable, ConnectionUnavailable
from datamodel_workflow.runtime.connections import ConnectionService
from datamodel_workflow.core.usage import ConnectionRoutingPolicy
from datamodel_workflow.http_transport.errors import domain_errors
from datamodel_workflow.runtime.model_catalog import (
    build_local_model_catalog,
    build_model_catalog,
)
from datamodel_workflow.runtime.runner_service import RunnerService


def create_model_catalog_router(
    *,
    connections: Callable[[], Awaitable[ConnectionService]],
    runners: Callable[[], Awaitable[RunnerService]],
    routing_policy: ConnectionRoutingPolicy | None = None,
    routing_policy_reader: Callable[[], Awaitable[ConnectionRoutingPolicy]]
    | None = None,
    installation_credentials: InstallationCredentials | None = None,
) -> APIRouter:
    router = APIRouter(tags=["model catalogue"])
    installed_policy = routing_policy or ConnectionRoutingPolicy()

    @router.get(
        "/api/models/catalog",
        response_model=ModelCatalogue,
        response_model_exclude_unset=True,
    )
    async def catalogue(
        http_request: Request,
        use_case: str = "general",
        text_generation_only: bool | None = None,
        connection_id: str = "installation",
        connection_mode: Literal["api", "local"] = "api",
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> ModelCatalogue:
        with domain_errors():
            policy = (
                await routing_policy_reader()
                if routing_policy_reader is not None
                else installed_policy
            )
        if (
            connection_mode == "local"
            or connection_id != "installation"
            or "installation" in policy.allowed_routes
        ):
            await get_authorized_user(http_request, current_user)
        with domain_errors():
            try:
                if connection_mode == "local":
                    payload = await build_local_model_catalog(
                        use_case=use_case,
                        text_generation_only=text_generation_only,
                        owner_id=str(current_user["_id"]),
                        device_id=connection_id,
                        runners=await runners(),
                        routing_policy=policy,
                    )
                else:
                    payload = await build_model_catalog(
                        use_case=use_case,
                        text_generation_only=text_generation_only,
                        connection_id=connection_id,
                        owner_id=str(current_user["_id"]),
                        personal_connections=(
                            await connections()
                            if connection_id != "installation"
                            else None
                        ),
                        routing_policy=policy,
                        installation_credentials=installation_credentials,
                    )
                return ModelCatalogue.model_validate({"success": True, **payload})
            except ConnectionUnavailable:
                raise HTTPException(
                    404,
                    detail={
                        "code": "connection_not_found",
                        "message": "Connection not found.",
                    },
                ) from None
            except ConnectionKeyUnavailable:
                raise HTTPException(
                    503,
                    detail={
                        "code": "connection_key_unavailable",
                        "message": "Connection encryption is unavailable.",
                    },
                ) from None

    return router
