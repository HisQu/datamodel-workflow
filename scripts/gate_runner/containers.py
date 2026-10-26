# ruff: noqa: PLR0913, PLR0917
"""Owned database stacks and readiness checks."""

from __future__ import annotations

import contextlib
import json
import os
import re
import socket
import subprocess
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from .common import CPU_LIMIT, MEMORY_LIMIT, READY_TIMEOUT_SECONDS, GateError, run, tool
from .runs import docker_lines, remove_run

if TYPE_CHECKING:
    import argparse
    from collections.abc import Callable
    from pathlib import Path

    from .runs import GateRun

MONGO_PORT: Final = 27017
EXCHANGE_SERVICES: Final = ("qlever", "nrese")


@dataclass(frozen=True, slots=True)
class Exchange:
    """What compose.exchange.yml declares, read from the file so the gate repeats no value."""

    qlever_port_variable: str
    nrese_port_variable: str
    volumes: tuple[str, ...]
    token: str

    @classmethod
    def read(cls, compose_text: str) -> Exchange:
        token = re.search(r"--access-token (\S+)", compose_text)
        if token is None:
            message = "compose.exchange.yml sets no QLever access token."
            raise GateError(message)
        return cls(
            qlever_port_variable=port_variable(compose_text, "qlever"),
            nrese_port_variable=port_variable(compose_text, "nrese"),
            volumes=top_level_names(compose_text, "volumes"),
            token=token[1],
        )


def port_variable(compose_text: str, service: str) -> str:
    """The variable that sets the service's loopback host port, `${NAME:-default}` in the file."""
    block = re.search(rf"^  {service}:\n((?:    .*\n|\n)+)", compose_text, re.MULTILINE)
    port = (
        None if block is None else re.search(r'ports: \["127\.0\.0\.1:\$\{(\w+):-\d+\}:', block[1])
    )
    if port is None:
        message = f"compose.exchange.yml publishes no configurable loopback port for {service}."
        raise GateError(message)
    return port[1]


def top_level_names(compose_text: str, section: str) -> tuple[str, ...]:
    block = re.search(rf"^{section}:\n((?:  .*\n?)+)", compose_text, re.MULTILINE)
    return () if block is None else tuple(re.findall(r"^  ([\w.-]+):", block[1], re.MULTILINE))


def pinned_mongo_image(compose_text: str) -> str:
    image = re.search(r"^\s*image: (mongo@sha256:[0-9a-f]{64})\s*$", compose_text, re.MULTILINE)
    if image is None:
        message = "compose.yaml pins no mongo image by digest."
        raise GateError(message)
    return image[1]


def free_ports(count: int) -> list[int]:
    """Distinct loopback ports free right now; all probes stay open so none repeats."""
    with contextlib.ExitStack() as stack:
        probes = [stack.enter_context(socket.socket()) for _ in range(count)]
        for probe in probes:
            probe.bind(("127.0.0.1", 0))
        return [int(probe.getsockname()[1]) for probe in probes]


def exchange_override(gate_run: GateRun, exchange: Exchange) -> str:
    """Compose override: the run's labels on every service, volume and the network, and limits."""
    labels = "{" + ", ".join(f'{key}: "{value}"' for key, value in gate_run.labels.items()) + "}"
    lines = ["services:"]
    for service in EXCHANGE_SERVICES:
        lines += [
            f"  {service}:",
            f"    labels: {labels}",
            f"    mem_limit: {MEMORY_LIMIT}",
            f"    cpus: {CPU_LIMIT}",
        ]
    lines += ["volumes:", *(f"  {volume}: {{labels: {labels}}}" for volume in exchange.volumes)]
    lines += ["networks:", f"  default: {{labels: {labels}}}"]
    return "\n".join(lines) + "\n"


def wait_until(label: str, ready: Callable[[], bool]) -> None:
    deadline = time.monotonic() + READY_TIMEOUT_SECONDS
    while time.monotonic() < deadline:
        if ready():
            return
        time.sleep(2)
    message = f"{label} was not ready after {READY_TIMEOUT_SECONDS} s."
    raise GateError(message)


def http_ok(url: str, token: str = "") -> bool:
    request = urllib.request.Request(  # noqa: S310 - gate builds loopback URLs
        url, headers={"Authorization": f"Bearer {token}"} if token else {}
    )
    try:
        with urllib.request.urlopen(request, timeout=5) as response:  # noqa: S310
            return bool(response.status == 200)
    except (OSError, urllib.error.URLError):
        return False


