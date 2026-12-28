"""A server installation's front (scripts/deploy_installation.py, scripts/deploy_setup.py,
docs/deploy.md D-2): Caddy on 80 and 443, or the host's own proxy forwarding to `web` on a
loopback address. The installation records its front in deploy.env, the compose command line
follows it, and `check` refuses a `web` the network could reach without the host's proxy. No
Docker: `check --host-only`."""

from __future__ import annotations

import importlib
import os
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path
from typing import TYPE_CHECKING, Final
from uuid import uuid4

import pytest

from tests.support import clear_dmw_environment

if TYPE_CHECKING:
    from collections.abc import Iterator

deploy_setup: Final = importlib.import_module("deploy_setup")
deploy_installation: Final = importlib.import_module("deploy_installation")
docker_labels: Final = importlib.import_module("docker_labels")
DOMAIN: Final = "dmw.example.org"
WEB_ADDRESS: Final = "127.0.0.1:3012"
BACKUP_PROOF_OWNER: Final = "pi8-backup-mount"
# As the gate's job declares this file's containers, one at a time (gate_runner/shards.py).
(CONTAINER,) = importlib.import_module("gate_runner.shards").OWN_CONTAINER_TESTS[
    "tests/setup/test_deploy_setup.py"
]
LIMITS: Final = importlib.import_module("gate_runner.common").limit_arguments(CONTAINER)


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


@pytest.fixture
def backup_restore_volumes() -> Iterator[tuple[str, str]]:
    docker = shutil.which("docker")
    assert docker is not None, "Docker CLI is required for the real-volume backup proof"
    # The proof's own owner label, or the gate run's labels when a gate runs it.
    labels = docker_labels.label_arguments(docker_labels.owned(BACKUP_PROOF_OWNER))
    prefix = f"{BACKUP_PROOF_OWNER}-{uuid4().hex}"
    names = (f"{prefix}-backup", f"{prefix}-restore")
    created: list[str] = []
    try:
        for name in names:
            volume = f"{name}_server-data"
            subprocess.run(  # noqa: S603 - unique test-owned named volume
                [docker, "volume", "create", *labels, volume],
                check=True,
                timeout=30,
            )
            created.append(volume)
        yield names
    finally:
        if created:
            sys.stdout.write(f"Removing exactly these test-created volumes: {created}\n")
            subprocess.run(  # noqa: S603 - only volumes this fixture created
                [docker, "volume", "rm", *created], check=True, timeout=30
            )


