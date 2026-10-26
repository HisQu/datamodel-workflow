"""`just db-start` and `just db-stop` (README.md, Path A, step A5): MongoDB as the installed
service, or in a Docker container named for its port. Standard library only; the justfile
runs it through scripts/local_setup.py."""

from __future__ import annotations

import json
import platform
import shutil
import socket
import subprocess
import sys
import time
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, Literal, Protocol

if TYPE_CHECKING:
    from collections.abc import Callable

DEFAULT_MONGO_PORT: Final = 27017
MONGO_CONTAINER: Final = "dmw-mongo"
MONGO_VOLUME: Final = "dmw-mongo-data"
MONGO_IMAGE: Final = "mongo:8.0"
MONGO_START_TIMEOUT_SECONDS: Final = 60


def _say(text: str) -> None:
    sys.stdout.write(f"{text}\n")


@dataclass(frozen=True)
class MongoContainer:
    """Path A's MongoDB container and its volume."""

    name: str
    volume: str


LEGACY_CONTAINER: Final = MongoContainer(MONGO_CONTAINER, MONGO_VOLUME)
"""The one container every port used before per-port names; a new 27017 installation
still gets it."""


def _own_container(port: int) -> MongoContainer:
    return MongoContainer(f"{MONGO_CONTAINER}-{port}", f"{MONGO_CONTAINER}-{port}-data")


@dataclass(frozen=True)
class ContainerAbsent:
    pass


@dataclass(frozen=True)
class PublishedPort:
    port: int


@dataclass(frozen=True)
class PortUnknown:
    """The container exists, but which host port it publishes could not be read."""

    detail: str


type LegacyBinding = ContainerAbsent | PublishedPort | PortUnknown


class ContainerRecord(Protocol):
    """Where an installation keeps the container it chose (scripts/local_settings.py)."""

    def recorded(self, port: int) -> MongoContainer | None: ...

    def record(self, container: MongoContainer, port: int) -> None: ...


class ContainerUnresolvedError(Exception):
    """Which container holds this port's data cannot be decided safely."""


def container_for_port(
    port: int, inspect: Callable[[str], LegacyBinding] | None = None
) -> MongoContainer:
    """The container a first `db-start` chooses for this port, when the installation has
    recorded none yet. `dmw-mongo` holds the data
    of the installation whose port it publishes; every other port gets its own container
    and volume, `dmw-mongo-27017` included when `dmw-mongo` belongs to another port. If
    `dmw-mongo` exists but its port cannot be read, nothing is guessed: a wrong guess
    would start an empty database in place of the real one."""
    match (inspect or _inspect_container)(MONGO_CONTAINER):
        case ContainerAbsent():
            return LEGACY_CONTAINER if port == DEFAULT_MONGO_PORT else _own_container(port)
        case PublishedPort(port=published):
            return LEGACY_CONTAINER if published == port else _own_container(port)
        case PortUnknown(detail=detail):
            message = (
                f"The container {MONGO_CONTAINER} exists, but its port could not be read "
                f"({detail}), so it is unclear whether it holds the data for port {port}. "
                f"Check it with `docker port {MONGO_CONTAINER}` and "
                f"`docker inspect {MONGO_CONTAINER}`. If it belongs to no installation of "
                f"yours, `docker rm {MONGO_CONTAINER}` removes it and keeps its data in the "
                f"volume {MONGO_VOLUME}; then run this again."
            )
            raise ContainerUnresolvedError(message)


def start_database(port: int, record: ContainerRecord) -> int:
    if port_answers(port):
        _say(f"MongoDB already answers on 127.0.0.1:{port}.")
        return 0
    if shutil.which("docker") is None:
        _say(f"Nothing answers on 127.0.0.1:{port}, and Docker is not installed.")
        _say(_native_service_hint("start"))
        return 1
    container = record.recorded(port)
    if container is None:
        # The first start chooses once; the record keeps the choice stable from then on.
        try:
            container = container_for_port(port)
        except ContainerUnresolvedError as error:
            _say(str(error))
            return 1
        record.record(container, port)
    state = _container_state(container)
    if state is None:
        _docker(
            "run", "--detach", "--name", container.name,
            "--publish", f"127.0.0.1:{port}:27017",
            "--volume", f"{container.volume}:/data/db", MONGO_IMAGE,
        )  # fmt: skip
    elif state != "running":
        _docker("start", container.name)
    return _wait_for_container_mongo(container, port)


