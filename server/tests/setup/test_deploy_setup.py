"""A server installation's front (scripts/deploy_installation.py, scripts/deploy_setup.py,
docs/deploy.md D-2): Caddy on 80 and 443, or the host's own proxy forwarding to `web` on a
loopback address. The installation records its front in deploy.env, the compose command line
follows it, and `check` refuses a `web` the network could reach without the host's proxy. No
Docker: `check --host-only`."""

from __future__ import annotations

import importlib
from pathlib import Path
from typing import Final

import pytest

deploy_setup: Final = importlib.import_module("deploy_setup")
deploy_installation: Final = importlib.import_module("deploy_installation")
DOMAIN: Final = "dmw.example.org"
WEB_ADDRESS: Final = "127.0.0.1:3012"


def _configure(directory: Path, *arguments: str) -> int:
    code: int = deploy_setup.main(["--directory", str(directory), "configure", DOMAIN, *arguments])
    return code


def _check(directory: Path) -> int:
    code: int = deploy_setup.main(["--directory", str(directory), "check", "--host-only"])
    return code


def _compose_files(directory: Path) -> list[str]:
    command = deploy_installation.Installation(directory).compose()
    return [Path(command[index + 1]).name for index, word in enumerate(command) if word == "--file"]


def _set_variable(directory: Path, name: str, value: str) -> None:
    environment = directory / "deploy.env"
    lines = environment.read_text(encoding="utf-8").splitlines()
    kept = [line for line in lines if not line.startswith(f"{name}=")]
    environment.write_text("\n".join([*kept, f"{name}={value}"]) + "\n", encoding="utf-8")


@pytest.fixture(autouse=True)
def _compose_config_passes(monkeypatch: pytest.MonkeyPatch) -> None:
    """`check` ends with `docker compose config`; these tests stop at the host's rules."""
    real_run = deploy_setup.subprocess.run

    def run(command: list[str], *arguments: object, **options: object) -> object:
        if command[:2] == ["docker", "compose"]:
            return deploy_setup.subprocess.CompletedProcess(command, 0)
        return real_run(command, *arguments, **options)

    monkeypatch.setattr(deploy_setup.subprocess, "run", run)


def test_behind_the_hosts_proxy_web_is_published_on_loopback_and_caddy_is_left_out(
    tmp_path: Path,
) -> None:
    assert _configure(tmp_path, "--behind-proxy", WEB_ADDRESS) == 0
    installation = deploy_installation.Installation(tmp_path)

    assert installation.front() is deploy_installation.Front.HOST_PROXY
    assert installation.variables()["DEPLOY_WEB_ADDRESS"] == WEB_ADDRESS
    assert "DEPLOY_TLS" not in installation.variables()
    assert installation.origin() == f"https://{DOMAIN}"
    assert _compose_files(tmp_path) == [
        "compose.yaml",
        "compose.production.yml",
        "compose.host-proxy.yml",
    ]
    configuration = (tmp_path / "server" / "dmw.toml").read_text(encoding="utf-8")
    assert f'public_origin = "https://{DOMAIN}"' in configuration
    assert f'iri_base = "https://{DOMAIN}/id"' in configuration
    assert _check(tmp_path) == 0


def test_caddy_stays_the_front_by_default_and_for_an_installation_written_before_the_choice(
    tmp_path: Path,
) -> None:
    assert _configure(tmp_path, "admin@example.org") == 0
    assert _compose_files(tmp_path)[-1] == "compose.caddy.yml"
    assert _check(tmp_path) == 0

    environment = tmp_path / "deploy.env"
    lines = environment.read_text(encoding="utf-8").splitlines()
    environment.write_text(
        "\n".join(line for line in lines if not line.startswith("DEPLOY_FRONT=")) + "\n",
        encoding="utf-8",
    )
    assert deploy_installation.Installation(tmp_path).front() is deploy_installation.Front.CADDY


@pytest.mark.parametrize("address", ["0.0.0.0:3012", "192.0.2.7:3012", "3012", "127.0.0.1:x"])
def test_configure_refuses_a_web_address_the_network_could_reach(
    tmp_path: Path, address: str
) -> None:
    assert _configure(tmp_path, "--behind-proxy", address) == 2
    assert not (tmp_path / "deploy.env").exists()


def test_check_refuses_a_web_address_edited_off_loopback(tmp_path: Path) -> None:
    assert _configure(tmp_path, "--behind-proxy", "[::1]:3012") == 0
    assert _check(tmp_path) == 0

    _set_variable(tmp_path, "DEPLOY_WEB_ADDRESS", "0.0.0.0:3012")
    assert _check(tmp_path) == 1


def test_check_refuses_a_shell_variable_that_would_override_the_checked_address(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert _configure(tmp_path, "--behind-proxy", WEB_ADDRESS) == 0
    monkeypatch.setenv("DEPLOY_WEB_ADDRESS", WEB_ADDRESS)
    assert _check(tmp_path) == 0

    # Compose would bind this one, not deploy.env's.
    monkeypatch.setenv("DEPLOY_WEB_ADDRESS", "0.0.0.0:3012")
    assert _check(tmp_path) == 1


def test_check_refuses_an_inherited_folder_other_than_the_checked_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    checked, other = tmp_path / "a", tmp_path / "b"
    assert _configure(checked, "--behind-proxy", WEB_ADDRESS) == 0
    assert _configure(other, "--behind-proxy", WEB_ADDRESS) == 0
    monkeypatch.setenv("DEPLOY_DIRECTORY", str(checked / "." / "server" / ".."))
    assert _check(checked) == 0

    # Compose would mount the other installation's secrets, or, for an empty one, the default's.
    for inherited in (str(other), ""):
        monkeypatch.setenv("DEPLOY_DIRECTORY", inherited)
        assert _check(checked) == 1


def test_the_front_is_one_choice(tmp_path: Path) -> None:
    assert _configure(tmp_path) == 2
    assert _configure(tmp_path, "admin@example.org", "--behind-proxy", WEB_ADDRESS) == 2
    assert not (tmp_path / "deploy.env").exists()
