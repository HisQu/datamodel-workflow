"""Spec (ADR-0049 decision 4; orchestrator, 20 Dec): the deploy's check inside the built server
image (`dmw.data.nrese.installed`) says, in words an operator acts on, why the image's NRESE
cannot serve this installation: the host's CPU is below the level the build is made for (never an
illegal instruction at the first run), the binary is not the build of the pin it was archived
for, or the image carries no NRESE at all. A build of its pin on a CPU that has the level passes.
Each binary here is a fictional stand-in that answers `--version` as NRESE does. POSIX only, as
the server image is."""

from __future__ import annotations

import os
from typing import TYPE_CHECKING, Final

import pytest

from dmw.data.nrese.installed import installed_nrese_problems

if TYPE_CHECKING:
    from pathlib import Path

PIN: Final = "0123456789abcdef0123456789abcdef01234567"
CPU_REFUSAL: Final = (
    "error: this binary was built for a CPU with avx2, bmi2, fma, which this one lacks; rebuild "
    "it here (NRESE_TARGET_CPU=native, the default) or for a lower level"
)
"""NRESE's own words when the CPU lacks what the build uses (nrese_store::cpu, f635a6cec)."""

pytestmark = pytest.mark.skipif(os.name != "posix", reason="the server image runs on POSIX")


def _installed(tmp_path: Path, script: str) -> Path:
    """An installation of a stand-in binary whose `--version` runs `script`, built for PIN."""
    (tmp_path / "nrese-server").write_text(f"#!/bin/sh\n{script}\n")
    (tmp_path / "nrese-server").chmod(0o755)
    (tmp_path / "build.json").write_text(f'{{"commit": "{PIN}", "cpu": "x86-64-v3"}}')
    return tmp_path


def test_the_build_of_its_pin_on_a_cpu_that_has_the_level_passes(tmp_path: Path) -> None:
    installed = _installed(tmp_path, f'echo "nrese-server 1.5.0 {PIN}"')
    assert installed_nrese_problems(installed) == []


@pytest.mark.parametrize(
    ("script", "reason"),
    [(f'echo "{CPU_REFUSAL}" >&2; exit 1', CPU_REFUSAL), ("kill -ILL $$", "nothing")],
    ids=["NRESE refuses", "an illegal instruction before it can"],
)
def test_a_host_below_the_builds_cpu_level_is_told_it_cannot_run_nrese(
    tmp_path: Path, script: str, reason: str
) -> None:
    installed = _installed(tmp_path, script)

    (problem,) = installed_nrese_problems(installed)

    # The operator learns which level is missing, that this host cannot run it, what to do,
    # and NRESE's own reason, if it could give one.
    assert "this host's CPU lacks x86-64-v3" in problem
    assert "cannot run here" in problem
    assert "deploy on a host whose CPU has it" in problem
    assert f"NRESE says: {reason}" in problem


def test_a_binary_naming_another_revision_than_its_archived_pin_is_refused(
    tmp_path: Path,
) -> None:
    other = "f" * 40
    installed = _installed(tmp_path, f'echo "nrese-server 1.5.0 {other}"')

    (problem,) = installed_nrese_problems(installed)

    # Both revisions are named, and the way out: build it again, then pack the archive again.
    assert other in problem
    assert f"not the pin it was archived for ({PIN})" in problem
    assert "just nrese-artefact" in problem
    assert "just deploy-archive" in problem


@pytest.mark.parametrize("left_out", ["the binary", "its build record", "everything"])
def test_an_image_without_nrese_says_so_and_how_it_gets_one(tmp_path: Path, left_out: str) -> None:
    installed = _installed(tmp_path, f'echo "nrese-server 1.5.0 {PIN}"')
    if left_out in {"the binary", "everything"}:
        (installed / "nrese-server").unlink()
    if left_out in {"its build record", "everything"}:
        (installed / "build.json").unlink()

    assert installed_nrese_problems(installed) == [
        "the image carries no NRESE at the server's pin (just deploy-archive adds it)"
    ]
