"""A Windows fleet gate's own toolchain: what install-toolchain.sh gives the Linux lanes, here in
the host's DMW cache, so the gate needs nothing of the host user's. uv's own Pythons and cache
(the fleet owner on os error 448, 3 Nov 2026 17:43) and its own `just` (the orchestrator's
decision (a), 18:38). local_gate sets them before anything else runs.
"""

from __future__ import annotations

import os
from typing import TYPE_CHECKING, Final

import pinned_versions

from .common import ROOT, run, tool

if TYPE_CHECKING:
    from pathlib import Path

JUST_PACKAGE: Final = "rust-just"
"""The PyPI package with `just`'s release binary, at the version versions.toml pins for `just`."""


def uv_folders(*, fleet_job: bool, platform: str, cache: Path) -> dict[str, str]:
    """What the gate's uv uses on a Windows fleet host: DMW's own Pythons and cache in the host's
    DMW cache, as the Linux lanes' toolchain gives them (install-toolchain.sh env), and no shims
    in the host user's bin. Never the host user's own managed Pythons, whose junctions Windows
    won't let the fleet traverse (os error 448; the fleet-jobs guide, F140). Elsewhere nothing:
    a Linux lane has its toolchain's, a person's own gate keeps that person's uv."""
    if not (fleet_job and platform == "win32"):
        return {}
    return {
        "UV_PYTHON_INSTALL_DIR": str(cache / "python"),
        "UV_CACHE_DIR": str(cache / "uv-cache"),
        "UV_PYTHON_PREFERENCE": "only-managed",
        "UV_PYTHON_INSTALL_BIN": "0",
    }


def just_folders(cache: Path, version: str) -> dict[str, str]:
    """uv's tool folders for the gate's own `just` at `version`: one pair per pin, so a gate
    never runs the one another gate's pin put there (Sol r3 S3)."""
    return {
        "UV_TOOL_DIR": str(cache / "uv-tools" / f"just-{version}"),
        "UV_TOOL_BIN_DIR": str(cache / "uv-tools-bin" / f"just-{version}"),
    }


def bring_own_just(cache: Path) -> None:
    """Installs the `just` versions.toml pins with uv into its `just_folders` and puts their bin
    first on PATH, so `tool("just")` finds it: a Windows fleet host need not have one. An install
    that fails fails the gate."""
    version = pinned_versions.load(ROOT).tools["just"]
    folders = just_folders(cache, version)
    os.environ.update(folders)
    run([tool("uv"), "tool", "install", f"{JUST_PACKAGE}=={version}"], ROOT)
    os.environ["PATH"] = os.pathsep.join([folders["UV_TOOL_BIN_DIR"], os.environ.get("PATH", "")])