# Spec: PI-8/BV-10 step 1: backup lists server files; restore replaces another volume's
# files with that backup, including nested files, using the pinned Mongo image for real.
@pytest.mark.mongo_integration
def test_backup_and_restore_preserve_server_files_and_replace_old_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, backup_restore_volumes: tuple[str, str]
) -> None:
    # _compose_config_passes stands in for mongodump, dropDatabase and mongorestore execs.
    monkeypatch.setattr(deploy_setup, "compose", lambda *_: 0)
    image = deploy_setup.pinned_versions.load().images["mongo"].reference
    labels = docker_labels.label_arguments(docker_labels.owned(BACKUP_PROOF_OWNER))
    docker = ["docker", "run", "--rm", "--network", "none"]
    docker.extend([*LIMITS, *labels])
    # The backup's and the restore's own commands, with the limits a declared job needs beside
    # them; a deploy starts them without (the orchestrator, 27 Dec 2026).
    real = deploy_setup._archive_container  # noqa: SLF001
    monkeypatch.setattr(
        deploy_setup,
        "_archive_container",
        lambda volume, image, *options: real(volume, image, *LIMITS, *options),
    )
    installations = [deploy_installation.Installation(tmp_path / name) for name in ("a", "b")]
    seeds = (
        "mkdir /fixture/nested && printf 'alpha\\n' > /fixture/note.txt"
        " && printf 'beta\\n' > /fixture/nested/item.txt",
        "mkdir /fixture/obsolete && printf 'stale\\n' > /fixture/obsolete/old.txt",
    )
    for installation, name, seed in zip(installations, backup_restore_volumes, seeds, strict=True):
        installation.directory.mkdir()
        installation.environment_file.write_text(f"DEPLOY_NAME={name}\n", encoding="utf-8")
        subprocess.run(  # noqa: S603 - fixed fictional file contents in our own volume
            [*docker, "--volume", f"{name}_server-data:/fixture", image, "sh", "-c", seed],
            check=True,
            timeout=60,
        )

    assert deploy_setup.backup(installations[0]) == 0
    [backup] = (installations[0].directory / "backups").iterdir()
    with tarfile.open(backup / "server-data.tar.gz", "r:gz") as archive:
        assert set(archive.getnames()) == {".", "./note.txt", "./nested", "./nested/item.txt"}
    assert deploy_setup.restore(installations[1], backup) == 0
    restored = subprocess.run(  # noqa: S603 - read only the fictional restore volume
        [
            *docker,
            "--volume",
            f"{backup_restore_volumes[1]}_server-data:/fixture:ro",
            image,
            "sh",
            "-c",
            "cd /fixture && find . -mindepth 1 -print | sort && cat note.txt nested/item.txt",
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
    )
    assert restored.stdout == "./nested\n./nested/item.txt\n./note.txt\nalpha\nbeta\n"


# Spec: the orchestrator, 31 Oct 2026, from batch 19's merge gate (dmw-gate-server-seeding-
# 76f4c7a3-ab8b, stopped under F61): the one-shot containers a backup and a restore start carry the
# deploy's owner label, and inside a gate run the run's labels instead, so the test above leaves
# no container without them on a host where a declared step runs.
@pytest.mark.parametrize(
    ("exported", "expected"),
    [
        ("", {"dmw.owner=deploy-backup"}),
        (
            "dmw.owner=gate dmw.gate-run=dmw-gate-0000abcd fleet.job=fictional-job",
            {"dmw.owner=gate", "dmw.gate-run=dmw-gate-0000abcd", "fleet.job=fictional-job"},
        ),
    ],
)
def test_the_backups_containers_carry_the_deploys_label_or_the_gate_runs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, exported: str, expected: set[str]
) -> None:
    monkeypatch.setenv(docker_labels.ENVIRONMENT_VARIABLE, exported)
    monkeypatch.setattr(deploy_setup, "compose", lambda *_: 0)
    started: list[list[str]] = []

    def run(command: list[str], *_arguments: object, **_options: object) -> object:
        if command[:2] == ["docker", "run"]:
            started.append(command)
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(deploy_setup.subprocess, "run", run)
    installation = deploy_installation.Installation(tmp_path)
    installation.environment_file.write_text("DEPLOY_NAME=fictional\n", encoding="utf-8")

    assert deploy_setup.backup(installation) == 0
    [backup] = (tmp_path / "backups").iterdir()
    assert deploy_setup.restore(installation, backup) == 0
    labels = [
        {command[index + 1] for index, word in enumerate(command) if word == "--label"}
        for command in started
    ]
    assert labels == [expected, expected]


# Spec: the gate's labels reach what a test creates. Every test starts by clearing the DMW_
# environment (conftest's isolated_environment); batch 19's merge gate (07511685c) failed
# because that also cleared the gate's export, so the backup proof's containers went unlabelled.
def test_clearing_the_dmw_environment_keeps_the_gates_docker_labels(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    exported = "dmw.owner=gate fleet.job=fictional-job"
    monkeypatch.setenv(docker_labels.ENVIRONMENT_VARIABLE, exported)
    monkeypatch.setenv("DMW_FICTIONAL__SETTING", "true")

    clear_dmw_environment(monkeypatch)

    assert "DMW_FICTIONAL__SETTING" not in os.environ
    assert docker_labels.owned(BACKUP_PROOF_OWNER) == {
        "dmw.owner": "gate",
        "fleet.job": "fictional-job",
    }
