"""`just db-start` and `just db-stop` (README.md, Path A, step A5): MongoDB in a Docker container
named for its port, as a single-node replica set with MongoDB Search's mongot beside it
(scripts/mongo_search.py), or the installed service. `--light` leaves mongot out, for the
server's light mode (`just server --light`); the installed service has no mongot, so it serves
light mode only. Standard library only; the justfile runs it through scripts/local_setup.py."""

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

import mongo_search
import pinned_versions
from mongo_search import SearchStack, SearchStackError

if TYPE_CHECKING:
    from collections.abc import Callable

DEFAULT_MONGO_PORT: Final = 27017
MONGO_CONTAINER: Final = "dmw-mongo"
MONGO_VOLUME: Final = "dmw-mongo-data"
MONGO_IMAGE: Final = pinned_versions.load().images["mongo"].reference
MONGOT_LABELS: Final = {"dmw.owner": "db-start"}
MONGOT_MEMORY: Final = "1g"
MONGOT_CPUS: Final = "2"
MONGO_START_TIMEOUT_SECONDS: Final = 60
DOCKER_RESPONSE_TIMEOUT_SECONDS: Final = 30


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


def search_stack(container: MongoContainer) -> SearchStack:
    """The container's mongot, `<name>-mongot`, and the network they share, `<name>-net`."""
    return SearchStack(
        mongo=container.name, mongot=f"{container.name}-mongot", network=f"{container.name}-net"
    )


def _own_container(port: int) -> MongoContainer:
    return MongoContainer(f"{MONGO_CONTAINER}-{port}", f"{MONGO_CONTAINER}-{port}-data")


@dataclass(frozen=True)
class ContainerAbsent:
    pass


@dataclass(frozen=True)
class PublishedPort:
    """The container exists and publishes MongoDB's 27017 on this host port."""

    port: int
    volume: str | None = None
    """The named volume mounted at /data/db; None for none or a folder."""


@dataclass(frozen=True)
class PortUnknown:
    """The container exists, but which host port it publishes could not be read."""

    detail: str


type ContainerBinding = ContainerAbsent | PublishedPort | PortUnknown


class ContainerRecord(Protocol):
    """Where an installation keeps the container it chose (scripts/local_settings.py)."""

    def recorded(self, port: int) -> MongoContainer | None: ...

    def record(self, container: MongoContainer, port: int) -> None: ...


class ContainerUnresolvedError(Exception):
    """Which container holds this port's data cannot be decided safely."""


def _check_hint(name: str) -> str:
    return (
        f"Check it with `docker port {name}` and `docker inspect {name}`. If "
        ".local/dmw/settings.env records it for this installation by mistake, remove its "
        "LOCAL_MONGO_CONTAINER, LOCAL_MONGO_VOLUME and LOCAL_MONGO_CONTAINER_PORT lines and "
        "run this again."
    )


def container_for_port(
    port: int, inspect: Callable[[str], ContainerBinding] | None = None
) -> MongoContainer:
    """The container a first `db-start` chooses for this port, when the installation has
    recorded none yet. `dmw-mongo` holds the data of the installation whose port it
    publishes; every other port gets its own container and volume, `dmw-mongo-27017`
    included when `dmw-mongo` belongs to another port. If `dmw-mongo` exists but its port
    cannot be read, nothing is guessed: a wrong guess would start an empty database in
    place of the real one."""
    match (inspect or _inspect_container)(MONGO_CONTAINER):
        case ContainerAbsent():
            return LEGACY_CONTAINER if port == DEFAULT_MONGO_PORT else _own_container(port)
        case PublishedPort(port=published, volume=volume):
            if published != port:
                return _own_container(port)
            if volume is None:
                # `db-start` always mounted a named volume; this one was made another way.
                message = (
                    f"The container {MONGO_CONTAINER} publishes port {port}, but keeps its data "
                    "in no named volume, so `just db-start` cannot record where this "
                    f"installation's data lives. {_check_hint(MONGO_CONTAINER)} Start and stop "
                    "a container you made yourself with Docker directly."
                )
                raise ContainerUnresolvedError(message)
            return MongoContainer(MONGO_CONTAINER, volume)
        case PortUnknown(detail=detail):
            message = (
                f"The container {MONGO_CONTAINER} exists, but its port could not be read "
                f"({detail}), so it is unclear whether it holds the data for port {port}. "
                f"{_check_hint(MONGO_CONTAINER)} If it belongs to no installation of yours, "
                f"`docker rm {MONGO_CONTAINER}` removes it and keeps its data in the volume "
                f"{MONGO_VOLUME}."
            )
            raise ContainerUnresolvedError(message)


