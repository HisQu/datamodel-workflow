from __future__ import annotations

import asyncio
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Literal

import pytest
from dmw_connect.providers import ProviderReporter, probe_observations


@dataclass(frozen=True)
class Model:
    id: str
    label: str


@dataclass(frozen=True)
class Status:
    provider: Literal["openai", "google", "anthropic"]
    installed: bool
    version: str | None
    auth_state: str
    auth_mode: str
    capability_state: str
    reason_code: str
    models: tuple[Model, ...] = ()


@pytest.mark.asyncio
async def test_gta_status_projection_retains_provider_owned_capability(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    local = ModuleType("gta.completion.local")
    statuses = (
        Status(
            "openai",
            True,
            "1.0.0",
            "signed_in",
            "subscription",
            "unverified",
            "execution_boundary_unverified",
            tuple(Model(f"codex-{index}", f"Codex {index}") for index in range(105)),
        ),
        Status("google", False, None, "unknown", "unknown", "unverified", "cli_absent"),
        Status(
            "anthropic",
            True,
            "2.0.0",
            "signed_in",
            "subscription",
            "ready",
            "capability_verified",
            (Model("default", "Default"), Model("overlong", "x" * 161)),
        ),
    )
    invoked = 0

    async def all_statuses(*, codex_profile=None) -> tuple[Status, ...]:
        nonlocal invoked
        invoked += 1
        assert codex_profile is None
        return statuses

    local.probe_local_providers = all_statuses  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "gta.completion.local", local)
    reported = await probe_observations()
    assert invoked == 1
    assert [item["provider"] for item in reported] == ["openai", "google", "anthropic"]
    assert reported[2]["capability_state"] == "ready"
    assert reported[2]["cli_version"] == "2.0.0"
    assert reported[2]["models"] == [{"id": "default", "label": "Default"}]
    assert reported[0]["capability_state"] == "unverified"
    assert reported[0]["reason_code"] == "execution_boundary_unverified"
    assert len(reported[0]["models"]) == 100
    assert reported[0]["models"][-1]["id"] == "codex-99"
    json.dumps(reported)
    assert reported[1]["installed"] is False
    assert all("credential" not in item for item in reported)


@pytest.mark.asyncio
async def test_probe_failure_cannot_claim_readiness() -> None:
    gate = asyncio.Event()

    async def probe() -> list[dict[str, str]]:
        await gate.wait()
        raise RuntimeError("probe failed")

    reporter = ProviderReporter(probe, refresh_seconds=60)
    assert reporter.current(0) == []
    gate.set()
    await asyncio.sleep(0)
    assert reporter.current(1) == []
    await reporter.close()


@pytest.mark.asyncio
async def test_transport_only_install_reports_no_provider_readiness(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(sys.modules, "gta.completion.local", None)
    assert await probe_observations() == []


@pytest.mark.asyncio
@pytest.mark.parametrize("state,reason", [
    ("blocked", "subscription_auth_required"),
    ("unverified", "cli_version_unverified"),
    ("blocked", "restricted_profile_invalid"),
])
async def test_dedicated_profile_status_preserves_gta_rejection(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, state: str, reason: str,
) -> None:
    local = ModuleType("gta.completion.local")

    @dataclass(frozen=True)
    class Profile:
        state_home: Path
        native_executable: Path | None = None

    native = tmp_path / "native" / "codex.exe"

    async def probe(*, codex_profile) -> tuple[Status, ...]:
        assert codex_profile == Profile(tmp_path, native)
        return (Status("openai", True, "0.159.2", "signed_out",
                       "unknown", state, reason),)

    local.CodexLocalProfile = Profile  # type: ignore[attr-defined]
    local.probe_local_providers = probe  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "gta.completion.local", local)
    result = await probe_observations(codex_home=tmp_path, codex_native_executable=native)
    assert result[0]["capability_state"] == state
    assert result[0]["reason_code"] == reason
    assert result[0]["auth_state"] == "signed_out"
    assert str(tmp_path) not in json.dumps(result)


@pytest.mark.asyncio
async def test_hung_refresh_cannot_renew_cached_provider_readiness() -> None:
    hung = asyncio.Event()
    calls = 0
    async def probe() -> list[dict[str, str]]:
        nonlocal calls
        calls += 1
        if calls == 1:
            return [{"provider": "anthropic", "capability_state": "ready"}]
        await hung.wait()
        return []

    reporter = ProviderReporter(probe, refresh_seconds=60)
    assert reporter.current(0) == []
    await asyncio.sleep(0)
    assert reporter.current(1)[0]["capability_state"] == "ready"
    assert reporter.current(60)[0]["capability_state"] == "ready"
    await asyncio.sleep(0)
    assert calls == 2
    assert reporter.current(61) == []
    assert reporter.current(600) == []
    await reporter.close()


@pytest.mark.asyncio
async def test_timed_out_refresh_recovers_with_later_observations_without_pending_tasks() -> None:
    calls = 0
    cancelled = False
    async def probe():
        nonlocal calls, cancelled
        calls += 1
        if calls == 1:
            try:
                await asyncio.Event().wait()
            finally:
                cancelled = True
        return [{"provider": "anthropic", "capability_state": "ready"}]
    tasks = asyncio.all_tasks()
    reporter = ProviderReporter(probe, refresh_seconds=1, probe_timeout_seconds=0.01)
    assert reporter.current(0) == []
    await asyncio.sleep(0.03)
    assert reporter.current(1) == []
    assert cancelled
    await asyncio.sleep(0.01)
    assert reporter.current(1.01)[0]["capability_state"] == "ready"
    assert calls == 2
    await reporter.close()
    assert asyncio.all_tasks() == tasks
