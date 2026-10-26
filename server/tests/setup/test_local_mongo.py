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
DEFAULT_PORT: Final = 27017
OTHER_PORT: Final = 27141


@pytest.fixture
def mongo(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    monkeypatch.syspath_prepend(str(SCRIPTS))
    sys.modules.pop("local_mongo", None)
    return importlib.import_module("local_mongo")


class _Named(Protocol):
    name: str


class FakeDocker:
    """Records `docker` calls. Containers map a name to its state and what inspecting its
    port bindings returns."""

    def __init__(self, containers: dict[str, tuple[str, object]]) -> None:
        self.containers = containers
        self.calls: list[tuple[str, ...]] = []
        self.said: list[str] = []

    def install(self, mongo: ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(mongo.shutil, "which", lambda _name: "docker")
        monkeypatch.setattr(mongo, "port_answers", lambda _port: False)
        monkeypatch.setattr(mongo, "_wait_for_container_mongo", lambda _container, _port: 0)
        monkeypatch.setattr(mongo, "_docker", lambda *arguments: self.calls.append(arguments))
        monkeypatch.setattr(mongo, "_container_state", self._state)
        monkeypatch.setattr(mongo, "_say", self.said.append)
        absent = mongo.ContainerAbsent()
        monkeypatch.setattr(
            mongo,
            "_inspect_container",
            lambda name: self.containers[name][1] if name in self.containers else absent,
        )

    def _state(self, container: _Named) -> str | None:
        found = self.containers.get(container.name)
        return found[0] if found else None


def _legacy(mongo: ModuleType, binding: object) -> object:
    return lambda name: binding if name == "dmw-mongo" else mongo.ContainerAbsent()


@pytest.mark.parametrize(
    ("legacy_port", "requested", "container", "volume"),
    [
        (None, DEFAULT_PORT, "dmw-mongo", "dmw-mongo-data"),
        (None, OTHER_PORT, "dmw-mongo-27141", "dmw-mongo-27141-data"),
        (OTHER_PORT, OTHER_PORT, "dmw-mongo", "dmw-mongo-data"),
        (OTHER_PORT, DEFAULT_PORT, "dmw-mongo-27017", "dmw-mongo-27017-data"),
        (DEFAULT_PORT, DEFAULT_PORT, "dmw-mongo", "dmw-mongo-data"),
        (DEFAULT_PORT, OTHER_PORT, "dmw-mongo-27141", "dmw-mongo-27141-data"),
    ],
)
def test_dmw_mongo_serves_only_the_port_it_publishes(
    mongo: ModuleType, legacy_port: int | None, requested: int, container: str, volume: str
) -> None:
    binding = mongo.ContainerAbsent() if legacy_port is None else mongo.PublishedPort(legacy_port)

    resolved = mongo.container_for_port(requested, _legacy(mongo, binding))

    assert (resolved.name, resolved.volume) == (container, volume)


def test_an_unreadable_legacy_port_stops_with_what_to_check(mongo: ModuleType) -> None:
    unknown = mongo.PortUnknown("it publishes no host port for 27017")

    with pytest.raises(mongo.ContainerUnresolvedError) as raised:
        mongo.container_for_port(OTHER_PORT, _legacy(mongo, unknown))

    message = str(raised.value)
    assert "docker port dmw-mongo" in message
    assert "docker rm dmw-mongo" in message
    assert "dmw-mongo-data" in message


def test_start_and_stop_use_the_legacy_container_on_its_port(
    mongo: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    docker = FakeDocker({"dmw-mongo": ("exited", mongo.PublishedPort(OTHER_PORT))})
    docker.install(mongo, monkeypatch)

    assert mongo.start_database(OTHER_PORT) == 0
    docker.containers["dmw-mongo"] = ("running", mongo.PublishedPort(OTHER_PORT))
    assert mongo.stop_database(OTHER_PORT) == 0

    assert docker.calls == [("start", "dmw-mongo"), ("stop", "dmw-mongo")]


def test_the_default_port_leaves_a_legacy_container_of_another_port_alone(
    mongo: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Review P2: `db-stop` for 27017 stopped the 27141 installation's `dmw-mongo`."""
    docker = FakeDocker({"dmw-mongo": ("running", mongo.PublishedPort(OTHER_PORT))})
    docker.install(mongo, monkeypatch)

    assert mongo.stop_database(DEFAULT_PORT) == 0
    assert docker.calls == [], "the other installation keeps running"

    assert mongo.start_database(DEFAULT_PORT) == 0
    (run,) = docker.calls
    assert run[:4] == ("run", "--detach", "--name", "dmw-mongo-27017")
    assert "127.0.0.1:27017:27017" in run
    assert "dmw-mongo-27017-data:/data/db" in run


@pytest.mark.parametrize("requested", [DEFAULT_PORT, OTHER_PORT])
def test_a_legacy_container_with_an_unreadable_port_is_never_replaced(
    mongo: ModuleType, monkeypatch: pytest.MonkeyPatch, requested: int
) -> None:
    """Review P1: an existing `dmw-mongo` whose port could not be read fell back to a new,
    empty `dmw-mongo-<port>`, so the app silently switched databases."""
    unknown = mongo.PortUnknown("permission denied")
    docker = FakeDocker({"dmw-mongo": ("exited", unknown)})
    docker.install(mongo, monkeypatch)

    assert mongo.start_database(requested) == 1
    assert mongo.stop_database(requested) == 1

    assert docker.calls == [], "no container is created, started or stopped"
    assert all("docker port dmw-mongo" in said for said in docker.said)


def test_a_new_port_gets_a_new_container_with_its_own_volume(
    mongo: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    docker = FakeDocker({"dmw-mongo": ("running", mongo.PublishedPort(DEFAULT_PORT))})
    docker.install(mongo, monkeypatch)

    assert mongo.start_database(OTHER_PORT) == 0

    (run,) = docker.calls
    assert run[:4] == ("run", "--detach", "--name", "dmw-mongo-27141")
    assert "127.0.0.1:27141:27017" in run
    assert "dmw-mongo-27141-data:/data/db" in run


@pytest.mark.parametrize(
    ("returncode", "stdout", "stderr", "expected"),
    [
        (0, '{"27017/tcp":[{"HostIp":"127.0.0.1","HostPort":"27141"}]}\n', "", "published"),
        (1, "", "Error response from daemon: No such container: dmw-mongo\n", "absent"),
        (0, "{}\n", "", "unknown"),
        (0, "null\n", "", "unknown"),
        (0, "not json\n", "", "unknown"),
        (1, "", "error during connect: the Docker daemon is not running\n", "unknown"),
    ],
)
def test_inspecting_tells_absent_from_an_unreadable_port(
    mongo: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    *,
    returncode: int,
    stdout: str,
    stderr: str,
    expected: str,
) -> None:
    def inspect(arguments: list[str], **_options: object) -> subprocess.CompletedProcess[str]:
        assert arguments[:3] == ["docker", "container", "inspect"]
        return subprocess.CompletedProcess(arguments, returncode, stdout, stderr)

    monkeypatch.setattr(mongo.subprocess, "run", inspect)

    binding = mongo._inspect_container("dmw-mongo")  # noqa: SLF001

    match expected:
        case "published":
            assert binding == mongo.PublishedPort(OTHER_PORT)
        case "absent":
            assert binding == mongo.ContainerAbsent()
        case _:
            assert isinstance(binding, mongo.PortUnknown)