def stop_database(port: int, record: ContainerRecord) -> int:
    if shutil.which("docker") is None:
        _say("Docker is not installed. A natively installed MongoDB runs as a service:")
        _say(_native_service_hint("stop"))
        return 0
    container = record.recorded(port)
    if container is None:
        try:
            container = container_for_port(port)
        except ContainerUnresolvedError as error:
            _say(str(error))
            return 1
    if _container_state(container) is not None:
        _docker("stop", container.name)
        _say(f"Stopped the container {container.name}; its data stays in {container.volume}.")
        return 0
    _say(f"No container {container.name}. A natively installed MongoDB runs as a service:")
    _say(_native_service_hint("stop"))
    return 0


def _container_state(container: MongoContainer) -> str | None:
    completed = subprocess.run(  # noqa: S603 - fixed command
        ["docker", "container", "inspect", "--format", "{{.State.Status}}", container.name],  # noqa: S607
        capture_output=True, text=True, check=False,
    )  # fmt: skip
    return completed.stdout.strip() if completed.returncode == 0 else None


def _inspect_container(name: str) -> LegacyBinding:
    """Whether the container exists, and the host port it publishes MongoDB's 27017 on,
    running or stopped."""
    completed = subprocess.run(  # noqa: S603 - fixed command
        ["docker", "container", "inspect", "--format", "{{json .HostConfig.PortBindings}}", name],  # noqa: S607
        capture_output=True, text=True, check=False,
    )  # fmt: skip
    if completed.returncode != 0:
        if "No such container" in completed.stderr:
            return ContainerAbsent()
        return PortUnknown(completed.stderr.strip() or f"docker exited with {completed.returncode}")
    try:
        bindings = json.loads(completed.stdout or "null") or {}
        ports = [binding.get("HostPort") for binding in bindings.get("27017/tcp") or []]
        published = next((int(port) for port in ports if port), None)
    except (ValueError, AttributeError, TypeError):
        return PortUnknown(f"unexpected port bindings {completed.stdout.strip()!r}")
    if published is None:
        return PortUnknown("it publishes no host port for 27017")
    return PublishedPort(published)


def _wait_for_container_mongo(container: MongoContainer, port: int) -> int:
    deadline = time.monotonic() + MONGO_START_TIMEOUT_SECONDS
    ping = [
        "docker",
        "exec",
        container.name,
        "mongosh",
        "--quiet",
        "--eval",
        "db.runCommand({ ping: 1 }).ok",
    ]
    while time.monotonic() < deadline:
        completed = subprocess.run(ping, capture_output=True, text=True, check=False)  # noqa: S603
        # The ping runs inside the container; the server needs the published port.
        if completed.returncode == 0 and completed.stdout.strip() == "1" and port_answers(port):
            _say(f"MongoDB runs in the container {container.name} on 127.0.0.1:{port}.")
            return 0
        time.sleep(1)
    _say(f"MongoDB did not answer on 127.0.0.1:{port} within {MONGO_START_TIMEOUT_SECONDS} s.")
    _say(f"Its log: docker logs {container.name}; its ports: docker port {container.name}")
    return 1


def _native_service_hint(action: Literal["start", "stop"]) -> str:
    match platform.system():
        case "Windows":
            return f"  In an administrator PowerShell: {action.capitalize()}-Service MongoDB"
        case "Darwin":
            return f"  brew services {action} mongodb-community@8.0"
        case _:
            return f"  sudo systemctl {action} mongod"


def _docker(*arguments: str) -> None:
    subprocess.run(["docker", *arguments], check=True)  # noqa: S603, S607


def port_answers(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=1):
            return True
    except OSError:
        return False
