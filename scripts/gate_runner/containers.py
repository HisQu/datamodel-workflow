# ruff: noqa: PLR0913, PLR0917
"""Owned database stacks and readiness checks."""

from __future__ import annotations

import contextlib
import os
import re
import socket
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

import mongo_search
from mongo_search import SearchStackError

from .common import (
    CPU_LIMIT,
    MEMORY_LIMIT,
    READY_TIMEOUT_SECONDS,
    GateError,
    run,
    tool,
)
from .runs import remove_run
from .watch import ContainerWatch

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from .phases import PhaseLog
    from .runs import GateRun

TEST_STACK: Final = mongo_search.PROFILES["full-suite"]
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


def test_against_databases(
    snapshot: Path,
    pytest: list[str],
    exchange: Exchange,
    nrese_image: str,
    gate_run: GateRun,
    phases: PhaseLog,
    *,
    with_exchange: bool,
) -> str:
    """Start the run's databases, run the server tests against them while watching them
    (watch.py), and remove what carries the run's ID on every exit."""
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
    watch = ContainerWatch(docker, gate_run)
    watch.start()
    try:
        with phases.phase("databases"):
            start_databases(
                docker,
                snapshot,
                exchange,
                gate_run,
                environment,
                compose,
                with_exchange=with_exchange,
            )
        watch.observe_server(snapshot)
        with phases.phase("server-tests") as tests:
            watch.on_death = lambda _why: tests.stop()
            if watch.death is not None:
                tests.stop()  # it died before: the tests stop as they start
            try:
                return run(pytest, snapshot, environment, phase=tests)
            except GateError as error:
                if watch.death is not None:
                    message = f"the server tests were stopped: {watch.death}"
                    raise GateError(message) from error
                raise
    except BaseException as error:
        failure = error
        raise
    finally:
        watch.stop()
        phases.containers = watch.summary()
        print(f"\nRemoving the resources labelled {gate_run.run_id}.", flush=True)  # noqa: T201
        with phases.phase("cleanup"):
            cleanup_errors = remove_run(docker, gate_run.run_id)
        if cleanup_errors:
            message = "cleanup failed: " + "; ".join(cleanup_errors)
            if failure is not None:
                message = f"{failure}; {message}"
            raise GateError(message) from failure


def start_databases(
    docker: str,
    snapshot: Path,
    exchange: Exchange,
    gate_run: GateRun,
    environment: dict[str, str],
    compose: list[str],
    *,
    with_exchange: bool,
) -> None:
    """Start the run's stacks and wait until they answer; their addresses go into `environment`.
    The exchange stack comes up while the MongoDB stack starts (scripts/mongo_search.py)."""
    compose_environment = {
        "DMW_NRESE_IMAGE": environment.pop("DMW_NRESE_IMAGE"),
        exchange.qlever_port_variable: environment.pop(exchange.qlever_port_variable, ""),
        exchange.nrese_port_variable: environment.pop(exchange.nrese_port_variable, ""),
    }
    readiness: list[tuple[str, Callable[[], bool]]] = []
    if with_exchange:
        qlever_port, nrese_port = free_ports(2)
        compose_environment |= {
            exchange.qlever_port_variable: str(qlever_port),
            exchange.nrese_port_variable: str(nrese_port),
        }
        run(
            [*compose, "up", "--detach", *EXCHANGE_SERVICES],
            snapshot,
            {**environment, **compose_environment},
        )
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
    stack = gate_run.search_stack
    print(f"\nStarting {stack.mongo} and {stack.mongot} (MongoDB Search).", flush=True)  # noqa: T201
    try:
        environment["DMW_TEST_MONGO_URL"] = mongo_search.start_disposable(
            docker, stack, gate_run.labels, TEST_STACK, snapshot
        )
    except SearchStackError as error:
        raise GateError(str(error)) from error
    for label, ready in readiness:
        wait_until(label, ready)
