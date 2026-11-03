"""The gate run's uv environment (scripts/gate_runner/local_run.py): the snapshot's own
environments, and on a Windows fleet host DMW's own Pythons and cache. Moved out of
test_gate.py with the Windows case, which would have taken that file over its size limit."""

from __future__ import annotations

import os
import sys
import tomllib
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from tests.setup.gate_support import gate_unit

if TYPE_CHECKING:
    from types import ModuleType


# Spec: docs-pass brief and Sol r2 on slice 3: the snapshot syncs its own environments, each
# project its own .venv, even when the host sets UV_NO_SYNC or points uv at another environment
# (UV_PROJECT_ENVIRONMENT); the gate runs uv only in the snapshot, so it drops both for its run.
@pytest.mark.parametrize("gate", ["local_run"], indirect=True)
@pytest.mark.parametrize(
    ("variable", "value"),
    [("UV_NO_SYNC", "1"), ("UV_PROJECT_ENVIRONMENT", "/elsewhere/.venv")],
)
def test_the_gate_runs_without_the_hosts_uv_settings(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, variable: str, value: str
) -> None:
    seen: list[str | None] = []
    monkeypatch.setenv(variable, value)
    monkeypatch.setattr(gate, "ROOT", tmp_path)

    def gate_body(*_args: object, **_kwargs: object) -> int:
        seen.append(os.environ.get(variable))
        return 0

    monkeypatch.setattr(gate, "gate", gate_body)
    monkeypatch.setattr(gate, "windows_leftovers", lambda **_kwargs: None)

    assert gate.local_gate(gate_unit(), fleet_job=False) == 0
    assert seen == [None]


# Spec: the fleet owner, 3 Nov 2026 17:43, on dmw-gate-tray-922fccc6-90ae (os error 448), and the
# fleet-jobs guide (F140, Windows): on a Windows fleet host the gate's uv uses DMW's own Pythons and
# cache in the host's DMW folder, as the Linux lanes' toolchain does (install-toolchain.sh env),
# never the host user's own uv Pythons, whose junctions Windows won't let the fleet traverse. A
# Linux lane keeps its toolchain's, and a person's own gate keeps that person's uv.
@pytest.mark.parametrize("gate", ["local_run"], indirect=True)
def test_a_windows_fleet_gate_gives_uv_dmws_own_folders(gate: ModuleType, tmp_path: Path) -> None:
    cache = tmp_path / "dmw-gate"
    assert gate.uv_folders(fleet_job=True, platform="win32", cache=cache) == {
        "UV_PYTHON_INSTALL_DIR": str(cache / "python"),
        "UV_CACHE_DIR": str(cache / "uv-cache"),
        "UV_PYTHON_PREFERENCE": "only-managed",
        "UV_PYTHON_INSTALL_BIN": "0",
        "UV_TOOL_DIR": str(cache / "uv-tools"),
        "UV_TOOL_BIN_DIR": str(cache / "uv-tools-bin"),
    }
    assert gate.uv_folders(fleet_job=False, platform="win32", cache=cache) == {}
    assert gate.uv_folders(fleet_job=True, platform="linux", cache=cache) == {}


# Spec: as above; they hold from before the gate's first uv call, for all the run starts, from
# what the run is: a fleet job, this platform, the host's DMW cache.
@pytest.mark.parametrize("gate", ["local_run"], indirect=True)
def test_the_gate_run_starts_with_its_uv_folders(
    gate: ModuleType, fleet: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cache = tmp_path / "dmw-gate"
    monkeypatch.setattr(gate, "ROOT", tmp_path)
    monkeypatch.setattr(fleet, "HOST_CACHE", cache)
    monkeypatch.setattr(fleet, "HOST_SNAPSHOTS", cache / "gate-snapshots")
    monkeypatch.setenv("FLEET_OUT", str(tmp_path / "out"))
    monkeypatch.setenv("UV_CACHE_DIR", "the host user's own")
    asked: list[dict[str, object]] = []

    def folders(**run: object) -> dict[str, str]:
        asked.append(run)
        return {"UV_CACHE_DIR": "dmw's own"}

    monkeypatch.setattr(gate, "uv_folders", folders)
    seen: list[str | None] = []

    def gate_body(*_args: object, **_kwargs: object) -> int:
        seen.append(os.environ.get("UV_CACHE_DIR"))
        return 0

    monkeypatch.setattr(gate, "gate", gate_body)
    monkeypatch.setattr(gate, "windows_leftovers", lambda **_kwargs: None)

    assert gate.local_gate(gate_unit("tray"), fleet_job=True) == 0
    assert asked == [{"fleet_job": True, "platform": sys.platform, "cache": cache}]
    assert seen == ["dmw's own"]


# Spec: the orchestrator, 3 Nov 2026 18:38, on dmw-gate-tray-99a0a90e-khaleesi ("just is not
# installed"), decision (a): the Windows lane brings its own `just` through uv (rust-just, the
# version pinned) into the same DMW host cache as the uv folders, as the Linux lanes bring their
# toolchain; the host stays untouched. versions.toml is the pin's one owner. Where the gate gives
# uv no tool folders (a Linux lane, a person's own gate), it installs nothing.
@pytest.mark.parametrize("gate", ["local_run"], indirect=True)
def test_a_windows_fleet_gate_brings_its_own_just_first_on_path(
    gate: ModuleType, fleet: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repository = Path(__file__).resolve().parents[3]
    pinned = tomllib.loads((repository / "versions.toml").read_text(encoding="utf-8"))
    just = next(entry["version"] for entry in pinned["tool"] if entry["name"] == "just")
    (tmp_path / "versions.toml").write_bytes((repository / "versions.toml").read_bytes())
    monkeypatch.setattr(gate, "ROOT", tmp_path)
    monkeypatch.setattr(fleet, "HOST_CACHE", tmp_path / "dmw-gate")
    monkeypatch.setattr(fleet, "HOST_SNAPSHOTS", tmp_path / "dmw-gate" / "gate-snapshots")
    monkeypatch.setenv("FLEET_OUT", str(tmp_path / "out"))
    host_path = os.environ.get("PATH", "")
    monkeypatch.setenv("PATH", host_path)
    bin_folder = str(tmp_path / "dmw-gate" / "uv-tools-bin")
    for variable in ("UV_TOOL_DIR", "UV_TOOL_BIN_DIR"):
        monkeypatch.delenv(variable, raising=False)
    events: list[object] = []
    monkeypatch.setattr(gate, "tool", lambda name: name)
    monkeypatch.setattr(gate, "run", lambda argv, *_args, **_kwargs: events.append(argv) or "")

    def gate_body(*_args: object, **_kwargs: object) -> int:
        events.append(os.environ["PATH"].split(os.pathsep)[0])
        return 0

    monkeypatch.setattr(gate, "gate", gate_body)
    monkeypatch.setattr(gate, "windows_leftovers", lambda **_kwargs: None)

    windows = {"UV_TOOL_DIR": "tools", "UV_TOOL_BIN_DIR": bin_folder}
    monkeypatch.setattr(gate, "uv_folders", lambda **_run: windows)
    assert gate.local_gate(gate_unit("tray"), fleet_job=True) == 0
    assert events == [["uv", "tool", "install", f"rust-just=={just}"], bin_folder]

    events.clear()
    monkeypatch.setenv("PATH", host_path)
    monkeypatch.setattr(gate, "uv_folders", lambda **_run: {})
    assert gate.local_gate(gate_unit("tray"), fleet_job=True) == 0
    assert events == [host_path.split(os.pathsep)[0]]
