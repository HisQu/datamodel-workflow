"""Pure reservation, settlement and allowance rules for connection usage."""

from __future__ import annotations
from dataclasses import dataclass
from typing import Any
from datamodel_workflow.core.completion import Usage
from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from datamodel_workflow.core.usage import (
    MAX_BSON_INTEGER,
    ResourceUsagePolicy,
    UsageContext,
    UsageSummary,
    UsagePolicy,
    UsagePolicyUpdate,
    output_reservation_tokens,
)


@dataclass(frozen=True, kw_only=True)
class UsageReservation:
    """Submission identity, request facts and the token allowance to reserve."""

    reservation_id: str
    estimated_tokens: int
    max_output_tokens: int | None
    estimated_output_tokens: int | None = None
    request_sha256: str | None = None
    requested_model: str | None = None


class UsageLimitExceeded(InvalidRequest):
    """Configured connection or resource allowance denies another transport attempt."""


class UsagePolicyConflict(InvalidRequest):
    """The connection policy changed or cannot be reduced below usage already charged."""


def initial_usage() -> dict[str, Any]:
    """Additive state; the absence of a policy preserves existing dispatch."""
    counters = (
        "policy_version",
        "reserved_calls",
        "completed_calls",
        "pending_calls",
        "unknown_calls",
        "guard_tokens",
    )
    reported = (
        f"reported_{name}_{unit}"
        for name in ("input", "output", "cached_input")
        for unit in ("tokens", "calls")
    )
    return dict.fromkeys((*counters, *reported), 0) | {
        "policy": None,
        "observed_at": None,
    }


def normalize_usage(document: dict[str, Any]) -> dict[str, Any]:
    return {**initial_usage(), **document.get("usage", {})}


def build_usage_summary(document: dict[str, Any]) -> UsageSummary:
    usage = normalize_usage(document)
    summary = {key: usage[key] for key in initial_usage()}
    for name in ("input", "output", "cached_input"):
        if not usage[f"reported_{name}_calls"]:
            summary[f"reported_{name}_tokens"] = None
    return UsageSummary.model_validate(summary)


def calculate_reservation_tokens(
    reservation_id: str,
    estimated_tokens: int,
    max_output_tokens: int | None,
    estimated_output_tokens: int | None,
) -> int:
    rules = (
        (not reservation_id or len(reservation_id) > 120, "invalid_id"),
        (
            type(estimated_tokens) is not int
            or not 0 <= estimated_tokens <= MAX_BSON_INTEGER,
            "invalid_estimated_tokens",
        ),
        (
            max_output_tokens is not None
            and (
                type(max_output_tokens) is not int
                or not 1 <= max_output_tokens <= MAX_BSON_INTEGER
            ),
            "invalid_output_cap",
        ),
    )
    for invalid, code in rules:
        if invalid:
            raise InvalidRequest(
                "invalid usage reservation", code=f"usage.reservation.{code}"
            )
    guard_tokens = estimated_tokens + output_reservation_tokens(
        max_output_tokens, estimated_output_tokens
    )
    if guard_tokens > MAX_BSON_INTEGER:
        raise InvalidRequest(
            "usage reservation exceeds storage integer range",
            code="usage.reservation.storage_limit",
        )
    return guard_tokens


def check_usage_allowance(
    document: dict[str, Any], guard_tokens: int, max_output_tokens: int | None
) -> None:
    usage = normalize_usage(document)
    if (
        usage["reserved_calls"] >= MAX_BSON_INTEGER
        or usage["guard_tokens"] > MAX_BSON_INTEGER - guard_tokens
    ):
        raise UsageLimitExceeded(
            "usage_counter_storage_limit", code="usage.counter.storage_limit"
        )
    policy = usage["policy"]
    if policy is None:
        return
    rules = (
        (
            policy["max_output_tokens"] is not None and max_output_tokens is None,
            "output_cap_required",
        ),
        (usage["reserved_calls"] + 1 > policy["max_calls"], "calls"),
        (
            usage["guard_tokens"] + guard_tokens > policy["max_estimated_tokens"],
            "tokens",
        ),
        (
            policy["max_output_tokens"] is not None
            and max_output_tokens is not None
            and max_output_tokens > policy["max_output_tokens"],
            "output_cap",
        ),
    )
    for exceeded, code in rules:
        if exceeded:
            raise UsageLimitExceeded(
                "connection_usage_limit_exceeded", code=f"usage.limit.{code}"
            )


def reconcile_reported_usage(
    guard_tokens: int, usage: Usage | None
) -> tuple[bool, dict[str, int]]:
    actual = (
        usage.input_tokens + usage.output_tokens
        if usage is not None
        and usage.input_tokens is not None
        and usage.output_tokens is not None
        else None
    )
    complete = actual is not None
    increments = {
        "pending_calls": -1,
        "completed_calls": 1,
        "guard_tokens": actual - guard_tokens if actual is not None else 0,
        "unknown_calls": 0 if complete else 1,
    }
    for name in ("input_tokens", "output_tokens", "cached_input_tokens"):
        value = getattr(usage, name) if usage is not None else None
        if value is not None:
            increments[f"reported_{name}"] = value
            increments[f"reported_{name.replace('_tokens', '_calls')}"] = 1
    return complete, increments


def build_resource_scopes(
    owner_id: str, context: UsageContext
) -> tuple[dict[str, str], ...]:
    project = {"project_id": context.project_id}
    owned = {**project, "owner_id": owner_id}
    identities = [
        {"kind": "project", **project},
        {"kind": "thread", **owned, "thread_id": context.thread_id},
    ]
    if context.batch_id is not None:
        identities.append({"kind": "batch", **owned, "batch_id": context.batch_id})
    return tuple({"_id": json_sha256(identity), **identity} for identity in identities)


def select_usage_charge_scopes(
    owner_id: str,
    connection_id: str,
    connection_mode: str,
    context: UsageContext | None,
    resource_policy: ResourceUsagePolicy,
) -> tuple[bool, tuple[dict[str, str], ...]]:
    """Select the charged identities without allowing configured scopes to disappear."""
    if context is None and any(
        (resource_policy.project, resource_policy.thread, resource_policy.batch)
    ):
        raise IntegrityViolation("resource_usage_scope_unavailable")
    if (
        context is not None
        and context.batch_work
        and context.batch_id is None
        and resource_policy.batch is not None
    ):
        raise IntegrityViolation("batch_usage_scope_unavailable")
    personal = connection_mode == "api" and connection_id != "installation"
    scopes = build_resource_scopes(owner_id, context) if context is not None else ()
    if not personal and not scopes:
        raise IntegrityViolation("resource_usage_scope_unavailable")
    return personal, scopes


def check_usage_policy_update(
    document: dict[str, Any], update: UsagePolicyUpdate
) -> UsagePolicy:
    usage = normalize_usage(document)
    if usage["policy_version"] != update.expected_version:
        raise UsagePolicyConflict("usage_policy_changed", code="usage.policy.stale")
    policy = UsagePolicy.model_validate(update.model_dump(exclude={"expected_version"}))
    if (
        usage["reserved_calls"] > policy.max_calls
        or usage["guard_tokens"] > policy.max_estimated_tokens
    ):
        raise UsagePolicyConflict(
            "usage_policy_below_charged_usage", code="usage.policy.below_charged"
        )
    return policy
