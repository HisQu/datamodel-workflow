from __future__ import annotations

import asyncio
import logging
import os
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field, field_validator

from gta.capabilities import list_available_models
from gta.model_definitions import (
    GOOGLE_API_KEY_ENV,
    KISSKI_API_KEY_ENV,
    OPENAI_API_KEY_ENV,
)

from ..model_catalog import _ensure_kisski_env_aliases

ApiProvider = Literal["openai", "google", "kisski"]
logger = logging.getLogger(__name__)

_PROVIDER_ENV = {
    "openai": OPENAI_API_KEY_ENV,
    "google": GOOGLE_API_KEY_ENV,
    "kisski": KISSKI_API_KEY_ENV,
}
_VALIDATION_LOCK = asyncio.Lock()


class ApiKeyValidationRequest(BaseModel):
    provider: ApiProvider
    api_key: str = Field(min_length=1, max_length=10_000)

    @field_validator("api_key")
    @classmethod
    def strip_api_key(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("api_key must not be empty")
        return stripped


def create_api_keys_router() -> APIRouter:
    router = APIRouter()

    @router.post("/api/api-keys/validate")
    async def validate_api_key(
        payload: ApiKeyValidationRequest,
    ):
        env_name = _PROVIDER_ENV[payload.provider]

        async with _VALIDATION_LOCK:
            previous_value = os.environ.get(env_name)
            os.environ[env_name] = payload.api_key
            try:
                if payload.provider == "kisski":
                    _ensure_kisski_env_aliases()
                available_models = await list_available_models(provider=payload.provider)
            except Exception as exc:
                logger.warning(
                    "API key validation failed for provider '%s': %s",
                    payload.provider,
                    exc,
                )
                return {
                    "success": True,
                    "provider": payload.provider,
                    "valid": False,
                    "available_model_count": 0,
                    "error": "provider_check_failed",
                    "message": (
                        "Der Provider konnte den API Key nicht bestätigen. "
                        "Bitte prüfe den Key und versuche es erneut."
                    ),
                }
            finally:
                if previous_value is None:
                    os.environ.pop(env_name, None)
                else:
                    os.environ[env_name] = previous_value

        provider_models = available_models.get(payload.provider) or []
        return {
            "success": True,
            "provider": payload.provider,
            "valid": len(provider_models) > 0,
            "available_model_count": len(provider_models),
            "error": None if provider_models else "no_models_available",
            "message": None
            if provider_models
            else (
                "Der API Key wurde akzeptiert, aber der Provider liefert keine "
                "verwendbaren Modelle zurück."
            ),
        }

    return router
