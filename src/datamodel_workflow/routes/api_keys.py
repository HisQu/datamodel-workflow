from __future__ import annotations

import logging
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, field_validator

from gta.capabilities import list_available_models

from ..auth import get_current_user
from ..model_catalog import _ensure_kisski_env_aliases
from ..user_secrets import (
    ApiProvider,
    delete_secret,
    list_secret_metadata,
    provider_key_scope,
    store_secret,
)

logger = logging.getLogger(__name__)


class ApiKeyUpsertRequest(BaseModel):
    api_key: str = Field(min_length=1, max_length=10_000)

    @field_validator("api_key")
    @classmethod
    def strip_api_key(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("api_key must not be empty")
        return stripped


async def _validate_provider_key(
    *, provider: ApiProvider, api_key: str
) -> tuple[bool, int, str | None]:
    try:
        async with provider_key_scope(provider, api_key):
            if provider == "kisski":
                _ensure_kisski_env_aliases()
            available_models = await list_available_models(provider=provider)
    except Exception:
        # Do not include SDK exception details; they can contain request data.
        logger.warning("Provider key validation failed for provider '%s'.", provider)
        return False, 0, "provider_check_failed"

    model_count = len(available_models.get(provider) or [])
    return model_count > 0, model_count, None if model_count else "no_models_available"


def create_api_keys_router() -> APIRouter:
    router = APIRouter()

    @router.get("/api/user-secrets")
    async def get_user_secrets(current_user=Depends(get_current_user)):
        metadata = await list_secret_metadata(str(current_user["_id"]))
        return {"success": True, "secrets": metadata}

    @router.put("/api/user-secrets/{provider}")
    async def put_user_secret(
        provider: Literal["openai", "google", "kisski"],
        payload: ApiKeyUpsertRequest,
        current_user=Depends(get_current_user),
    ):
        valid, available_model_count, error = await _validate_provider_key(
            provider=provider, api_key=payload.api_key
        )
        if not valid:
            return {
                "success": False,
                "provider": provider,
                "available_model_count": available_model_count,
                "error": error,
            }

        metadata = await store_secret(
            user_id=str(current_user["_id"]), provider=provider, api_key=payload.api_key
        )
        return {
            "success": True,
            "provider": provider,
            "available_model_count": available_model_count,
            "secret": metadata,
        }

    @router.delete("/api/user-secrets/{provider}")
    async def remove_user_secret(
        provider: Literal["openai", "google", "kisski"],
        current_user=Depends(get_current_user),
    ):
        deleted = await delete_secret(
            user_id=str(current_user["_id"]), provider=provider
        )
        return {"success": True, "provider": provider, "deleted": deleted}

    return router
