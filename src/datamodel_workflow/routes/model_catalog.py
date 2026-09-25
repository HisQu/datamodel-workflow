"""The shared model picker catalogue for installed, personal and local connections."""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Request

from ..auth import get_authorized_user, get_current_user
from ..connections.models import ConnectionKeyUnavailable, ConnectionUnavailable
from ..connections.service import ConnectionService
from ..i18n import tr
from ..model_catalog import build_local_model_catalog, build_model_catalog
from ..runners.service import RunnerService

logger = logging.getLogger(__name__)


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
        except (ConnectionUnavailable, LookupError) as error:
            raise HTTPException(404, "Connection not found") from error
        except ConnectionKeyUnavailable as error:
            raise HTTPException(503, "Connection encryption is unavailable") from error
        except Exception:
            logger.exception("Failed to build model catalogue for use_case=%s", use_case)
            return {
                "success": False, "message": tr(http_request, "ontology.failed_load_model_catalog"),
                "use_case": use_case, "default_model": None, "models": [],
            }

    return router
