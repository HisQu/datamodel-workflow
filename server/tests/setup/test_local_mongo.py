"""`just db-start` and `just db-stop` (scripts/local_mongo.py): each MongoDB port gets its own
container and volume, and an installation from before per-port names keeps its `dmw-mongo`
container and data. Docker is replaced by fakes; nothing here starts a container."""

from __future__ import annotations

import importlib
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Final, Protocol

import pytest

if TYPE_CHECKING:
    from types import ModuleType

SCRIPTS: Final = Path(__file__).resolve().parents[3] / "scripts"
LEGACY_PORT: Final = 27141


@pytest.fixture
def mongo(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    monkeypatch.syspath_prepend(str(SCRIPTS))
    sys.modules.pop("local_mongo", None)
    return importlib.import_module("local_mongo")


class _Named(Protocol):
    name: str


class FakeDocker:
    """Records `docker` calls; containers are a name -> (state, published port) map."""

    def __init__(self, containers: dict[str, tuple[str, int]]) -> None:
        self.containers = containers
        self.calls: list[tuple[str, ...]] = []

    def install(self, mongo: ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(mongo.shutil, "which", lambda _name: "docker")
        monkeypatch.setattr(mongo, "port_answers", lambda _port: False)
        monkeypatch.setattr(mongo, "_wait_for_container_mongo", lambda _container, _port: 0)
        monkeypatch.setattr(mongo, "_docker", lambda *arguments: self.calls.append(arguments))
        monkeypatch.setattr(mongo, "_container_state", self._state)
        monkeypatch.setattr(mongo, "_published_port", self._published_port)

    def _state(self, container: _Named) -> str | None:
        found = self.containers.get(container.name)
        return found[0] if found else None

    def _published_port(self, name: str) -> int | None:
        found = self.containers.get(name)
        return found[1] if found else None


def test_each_mongo_port_gets_its_own_container_and_volume(mongo: ModuleType) -> None:
    default = mongo.MongoContainer.for_port(27017)
    other = mongo.MongoContainer.for_port(LEGACY_PORT)

    assert (default.name, default.volume) == ("dmw-mongo", "dmw-mongo-data")
    assert (other.name, other.volume) == ("dmw-mongo-27141", "dmw-mongo-27141-data")


def test_a_legacy_container_on_the_same_port_keeps_its_data(mongo: ModuleType) -> None:
    def legacy_on(port: int | None) -> object:
        return lambda name: port if name == "dmw-mongo" else None

    kept = mongo.container_for_port(LEGACY_PORT, legacy_on(LEGACY_PORT))
    other_port = mongo.container_for_port(LEGACY_PORT, legacy_on(27017))
    none = mongo.container_for_port(LEGACY_PORT, legacy_on(None))

    assert (kept.name, kept.volume) == ("dmw-mongo", "dmw-mongo-data")
    assert other_port.name == "dmw-mongo-27141", "the default container stays its own"
    assert none.name == "dmw-mongo-27141"


def test_start_and_stop_use_the_legacy_container_on_its_port(
    mongo: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    docker = FakeDocker({"dmw-mongo": ("exited", LEGACY_PORT)})
    docker.install(mongo, monkeypatch)

    assert mongo.start_database(LEGACY_PORT) == 0
    docker.containers["dmw-mongo"] = ("running", LEGACY_PORT)
    assert mongo.stop_database(LEGACY_PORT) == 0

    assert docker.calls == [("start", "dmw-mongo"), ("stop", "dmw-mongo")]


def test_a_new_port_gets_a_new_container_with_its_own_volume(
    mongo: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    docker = FakeDocker({"dmw-mongo": ("running", 27017)})
    docker.install(mongo, monkeypatch)

    assert mongo.start_database(LEGACY_PORT) == 0

    (run,) = docker.calls
    assert run[:4] == ("run", "--detach", "--name", "dmw-mongo-27141")
    assert "127.0.0.1:27141:27017" in run
    assert "dmw-mongo-27141-data:/data/db" in run


@pytest.mark.parametrize(
    ("returncode", "stdout", "expected"),
    [
        (0, '{"27017/tcp":[{"HostIp":"127.0.0.1","HostPort":"27141"}]}\n', LEGACY_PORT),
        (0, "{}\n", None),
        (0, "null\n", None),
        (1, "", None),
    ],
)
def test_the_published_port_is_read_from_docker(
    mongo: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    returncode: int,
    stdout: str,
    expected: int | None,
) -> None:
    def inspect(arguments: list[str], **_options: object) -> subprocess.CompletedProcess[str]:
        assert arguments[:3] == ["docker", "container", "inspect"]
        return subprocess.CompletedProcess(arguments, returncode, stdout, "")

    monkeypatch.setattr(mongo.subprocess, "run", inspect)

    assert mongo._published_port("dmw-mongo") == expected  # noqa: SLF001
