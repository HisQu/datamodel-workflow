"""Explicit provider-owned sign-in handoff; no authentication state is persisted."""

from __future__ import annotations

import asyncio
import os
import subprocess
from dataclasses import dataclass
from typing import Literal

from .client import ConnectionOptions
from .providers import codex_profile, gemini_profile
from .lifecycle import RunnerLease, wait_for_native_exit


@dataclass(frozen=True)
class SignInResult:
    provider: str
    state: Literal["blocked", "manual", "auth_process_exited"]
    reason_code: str | None = None
    documentation_url: str | None = None
    instructions: tuple[str, ...] = ()
    state_home: str | None = None
    exit_code: int | None = None


def sign_in(provider: str, options: ConnectionOptions) -> SignInResult:
    """Execute only GTA's exact interactive auth plan; recheck is a separate action."""
    with RunnerLease():
        return _sign_in(provider, options)


def _sign_in(provider: str, options: ConnectionOptions) -> SignInResult:
    try:
        from gta.completion.local.setup import (
            LocalSignInBlocked, LocalSignInManual, LocalSignInPlan, plan_local_sign_in,
        )
        from gta.completion.errors import InvalidRequestError
    except ImportError:
        return SignInResult(provider, "blocked", reason_code="local_setup_unavailable")
    try:
        plan = asyncio.run(plan_local_sign_in(
            provider,
            codex_profile=codex_profile(options.codex_home, options.codex_native_executable),
            gemini_profile=gemini_profile(options.gemini_home, options.gemini_cli_bundle, options.gemini_node_executable),
        ))
    except InvalidRequestError:
        return SignInResult(provider, "blocked", reason_code="restricted_profile_invalid")
    if isinstance(plan, LocalSignInBlocked):
        return SignInResult(provider, "blocked", reason_code=plan.reason_code)
    if isinstance(plan, LocalSignInManual):
        return SignInResult(provider, "manual", documentation_url=plan.documentation_url,
                            instructions=plan.instructions, state_home=str(plan.state_home))
    if not isinstance(plan, LocalSignInPlan):
        raise RuntimeError("Unsupported provider sign-in plan")
    environment = os.environ.copy()
    environment.update(plan.environment_overrides)
    # Native stdin/stdout/stderr are inherited. No credential/output capture or shell.
    process = subprocess.Popen(plan.argv, env=environment)
    return SignInResult(provider, "auth_process_exited", documentation_url=plan.documentation_url,
                        exit_code=wait_for_native_exit(process))
