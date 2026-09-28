from __future__ import annotations

import asyncio
import json
import sys
from dataclasses import dataclass, replace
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
async def test_gta_status_projection_includes_claude_verified_boundary(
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
            "unverified",
            "unverified",
        ),
    )
    invoked = 0

    async def all_statuses() -> tuple[Status, ...]:
        return statuses

    async def claude_capability() -> Status:
        nonlocal invoked
        invoked += 1
        return replace(
            statuses[2],
            capability_state="ready",
            reason_code="capability_verified",
            models=(Model("default", "Default"), Model("overlong", "x" * 161)),
        )

    local.probe_local_providers = all_statuses  # type: ignore[attr-defined]
    local.probe_claude_capability = claude_capability  # type: ignore[attr-defined]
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
