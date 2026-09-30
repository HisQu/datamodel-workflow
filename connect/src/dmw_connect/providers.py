"""Translate GTA-owned local probes into non-secret runner observations."""

from __future__ import annotations

import asyncio
import math
from collections.abc import Callable, Coroutine
from contextlib import suppress
from dataclasses import replace
from typing import Any

_PROBE_CLOSE_SECONDS = 2.0
DEFAULT_PROBE_TIMEOUT_SECONDS = 90.0
_MAX_ADVERTISED_MODELS = 100
_MAX_MODEL_FIELD_LENGTH = 160


async def probe_observations() -> list[dict[str, Any]]:
    """Observe installed CLIs and proven capabilities without a model request."""
    try:
        from gta.completion.local import (
            probe_claude_capability,
            probe_local_providers,
        )
    except ImportError:
        # Source-only transport installations have no GTA execution capability.
        return []

    statuses = list(await probe_local_providers())
    for index, status in enumerate(statuses):
        if (
            status.provider == "anthropic"
            and status.installed
            and status.auth_state == "signed_in"
            and status.auth_mode == "subscription"
        ):
            try:
                statuses[index] = await probe_claude_capability()
            except Exception:  # noqa: BLE001 - failed probe cannot grant readiness
                statuses[index] = replace(
                    status,
                    capability_state="unverified",
                    reason_code="capability_probe_failed",
                )
    return [
        {
            "provider": status.provider,
            "installed": status.installed,
            "cli_version": status.version,
            "auth_state": status.auth_state,
            "auth_mode": status.auth_mode,
            "capability_state": status.capability_state,
            "reason_code": status.reason_code,
            "models": [
                {"id": model.id, "label": model.label}
                for model in getattr(status, "models", ())[:_MAX_ADVERTISED_MODELS]
                if 0 < len(model.id) <= _MAX_MODEL_FIELD_LENGTH
                and 0 < len(model.label) <= _MAX_MODEL_FIELD_LENGTH
            ],
        }
        for status in statuses
    ]


class ProviderProbeUnavailable(RuntimeError):
    """Local observation failed without exposing provider diagnostic details."""


async def bounded_probe(
    probe: Callable[[], Coroutine[Any, Any, list[dict[str, Any]]]] = probe_observations,
    *, timeout_seconds: float = DEFAULT_PROBE_TIMEOUT_SECONDS,
) -> list[dict[str, Any]]:
    """Bound the shared observation operation, including GTA-owned SDK cleanup."""
    if not math.isfinite(timeout_seconds) or timeout_seconds <= 0:
        raise ValueError("Probe timeout must be positive and finite")
    try:
        return await asyncio.wait_for(probe(), timeout_seconds)
    except Exception as error:  # noqa: BLE001 - provider diagnostics must stay local
        raise ProviderProbeUnavailable("Provider probe unavailable") from error


class ProviderReporter:
    """Refresh probes outside the heartbeat path and keep only observed status."""

    def __init__(
        self,
        probe: Callable[
            [], Coroutine[Any, Any, list[dict[str, Any]]]
        ] = probe_observations,
        *,
        refresh_seconds: float = 60,
        probe_timeout_seconds: float = DEFAULT_PROBE_TIMEOUT_SECONDS,
    ) -> None:
        if not math.isfinite(probe_timeout_seconds) or probe_timeout_seconds <= 0:
            raise ValueError("Probe timeout must be positive and finite")
        self.probe_timeout_seconds = probe_timeout_seconds
        self.probe = probe
        self.refresh_seconds = refresh_seconds
        self.last_start = float("-inf")
        self.pending: asyncio.Task[list[dict[str, Any]]] | None = None
        self.observations: list[dict[str, Any]] = []
        self.last_observation = float("-inf")

    def current(self, now: float) -> list[dict[str, Any]]:
        if self.pending is not None and self.pending.done():
            try:
                self.observations = self.pending.result()
                self.last_observation = now
            except Exception:  # noqa: BLE001 - fail closed on probe errors
                self.observations = []
            self.pending = None
        # Heartbeats prove transport liveness, not the age of a provider probe.
        if now - self.last_observation >= self.refresh_seconds:
            self.observations = []
        if self.pending is None and now - self.last_start >= self.refresh_seconds:
            self.pending = asyncio.create_task(bounded_probe(self.probe, timeout_seconds=self.probe_timeout_seconds))
            self.last_start = now
        return self.observations.copy()

    async def close(self) -> None:
        if self.pending is not None:
            self.pending.cancel()
            done, _ = await asyncio.wait({self.pending}, timeout=_PROBE_CLOSE_SECONDS)
            if self.pending in done:
                with suppress(asyncio.CancelledError, Exception):
                    self.pending.result()
            else:
                self.pending.add_done_callback(
                    lambda task: task.exception() if not task.cancelled() else None
                )
