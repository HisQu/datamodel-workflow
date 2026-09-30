"""Translate GTA-owned local probes into non-secret runner observations."""

from __future__ import annotations

import asyncio
import math
from collections.abc import Callable, Coroutine
from contextlib import suppress
from pathlib import Path
from typing import TYPE_CHECKING, Any, TypedDict

if TYPE_CHECKING:
    from gta.completion.local import CodexLocalProfile, GeminiLocalProfile

_PROBE_CLOSE_SECONDS = 2.0
DEFAULT_PROBE_TIMEOUT_SECONDS = 90.0
_MAX_ADVERTISED_MODELS = 100
_MAX_MODEL_FIELD_LENGTH = 160


class ProfileOptions(TypedDict):
    codex_home: Path | None
    codex_native_executable: Path | None
    gemini_home: Path | None
    gemini_cli_bundle: Path | None
    gemini_node_executable: Path | None


def codex_profile(
    state_home: Path | None,
    native_executable: Path | None,
) -> CodexLocalProfile | None:
    """Compose GTA's explicit profile without inspecting provider state."""
    if state_home is None:
        if native_executable is not None:
            raise ValueError("A Codex executable requires a dedicated Codex home")
        return None
    from gta.completion.local import CodexLocalProfile

    return CodexLocalProfile(state_home, native_executable=native_executable)


def validate_gemini_profile_paths(
    state_home: Path | None,
    cli_bundle: Path | None,
    node_executable: Path | None,
) -> None:
    """Require a complete local configuration without inspecting provider state."""
    paths = (state_home, cli_bundle, node_executable)
    if any(path is not None for path in paths) and any(path is None for path in paths):
        raise ValueError("Gemini requires a dedicated home, CLI bundle and Node executable")


def gemini_profile(
    state_home: Path | None,
    cli_bundle: Path | None,
    node_executable: Path | None,
) -> GeminiLocalProfile | None:
    """Compose GTA's explicit profile without inspecting provider state."""
    validate_gemini_profile_paths(state_home, cli_bundle, node_executable)
    if state_home is None:
        return None
    assert cli_bundle is not None and node_executable is not None
    from gta.completion.local import GeminiLocalProfile

    return GeminiLocalProfile(state_home, cli_bundle, node_executable)


async def probe_observations(
    *,
    codex_home: Path | None = None,
    codex_native_executable: Path | None = None,
    gemini_home: Path | None = None,
    gemini_cli_bundle: Path | None = None,
    gemini_node_executable: Path | None = None,
) -> list[dict[str, Any]]:
    """Observe installed CLIs and proven capabilities without a model request."""
    validate_gemini_profile_paths(gemini_home, gemini_cli_bundle, gemini_node_executable)
    try:
        from gta.completion.local import (
            probe_local_providers,
        )
    except ImportError:
        # Source-only transport installations have no GTA execution capability.
        return []

    statuses = await probe_local_providers(
        codex_profile=codex_profile(codex_home, codex_native_executable),
        gemini_profile=gemini_profile(gemini_home, gemini_cli_bundle, gemini_node_executable),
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