def container_exists_as_expected(
    container: MongoContainer,
    port: int,
    inspect: Callable[[str], ContainerBinding] | None = None,
) -> bool:
    """Whether the container exists. If it does, it must publish this port and mount its
    volume: a stale or hand-edited record, or another installation's container under the
    same name, is refused rather than started or stopped."""
    match (inspect or _inspect_container)(container.name):
        case ContainerAbsent():
            return False
        case PublishedPort(port=published, volume=volume) if (
            published == port and volume == container.volume
        ):
            return True
        case PublishedPort(port=published, volume=volume):
            message = (
                f"The container {container.name} should hold this installation's data on "
                f"port {port} in the volume {container.volume}, but it publishes port "
                f"{published} and mounts {volume or 'no named volume'}. It may belong to "
                f"another installation. {_check_hint(container.name)}"
            )
            raise ContainerUnresolvedError(message)
        case PortUnknown(detail=detail):
            message = (
                f"The container {container.name} exists, but its port could not be read "
                f"({detail}). {_check_hint(container.name)}"
            )
            raise ContainerUnresolvedError(message)


def _checked_container(port: int, recorded: MongoContainer | None) -> tuple[MongoContainer, bool]:
    """This port's container, checked against Docker: the recorded one, or the one a first
    start chooses. Also whether it exists."""
    container = recorded or container_for_port(port)
    return container, container_exists_as_expected(container, port)


def start_database(port: int, record: ContainerRecord, *, light: bool = False) -> int:
    answers = port_answers(port)
    try:
        recorded = record.recorded(port)
        if not _docker_available():
            return _start_without_docker(port, answers=answers, recorded=recorded, light=light)
        container, exists = _checked_container(port, recorded)
    except ContainerUnresolvedError as error:
        _say(str(error))
        return 1
    state = _container_state(container) if exists else None
    if answers and state != "running":
        # The installed service, or another program: nothing of DMW's to record.
        _say(f"MongoDB already answers on 127.0.0.1:{port}.")
        return 0 if light else _no_search_beside_it()
    if recorded is None:
        # The first start chooses once; the record keeps the choice stable from then on.
        record.record(container, port)
    if answers and not _running_container_is_current(container, port):
        # Light mode needs no replica set; MongoDB Search does.
        return 0 if light else 1
    if not answers and (code := _start_container(container, port, state)):
        return code
    return _start_search(container, light=light)


def _running_container_is_current(container: MongoContainer, port: int) -> bool:
    """A running container may serve a running server: an outdated one is named, not replaced."""
    _say(f"MongoDB runs in the container {container.name} on 127.0.0.1:{port}.")
    if _container_current(container):
        return True
    _say(
        "Its image, replica-set setup or container limits are outdated: "
        "`just db-stop`, then `just db-start` replaces it on the same data."
    )
    return False


def _start_container(container: MongoContainer, port: int, state: str | None) -> int:
    """Create, replace or start the container, and wait until it answers on the port."""
    if code := _ensure_network(container):
        return code
    if state is None:
        _run_container(container, port)
    elif state != "running" and not _container_current(container):
        # The image, replica-set setup or host limits changed: a new container on the
        # same volume keeps the data.
        _say(
            f"Replacing the container {container.name} with a replica-set member of "
            f"{MONGO_IMAGE}; the data stays."
        )
        _docker("rm", container.name)
        _run_container(container, port)
    elif state != "running":
        _docker("start", container.name)
    return _wait_for_container_mongo(container, port)


