"""The shared model picker catalogue for installed, personal and local connections."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Request

from ..auth import get_authorized_user, get_current_user
from ..connections.models import ConnectionKeyUnavailable, ConnectionUnavailable
from ..connections.service import ConnectionService
from .error_contracts import domain_errors
from ..model_catalog import build_local_model_catalog, build_model_catalog
from ..runners.service import RunnerService



def create_model_catalog_router(
    *,
    connections: Callable[[], Awaitable[ConnectionService]],
    runners: Callable[[], Awaitable[RunnerService]],
) -> APIRouter:
    router = APIRouter(tags=["model catalogue"])

    @router.get("/api/models/catalog")
    async def catalogue(
        http_request: Request,
        use_case: str = "general",
        connection_id: str = "installation",
        connection_mode: Literal["api", "local"] = "api",
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        if connection_mode == "local" or connection_id != "installation":
            await get_authorized_user(http_request, current_user)
        with domain_errors():
            try:
                if connection_mode == "local":
                    payload = await build_local_model_catalog(
                        use_case=use_case, owner_id=str(current_user["_id"]),
                        device_id=connection_id, runners=await runners(),
                    )
                else:
                    payload = await build_model_catalog(
                        use_case=use_case, connection_id=connection_id,
                        owner_id=str(current_user["_id"]),
                        personal_connections=(await connections()
                                              if connection_id != "installation" else None),
                    )
                return {"success": True, **payload}
            except ConnectionUnavailable:
                raise HTTPException(404, detail={"code": "connection_not_found",
                    "message": "Connection not found."}) from None
            except ConnectionKeyUnavailable:
                raise HTTPException(503, detail={"code": "connection_key_unavailable",
                    "message": "Connection encryption is unavailable."}) from None

    return router
