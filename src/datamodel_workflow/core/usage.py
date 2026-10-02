"""Immutable usage allowances and summary contracts; no runtime I/O."""

from __future__ import annotations
from datetime import datetime
from typing import Literal
from .errors import InvalidRequest
from pydantic import BaseModel, ConfigDict, Field, field_validator

MAX_BSON_INTEGER = (1 << 63) - 1


class UsagePolicy(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    max_calls: int = Field(ge=1, le=MAX_BSON_INTEGER, strict=True)
    max_estimated_tokens: int = Field(ge=1, le=MAX_BSON_INTEGER, strict=True)
    max_output_tokens: int | None = Field(ge=1, le=MAX_BSON_INTEGER, strict=True)


class UsagePolicyUpdate(UsagePolicy):
    expected_version: int = Field(ge=0, le=MAX_BSON_INTEGER, strict=True)


class UsageSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    policy: UsagePolicy | None
    policy_version: int
    reserved_calls: int
    completed_calls: int
    pending_calls: int
    unknown_calls: int
    guard_tokens: int
    reported_input_tokens: int | None
    reported_output_tokens: int | None
    reported_cached_input_tokens: int | None
    reported_input_calls: int
    reported_output_calls: int
    reported_cached_input_calls: int
    source: Literal["local_provider_response"] = "local_provider_response"
    observed_at: datetime | None
    provider_quota_remaining: None = None
    provider_cost: None = None


class ResourceUsagePolicy(BaseModel):
    """Installed call/token allowances; these are not monetary/provider quotas."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    project: UsagePolicy | None = None
    thread: UsagePolicy | None = None
    batch: UsagePolicy | None = None


class UsageContext(BaseModel):
    """Canonical identities supplied by the durable thread claimant."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    project_id: str = Field(min_length=1)
    thread_id: str = Field(min_length=1)
    batch_id: str | None = Field(default=None, min_length=1)
    attempt_id: str | None = Field(default=None, min_length=1)
    batch_work: bool = False


class ConnectionRoutingPolicy(BaseModel):
    """Routes explicitly permitted by the installed project; never fallback order."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    allowed_routes: tuple[Literal["personal", "installation", "local"], ...] = (
        "local",
        "personal",
    )

    @field_validator("allowed_routes")
    @classmethod
    def canonical_routes(
        cls, values: tuple[Literal["personal", "installation", "local"], ...]
    ) -> tuple[Literal["personal", "installation", "local"], ...]:
        if len(set(values)) != len(values):
            raise ValueError("Allowed connection routes must be unique")
        return tuple(sorted(values))


def output_reservation_tokens(
    max_output_tokens: int | None, estimated_output_tokens: int | None
) -> int:
    """A provider ceiling or an explicitly frozen estimate; never invent missing history."""
    value = (
        max_output_tokens if max_output_tokens is not None else estimated_output_tokens
    )
    if type(value) is not int or value <= 0:
        raise InvalidRequest(
            "Prepare this uncapped run again with a positive output token estimate.",
            code="generation.output_estimate_required",
        )
    return value
