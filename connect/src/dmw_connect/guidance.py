"""Non-secret next actions derived from Connect's actual observed outcomes."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

from .setup import SignInResult
from .updates import UpdateResult

Action = Literal["manual_install", "recheck", "sign_in", "manual_update", "manual_sign_in", "restart", "inspect_native_outcome", "reselect_package", "renew_pairing", "retry_pairing", "retry_action"]
Component = Literal["pairing", "provider", "connect"]
State = Literal["manual", "observed", "blocked", "auth_process_exited", "handoff_completed", "restart_required", "cancelled", "outcome_unknown", "failed"]

@dataclass(frozen=True)
class Guidance:
    component: str
    state: State
    reason_code: str
    actions: tuple[Action, ...]


def provider_guidance(observation: Mapping[str, object]) -> Guidance:
    """A probe observes readiness; it grants no installer/update authority."""
    provider = str(observation["provider"])
    if not observation.get("installed"):
        return Guidance(provider, "manual", "installation_channel_unknown", ("manual_install", "recheck"))
    if observation.get("auth_state") == "signed_out":
        return Guidance(provider, "observed", "sign_in_required", ("sign_in", "recheck"))
    if observation.get("auth_state") != "signed_in":
        return Guidance(provider, "observed", "authentication_unknown", ("recheck", "manual_sign_in"))
    return Guidance(provider, "observed", "provider_observed", ("recheck", "manual_update"))


def sign_in_guidance(result: SignInResult) -> Guidance:
    if result.state == "auth_process_exited":
        # Even exit zero proves only that the native process exited.
        return Guidance(result.provider, result.state, "authentication_not_rechecked", ("recheck",))
    return Guidance(result.provider, result.state, result.reason_code or "manual_sign_in", ("manual_sign_in", "recheck"))


def update_guidance(result: UpdateResult) -> Guidance:
    actions: tuple[Action, ...] = ("restart", "recheck") if result.state == "restart_required" else ("recheck",)
    if result.state in {"cancelled", "outcome_unknown"}:
        actions = ("inspect_native_outcome", "reselect_package")
    return Guidance("connect", result.state, "installer_handoff_observed", actions)


def failure_guidance(component: Component, action: str) -> Guidance:
    """Fixed public reasons; arbitrary native/network exception text stays private."""
    if component == "pairing":
        return Guidance(component, "failed", "pairing_not_completed", ("renew_pairing", "retry_pairing"))
    if action == "update":
        return Guidance(component, "failed", "update_not_completed", ("manual_install", "reselect_package"))
    if action == "status":
        return Guidance(component, "failed", "probe_not_completed", ("recheck",))
    return Guidance(component, "failed", "action_not_completed", ("recheck", "retry_action"))
