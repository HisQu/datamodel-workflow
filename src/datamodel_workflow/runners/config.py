"""Deployment-owned limits for the personal runner transport."""

from __future__ import annotations

from datetime import timedelta
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class RunnerPolicy(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    pairing_ttl_seconds: int = Field(default=300, gt=0)
    max_confirmed_devices: int = Field(default=32, gt=0, le=100)
    heartbeat_interval_seconds: int = Field(default=10, gt=0)
    auth_timeout_seconds: int = Field(default=5, gt=0)
    revocation_check_seconds: int = Field(default=2, gt=0)
    max_frame_chars: int = Field(default=4096, gt=0)
    max_completion_frame_bytes: int = Field(default=1_000_000, gt=0)
    completion_deadline_seconds: int = Field(default=120, gt=0)
    payload_retention_seconds: int = Field(default=3600, gt=0)
    dispatch_poll_seconds: float = Field(default=0.2, gt=0)
    enabled_completion_providers: frozenset[
        Literal["openai", "google", "anthropic"]
    ] = frozenset()

    @model_validator(mode="after")
    def retain_beyond_deadline(self) -> RunnerPolicy:
        if self.payload_retention_seconds <= self.completion_deadline_seconds:
            raise ValueError("runner payload retention must exceed completion deadline")
        return self

    @property
    def online_ttl(self) -> timedelta:
        return timedelta(seconds=self.heartbeat_interval_seconds * 3)