def _run_container(container: MongoContainer, port: int) -> None:
    _docker(
        "run", "--detach", "--name", container.name,
        "--publish", f"127.0.0.1:{port}:27017",
        "--volume", f"{container.volume}:/data/db",
        *mongo_search.MONGO_CONTAINER_LIMITS,
        *mongo_search.mongo_network_arguments(search_stack(container)),
        MONGO_IMAGE, *mongo_search.MONGOD_COMMAND,
    )  # fmt: skip


def _ensure_network(container: MongoContainer) -> int:
    """The network the container shares with its mongot, made once."""
    try:
        mongo_search.create_network("docker", search_stack(container), {})
    except SearchStackError as error:
        _say(str(error))
        return 1
    return 0


def _start_search(container: MongoContainer, *, light: bool) -> int:
    """Initiate the container's replica set and start its mongot; in light mode, stop it. A
    running mongot keeps the password it started with."""
    stack = search_stack(container)
    mongot_running = _container_state(MongoContainer(stack.mongot, "")) == "running"
    if mongot_running and not light:
        _say(f"MongoDB Search's mongot runs beside it in the container {stack.mongot}.")
        return 0
    if mongot_running:
        _docker("stop", stack.mongot)
    password = mongo_search.new_password()
    root = mongo_search.REPOSITORY_ROOT
    try:
        mongo_search.prepare_replica_set("docker", stack, password, root)
        if light:
            _say("Light mode: no MongoDB Search. Run the server with `just server --light`.")
            return 0
        mongo_search.start_mongot(
            "docker", stack, password, root,
            labels=MONGOT_LABELS, memory=MONGOT_MEMORY, cpus=MONGOT_CPUS,
            data=["--volume", f"{stack.mongot}-data:/data/mongot"],
        )  # fmt: skip
        mongo_search.wait_for_mongot("docker", stack)
    except SearchStackError as error:
        _say(str(error))
        _say("Without mongot: `just db-start --light`, then `just server --light`.")
        return 1
    _say(f"MongoDB Search's mongot runs beside it in the container {stack.mongot}.")
    return 0


def _no_search_beside_it() -> int:
    _say(
        "It is not DMW's container, so `just db-start` cannot start MongoDB Search's mongot "
        "beside it: mongot runs only in Docker, beside a replica set. Use light mode "
        "(`just db-start --light`, then `just server --light`), or stop that MongoDB and run "
        "`just db-start` with Docker."
    )
    return 1


def _start_without_docker(
    port: int, *, answers: bool, recorded: MongoContainer | None, light: bool
) -> int:
    if answers and recorded is None:
        # The installed service needs no Docker, installed or not, running or not.
        _say(f"MongoDB already answers on 127.0.0.1:{port}.")
        return 0 if light else _no_search_beside_it()
    if recorded is not None:
        _say(
            f"Docker is not installed or does not respond, so the container {recorded.name} "
            "recorded for this installation cannot be checked or started. Start Docker "
            "Desktop (or the Docker service) and run this again."
        )
        return 1
    _say(f"Nothing answers on 127.0.0.1:{port}, and Docker is not installed or does not respond.")
    _say("Start Docker Desktop (or the Docker service), or the installed MongoDB (light mode):")
    _say(_native_service_hint("start"))
    return 1


def stop_database(port: int, record: ContainerRecord) -> int:
    try:
        recorded = record.recorded(port)
    except ContainerUnresolvedError as error:
        _say(str(error))
        return 1
    if not _docker_available():
        if recorded is None:
            _say("Docker is not installed or does not respond.")
            _say("A natively installed MongoDB runs as a service:")
            _say(_native_service_hint("stop"))
            return 0
        _say(
            f"Docker is not installed or does not respond, so the container {recorded.name} "
            "recorded for this installation cannot be stopped. Start Docker Desktop (or the "
            "Docker service) and run this again."
        )
        return 1
    try:
        container, exists = _checked_container(port, recorded)
    except ContainerUnresolvedError as error:
        _say(str(error))
        return 1
    if exists:
        mongot = search_stack(container).mongot
        if _container_state(MongoContainer(mongot, "")) == "running":
            _docker("stop", mongot)
        _docker("stop", container.name)
        _say(f"Stopped the container {container.name}; its data stays in {container.volume}.")
        return 0
    _say(f"No container {container.name}. A natively installed MongoDB runs as a service:")
    _say(_native_service_hint("stop"))
    return 0