def mongo_ready(docker: str, container: str) -> bool:
    ping = [
        docker,
        "exec",
        container,
        "mongosh",
        "--quiet",
        "--eval",
        "db.runCommand({ping: 1}).ok",
    ]
    result = subprocess.run(ping, capture_output=True, text=True, check=False)  # noqa: S603
    inspect = [docker, "container", "inspect", "--format", "{{.State.Running}}", container]
    state = subprocess.run(inspect, capture_output=True, text=True, check=False)  # noqa: S603
    if result.returncode != 0 and state.stdout.strip() != "true":
        # Started with --rm, so its log is gone with it; waiting longer cannot help.
        message = (
            f"{container} stopped while starting. Run its image by hand on this host "
            "(`docker run --rm <image>`) to read why."
        )
        raise GateError(message)
    return result.stdout.strip() == "1"


def start_mongo(docker: str, gate_run: GateRun, image: str, snapshot: Path) -> str:
    """Start the run's MongoDB on a port Docker picks; its loopback address."""
    labels = [f"{key}={value}" for key, value in gate_run.labels.items()]
    inspect = ["image", "inspect", image, "--format", "{{json .Config.Volumes}}"]
    try:
        declared = docker_lines(docker, *inspect)
    except GateError:
        run([docker, "pull", image], snapshot)
        declared = docker_lines(docker, *inspect)
    volumes: dict[str, object] = json.loads(declared[0]) or {}
    # The image's declared volumes live in the container's memory: a disposable database needs
    # no disk, and on a Docker Desktop disk each index build waits for fsync (70 times slower).
    mounts = [argument for path in volumes for argument in ("--tmpfs", path)]
    run(
        [
            docker,
            "run",
            "--detach",
            "--rm",
            "--name",
            gate_run.mongo_container,
            *(argument for label in labels for argument in ("--label", label)),
            *mounts,
            "--memory",
            MEMORY_LIMIT,
            "--cpus",
            CPU_LIMIT,
            "--publish",
            f"127.0.0.1::{MONGO_PORT}",
            image,
        ],
        snapshot,
    )
    published = docker_lines(docker, "port", gate_run.mongo_container, str(MONGO_PORT))
    address = next((line for line in published if line.startswith("127.0.0.1:")), None)
    if address is None:
        message = f"{gate_run.mongo_container} publishes no loopback port: {published}"
        raise GateError(message)
    return address


def test_against_databases(
    arguments: argparse.Namespace,
    snapshot: Path,
    pytest: list[str],
    exchange: Exchange,
    mongo_image: str,
    nrese_image: str,
    gate_run: GateRun,
) -> str:
    docker = tool("docker")
    environment = {
        **os.environ,
        "PYTHONPATH": os.pathsep.join(
            filter(None, [str(snapshot / "scripts"), os.environ.get("PYTHONPATH", "")])
        ),
        "COMPOSE_PROJECT_NAME": gate_run.exchange_project,
        "DMW_NRESE_IMAGE": nrese_image,
        # Progress as each test ends, not when a pipe buffer fills.
        "PYTHONUNBUFFERED": "1",
    }
    compose = [docker, "compose", "-f", "compose.exchange.yml", "-f", ".gate-override.yml"]
    (snapshot / ".gate-override.yml").write_text(
        exchange_override(gate_run, exchange), encoding="utf-8"
    )
    failure: BaseException | None = None
    try:
        mongo = start_mongo(docker, gate_run, mongo_image, snapshot)
        environment["DMW_TEST_MONGO_URL"] = f"mongodb://{mongo}"
        # Start everything first, then wait: the stacks come up side by side.
        readiness = [("MongoDB", lambda: mongo_ready(docker, gate_run.mongo_container))]
        if not arguments.only_mongo:
            qlever_port, nrese_port = free_ports(2)
            environment |= {
                exchange.qlever_port_variable: str(qlever_port),
                exchange.nrese_port_variable: str(nrese_port),
            }
            run([*compose, "up", "--detach", *EXCHANGE_SERVICES], snapshot, environment)
            qlever_url = f"http://127.0.0.1:{qlever_port}"
            nrese_url = f"http://127.0.0.1:{nrese_port}"
            readiness.append(
                (
                    "QLever and NRESE",
                    lambda: (
                        http_ok(f"{qlever_url}/?query=ASK%7B%7D", exchange.token)
                        and http_ok(f"{nrese_url}/readyz")
                    ),
                )
            )
            environment |= {
                "DMW_TEST_QLEVER_URL": qlever_url,
                "DMW_TEST_QLEVER_TOKEN": exchange.token,
                "DMW_TEST_NRESE_URL": f"{nrese_url}/dataset/data",
                "DMW_TEST_EXCHANGE_RESTART": "1",
            }
        for label, ready in readiness:
            wait_until(label, ready)
        return run(pytest, snapshot, environment)
    except BaseException as error:
        failure = error
        raise
    finally:
        print(f"\nRemoving the resources labelled {gate_run.run_id}.", flush=True)  # noqa: T201
        if cleanup_errors := remove_run(docker, gate_run.run_id):
            message = "cleanup failed: " + "; ".join(cleanup_errors)
            if failure is not None:
                message = f"{failure}; {message}"
            raise GateError(message) from failure
