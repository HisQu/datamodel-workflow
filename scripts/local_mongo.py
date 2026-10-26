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
from typing import TYPE_CHECKING, Final, Literal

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
    """Path A's MongoDB container and volume. Another port gets its own pair, so a second
    installation on the same PC never starts the first one's container on the wrong port."""

    name: str
    volume: str

    @classmethod
    def for_port(cls, port: int) -> MongoContainer:
        if port == DEFAULT_MONGO_PORT:
            return cls(MONGO_CONTAINER, MONGO_VOLUME)
        return cls(f"{MONGO_CONTAINER}-{port}", f"{MONGO_CONTAINER}-{port}-data")


def container_for_port(
    port: int, published_port: Callable[[str], int | None] | None = None
) -> MongoContainer:
    """The container `db-start` and `db-stop` use for this port. Before per-port names,
    every port used `dmw-mongo` and `dmw-mongo-data`: if that container publishes this
    port, it holds this installation's data and stays in use."""
    named = MongoContainer.for_port(port)
    if named.name == MONGO_CONTAINER:
        return named
    published = (published_port or _published_port)(MONGO_CONTAINER)
    return MongoContainer(MONGO_CONTAINER, MONGO_VOLUME) if published == port else named


def start_database(port: int) -> int:
    if port_answers(port):
        _say(f"MongoDB already answers on 127.0.0.1:{port}.")
        return 0
    if shutil.which("docker") is None:
        _say(f"Nothing answers on 127.0.0.1:{port}, and Docker is not installed.")
        _say(_native_service_hint("start"))
        return 1
    container = container_for_port(port)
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


def stop_database(port: int) -> int:
    has_docker = shutil.which("docker") is not None
    container = container_for_port(port) if has_docker else MongoContainer.for_port(port)
    if has_docker and _container_state(container) is not None:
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


def _published_port(name: str) -> int | None:
    """The host port a container publishes MongoDB's 27017 on, running or stopped."""
    completed = subprocess.run(  # noqa: S603 - fixed command
        ["docker", "container", "inspect", "--format", "{{json .HostConfig.PortBindings}}", name],  # noqa: S607
        capture_output=True, text=True, check=False,
    )  # fmt: skip
    if completed.returncode != 0:
        return None
    bindings = json.loads(completed.stdout or "null") or {}
    ports = [binding.get("HostPort") for binding in bindings.get("27017/tcp") or []]
    return next((int(port) for port in ports if port), None)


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
