"""Fakes for the tests of `just db-start` and `just db-stop` (scripts/local_mongo.py and
scripts/local_settings.py): a Docker that records its calls, and fresh readers of an
installation's settings.env. Nothing here starts a container."""

from __future__ import annotations

import importlib
from pathlib import Path
from typing import TYPE_CHECKING, Final, Protocol

if TYPE_CHECKING:
    from types import ModuleType

    import pytest

SCRIPTS: Final = Path(__file__).resolve().parents[3] / "scripts"
DEFAULT_PORT: Final = 27017
OTHER_PORT: Final = 27141


def settings_record(folder: Path) -> object:
    """A fresh reader of an installation's settings.env, as a new `just` process makes."""
    settings = importlib.import_module("local_settings")
    return settings.SettingsContainerRecord(folder / "settings.env")


def settings_text(folder: Path) -> str:
    return (folder / "settings.env").read_text(encoding="utf-8")


class Named(Protocol):
    name: str


class FakeDocker:
    """Records `docker` calls. Containers map a name to its state and what inspecting it
    returns; `run` creates one. `answering` is the set of ports something answers on;
    `images` names a container's image where it is not the pinned one, which makes it as
    outdated as a container from before the replica set. `search` records each start of
    MongoDB Search beside a container, with whether it was light mode."""

    def __init__(self, mongo: ModuleType, containers: dict[str, tuple[str, object]]) -> None:
        self.mongo = mongo
        self.containers = containers
        self.calls: list[tuple[str, ...]] = []
        self.said: list[str] = []
        self.answering: set[int] = set()
        self.daemon_up = True
        self.inspected: list[str] = []
        self.images: dict[str, str] = {}
        self.search: list[tuple[str, bool]] = []

    def install(self, mongo: ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
        self.mongo = mongo
        monkeypatch.setattr(mongo.shutil, "which", lambda _name: "docker")
        monkeypatch.setattr(mongo, "port_answers", lambda port: port in self.answering)
        monkeypatch.setattr(mongo, "_wait_for_container_mongo", lambda _container, _port: 0)
        monkeypatch.setattr(mongo, "_docker", self._docker)
        monkeypatch.setattr(mongo, "_container_state", self._state)
        monkeypatch.setattr(mongo, "_container_current", lambda c: c.name not in self.images)
        monkeypatch.setattr(mongo, "_ensure_network", lambda _container: 0)
        monkeypatch.setattr(mongo, "_start_search", self._start_search)
        monkeypatch.setattr(mongo, "_say", self.said.append)
        monkeypatch.setattr(mongo, "_inspect_container", self._inspect)
        monkeypatch.setattr(mongo, "_docker_available", lambda: self.daemon_up)

    def _inspect(self, name: str) -> object:
        self.inspected.append(name)
        if not self.daemon_up:
            return self.mongo.PortUnknown("error during connect: the Docker daemon is not running")
        found = self.containers.get(name)
        return found[1] if found else self.mongo.ContainerAbsent()

    def _docker(self, *arguments: str) -> None:
        self.calls.append(arguments)
        match arguments:
            case ("run", "--detach", "--name", name, "--publish", publish, "--volume", volume, *_):
                binding = self.mongo.PublishedPort(int(publish.split(":")[1]), volume.split(":")[0])
                self.containers[name] = ("running", binding)
            case ("start", name):
                self.containers[name] = ("running", self.containers[name][1])
            case ("rm", name):
                del self.containers[name]
                self.images.pop(name, None)
            case ("stop", name):
                self.containers[name] = ("exited", self.containers[name][1])
            case _:
                pass

    def _start_search(self, container: Named, *, light: bool) -> int:
        self.search.append((container.name, light))
        return 0

    def _state(self, container: Named) -> str | None:
        found = self.containers.get(container.name)
        return found[0] if found else None


def legacy(mongo: ModuleType, binding: object) -> object:
    return lambda name: binding if name == "dmw-mongo" else mongo.ContainerAbsent()


def published(mongo: ModuleType, port: int, volume: str) -> object:
    return mongo.PublishedPort(port, volume)
