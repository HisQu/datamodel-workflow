"""The GTA the server image installs (F125): a server runs it only while it is the configured
pin, and an operator's own command always wins."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.threads.server_keys import installed_gta
from dmw.threads.server_keys.hosts import gta_command
from tests.support import settings_with_local_configuration

if TYPE_CHECKING:
    from pathlib import Path

    import pytest


def _install(directory: Path, requirement: str) -> Path:
    executable = directory / "bin" / "gta"
    executable.parent.mkdir(parents=True)
    executable.write_text("", encoding="utf-8")
    (directory / installed_gta.REQUIREMENT_FILE).write_text(f"{requirement}\n", encoding="utf-8")
    return executable


def test_the_installed_gta_runs_only_while_it_is_the_pin(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(installed_gta, "INSTALL_DIRECTORY", tmp_path / "gta")
    settings = settings_with_local_configuration(tmp_path, "").threads.server_keys
    executable = _install(tmp_path / "gta", settings.gta_requirement)
    assert gta_command(settings) == (str(executable),)

    moved = settings_with_local_configuration(
        tmp_path,
        '[threads.server_keys]\ngta_requirement = "gta @ git+ssh://git@example.org/gta.git@1"\n',
    ).threads.server_keys
    assert gta_command(moved)[:3] == ("uv", "tool", "run")


def test_an_operators_command_wins_over_the_installed_gta(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(installed_gta, "INSTALL_DIRECTORY", tmp_path / "gta")
    configured = settings_with_local_configuration(
        tmp_path, '[threads.server_keys]\ngta_command = ["/srv/gta/bin/gta"]\n'
    ).threads.server_keys
    _install(tmp_path / "gta", configured.gta_requirement)
    assert gta_command(configured) == ("/srv/gta/bin/gta",)
