"""Public connection identity and sanitized dispatch failure contracts."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator

from datamodel_workflow.core.errors import InvalidRequest

Provider = Literal["openai", "google", "kisski", "anthropic"]


class ConnectionUnavailable(InvalidRequest):
    """A selected connection cannot authorize a new provider dispatch."""


class ConnectionKeyUnavailable(RuntimeError):
    """Deployment keys are absent or cannot read stored material."""


class CreateConnection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider: Provider
    label: str = Field(min_length=1, max_length=120)
    api_key: SecretStr = Field(min_length=1)

    @field_validator("label")
    @classmethod
    def trimmed_label(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("connection label is required")
        return value

    @field_validator("api_key")
    @classmethod
    def nonblank_key(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().strip():
            raise ValueError("API key is required")
        return value


class ConnectionMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    provider: Provider
    label: str
    status: Literal["active", "revoked"]
    created_at: datetime
    revoked_at: datetime | None