def _docker_available() -> bool:
    """Docker is installed and its daemon responds; Docker Desktop may be installed but not
    started."""
    docker = shutil.which("docker")
    if docker is None:
        return False
    try:
        completed = subprocess.run(  # noqa: S603 - fixed command
            [docker, "version", "--format", "{{.Server.Version}}"],
            capture_output=True, text=True, check=False, timeout=DOCKER_RESPONSE_TIMEOUT_SECONDS,
        )  # fmt: skip
    except (OSError, subprocess.TimeoutExpired):
        return False
    return completed.returncode == 0


def _container_state(container: MongoContainer) -> str | None:
    completed = subprocess.run(  # noqa: S603 - fixed command
        ["docker", "container", "inspect", "--format", "{{.State.Status}}", container.name],  # noqa: S607
        capture_output=True, text=True, check=False,
    )  # fmt: skip
    return completed.stdout.strip() if completed.returncode == 0 else None


def _container_current(container: MongoContainer) -> bool:
    """The pinned image, replica-set command, network and shared host limits all match."""
    template = (
        '{"image":{{json .Config.Image}},"command":{{json .Config.Cmd}},'
        '"ulimits":{{json .HostConfig.Ulimits}},"logging":{{json .HostConfig.LogConfig}},'
        '"networks":{{json .NetworkSettings.Networks}}}'
    )
    completed = subprocess.run(  # noqa: S603 - fixed command
        ["docker", "container", "inspect", "--format", template, container.name],  # noqa: S607
        capture_output=True, text=True, check=False,
    )  # fmt: skip
    try:
        found = json.loads(completed.stdout)
    except ValueError:
        return False
    logging = found.get("logging") or {}
    actual_limits = {
        ("--ulimit", f"{limit['Name']}={limit['Soft']}:{limit['Hard']}")
        for limit in found.get("ulimits") or []
    }
    actual_limits.add(("--log-driver", logging.get("Type", "")))
    actual_limits.update(
        ("--log-opt", f"{key}={value}") for key, value in (logging.get("Config") or {}).items()
    )
    limits = mongo_search.MONGO_CONTAINER_LIMITS
    expected_limits = set(zip(limits[::2], limits[1::2], strict=True))
    return bool(
        found.get("image") == MONGO_IMAGE
        and found.get("command") == list(mongo_search.MONGOD_COMMAND)
        and search_stack(container).network in (found.get("networks") or {})
        and expected_limits <= actual_limits
    )


def _inspect_container(name: str) -> ContainerBinding:
    """Whether the container exists, the host port it publishes MongoDB's 27017 on, and the
    named volume at /data/db, running or stopped."""
    template = '{"ports":{{json .HostConfig.PortBindings}},"mounts":{{json .Mounts}}}'
    completed = subprocess.run(  # noqa: S603 - fixed command
        ["docker", "container", "inspect", "--format", template, name],  # noqa: S607
        capture_output=True, text=True, check=False,
    )  # fmt: skip
    if completed.returncode != 0:
        if "No such container" in completed.stderr:
            return ContainerAbsent()
        return PortUnknown(completed.stderr.strip() or f"docker exited with {completed.returncode}")
    try:
        found = json.loads(completed.stdout)
        bindings = found.get("ports") or {}
        ports = [binding.get("HostPort") for binding in bindings.get("27017/tcp") or []]
        published = next((int(port) for port in ports if port), None)
        volume = next(
            (
                mount.get("Name")
                for mount in found.get("mounts") or []
                if mount.get("Type") == "volume" and mount.get("Destination") == "/data/db"
            ),
            None,
        )
    except (ValueError, AttributeError, TypeError):
        return PortUnknown(f"unexpected inspection {completed.stdout.strip()!r}")
    if published is None:
        return PortUnknown("it publishes no host port for 27017")
    return PublishedPort(published, volume)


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
            return f"  brew services {action} mongodb-community"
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
