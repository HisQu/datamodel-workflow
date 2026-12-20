# ruff: noqa: PLR0913, PLR0917
"""Owned database stacks and readiness checks."""

from __future__ import annotations

import contextlib
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

import deployed_release
import mongo_search
from docker_command import START_SECONDS
from mongo_search import SearchStackError

from .common import (
    CPU_LIMIT,
    MEMORY_LIMIT,
    READY_TIMEOUT_SECONDS,
    ROOT,
    TEST_OUTCOMES,
    GateError,
    run,
    tool,
)
from .outcomes import FAILED, RERUN_LIMIT, listed_outcomes, rerun_verdict
from .runs import docker_lines, remove_run
from .watch import ContainerWatch

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from pathlib import Path

    from .phases import PhaseLog
    from .runs import GateRun

EXCHANGE_SERVICES: Final = ("qlever", "nrese")
NRESE_BINARY_IN_IMAGE: Final = "/usr/local/bin/nrese-server"


@dataclass(frozen=True, slots=True)
class Exchange:
    """What compose.exchange.yml declares, read from the file so the gate repeats no value."""

    qlever_port_variable: str
    nrese_port_variable: str
    qlever_port: str
    nrese_port: str
    volumes: tuple[str, ...]
    token: str

    @classmethod
    def read(cls, compose_text: str) -> Exchange:
        token = re.search(r"--access-token (\S+)", compose_text)
        if token is None:
            message = "compose.exchange.yml sets no QLever access token."
            raise GateError(message)
        qlever_variable, qlever_port = port_variable(compose_text, "qlever")
        nrese_variable, nrese_port = port_variable(compose_text, "nrese")
        return cls(
            qlever_port_variable=qlever_variable,
            nrese_port_variable=nrese_variable,
            qlever_port=qlever_port,
            nrese_port=nrese_port,
            volumes=top_level_names(compose_text, "volumes"),
            token=token[1],
        )


def port_variable(compose_text: str, service: str) -> tuple[str, str]:
    """The loopback host-port variable and container port in `${NAME:-default}:port`."""
    block = re.search(rf"^  {service}:\n((?:    .*\n|\n)+)", compose_text, re.MULTILINE)
    port = (
        re.search(r'ports: \["127\.0\.0\.1:\$\{(\w+):-\d+\}:(\d+)"\]', block[1]) if block else None
    )
    if port is None:
        message = f"compose.exchange.yml publishes no configurable loopback port for {service}."
        raise GateError(message)
    return port[1], port[2]


def top_level_names(compose_text: str, section: str) -> tuple[str, ...]:
    block = re.search(rf"^{section}:\n((?:  .*\n?)+)", compose_text, re.MULTILINE)
    return () if block is None else tuple(re.findall(r"^  ([\w.-]+):", block[1], re.MULTILINE))


def exchange_override(gate_run: GateRun, exchange: Exchange, subnet: str) -> str:
    """Compose override: the run's labels on every service, volume and the network, limits,
    and the network's own `subnet` (`mongo_search.free_subnet`)."""
    labels = "{" + ", ".join(f'{key}: "{value}"' for key, value in gate_run.labels.items()) + "}"
    lines = ["services:"]
    for service in EXCHANGE_SERVICES:
        lines += [
            f"  {service}:",
            f"    labels: {labels}",
            f"    mem_limit: {MEMORY_LIMIT}",
            f"    cpus: {CPU_LIMIT}",
            "    logging: {driver: local}",
            f'    ports: !override ["127.0.0.1::{getattr(exchange, f"{service}_port")}"]',
        ]
    lines += ["volumes:", *(f"  {volume}: {{labels: {labels}}}" for volume in exchange.volumes)]
    ipam = f"ipam: {{config: [{{subnet: {subnet}}}]}}"
    lines += ["networks:", f"  default: {{labels: {labels}, {ipam}}}"]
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
    rerun: list[str],
    with_exchange: bool,
    profile: mongo_search.Profile,
    expect_failures: bool = False,  # noqa: PT028 - a gate step whose name starts with test_
) -> str:
    """Start the run's databases on the lane's `profile`, run the server tests against them
    while watching them (watch.py), rerun the failed ones once (`rerun`: the same pytest without
    xdist or a report), and remove what carries the run's ID on every exit. A proof
    (`expect_failures`) takes failing tests as its outcome, neither rerun nor raised: its report
    judges them (proof_run.py); databases that die still fail it."""
    docker = tool("docker")
    environment = {
        **os.environ,
        "PYTHONPATH": os.pathsep.join(
            filter(None, [str(snapshot / "scripts"), os.environ.get("PYTHONPATH", "")])
        ),
        "COMPOSE_PROJECT_NAME": gate_run.exchange_project,
        "DMW_NRESE_IMAGE": nrese_image,
        # The snapshot is no Git work tree: a test that reads an earlier commit (the previous
        # release, server/tests/api/previous_release.py) reads it from the gate's checkout.
        "DMW_TEST_REPOSITORY": str(ROOT),
        # Which commit that is: a fleet lane's job names it (fleet_set.gate_set); on this PC the
        # checkout's tags do (deployed_release.py).
        **({} if deployed_release.VARIABLE in os.environ else previous_release(snapshot)),
        # Progress as each test ends, not when a pipe buffer fills.
        "PYTHONUNBUFFERED": "1",
    }
    compose = [docker, "compose", "-f", "compose.exchange.yml", "-f", ".gate-override.yml"]
    (snapshot / ".gate-override.yml").write_text(
        exchange_override(
            gate_run, exchange, mongo_search.free_subnet(docker, gate_run.exchange_project)
        ),
        encoding="utf-8",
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
                profile=profile,
            )
        watch.observe_server(snapshot)
        (snapshot / "server" / TEST_OUTCOMES).unlink(missing_ok=True)
        try:
            with phases.phase("server-tests") as tests:
                watch.on_death = lambda _why: tests.stop()
                if watch.death is not None:
                    tests.stop()  # it died before: the tests stop as they start
                output = run(pytest, snapshot, environment, phase=tests)
                # A death Docker reported while pytest was ending fails the run too (Sol S2-2).
                watch.stop()
                if watch.death is not None:
                    message = f"the databases died as the server tests ended: {watch.death}"
                    raise GateError(message)  # noqa: TRY301 - the handler below names it
                return output
        except GateError as error:
            if (reason := watch.death) is not None:
                message = f"the server tests were stopped: {reason}"
                raise GateError(message) from error
            if expect_failures:
                return str(error)
            verdict = rerun_failures(snapshot, rerun, environment, phases, watch)
            message = f"{error}\n{verdict}"
            raise GateError(message) from error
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


def rerun_failures(
    snapshot: Path,
    rerun: list[str],
    environment: dict[str, str],
    phases: PhaseLog,
    watch: ContainerWatch,
) -> str:
    """Rerun the failed tests once, alone, against the databases still up: a test that passes
    now is non-deterministic, one that fails again is not (BV-5). The gate stays failed."""
    folder = snapshot / "server"
    failed = sorted(
        nodeid for nodeid, outcome in (listed_outcomes(folder) or {}).items() if outcome == FAILED
    )
    if not failed:
        return "No failed test was listed, so nothing was rerun."
    if len(failed) > RERUN_LIMIT:
        return f"{len(failed)} tests failed, more than {RERUN_LIMIT}: one cause, not rerun."
    (folder / TEST_OUTCOMES).unlink()
    # Outside the phase, so a failing rerun still records the phase as failed.
    with contextlib.suppress(GateError), phases.phase("server-tests-rerun") as phase:
        watch.on_death = lambda _why: phase.stop()
        if watch.death is not None:
            phase.stop()  # it died since the tests stopped: the rerun stops as it starts
        run([*rerun, *failed], snapshot, environment, phase=phase)
    if watch.death is not None:
        return f"The databases died during the rerun ({watch.death}): it shows nothing."
    return rerun_verdict(failed, listed_outcomes(folder))


def nrese_binary(
    docker: str, image: str, gate_run: GateRun, snapshot: Path, environment: Mapping[str, str]
) -> Path:
    """NRESE's binary copied out of the image the stack runs, for the test that runs it as the
    server's child (tests/data/nrese/test_nrese_child_binary.py). The container made for the
    copy never starts; it carries the run's labels, so a run's cleanup finds it if the copy
    is cut short. Docker runs with the stack's own `environment`."""
    target = snapshot / ".local" / "nrese-server"
    target.parent.mkdir(parents=True, exist_ok=True)
    labels = [f"--label={key}={value}" for key, value in gate_run.labels.items()]
    created = docker_lines(docker, "create", *labels, image, env=environment)[-1].strip()
    try:
        docker_lines(
            docker, "cp", f"{created}:{NRESE_BINARY_IN_IMAGE}", str(target), env=environment
        )
    finally:
        docker_lines(docker, "rm", "--volumes", created, env=environment)  # its image's volume too
    return target


def start_databases(
    docker: str,
    snapshot: Path,
    exchange: Exchange,
    gate_run: GateRun,
    environment: dict[str, str],
    compose: list[str],
    *,
    with_exchange: bool,
    profile: mongo_search.Profile,
) -> None:
    """Start the run's stacks and wait until they answer; their addresses go into `environment`.
    The exchange stack comes up while the MongoDB stack starts (scripts/mongo_search.py)."""
    nrese_image = environment.pop("DMW_NRESE_IMAGE")
    environment.pop(exchange.qlever_port_variable, None)
    environment.pop(exchange.nrese_port_variable, None)
    compose_environment = {**environment, "DMW_NRESE_IMAGE": nrese_image}
    readiness: list[tuple[str, Callable[[], bool]]] = []
    if with_exchange:
        services = ", ".join(EXCHANGE_SERVICES)
        print(f"\nStarting {services} ({gate_run.exchange_project}).", flush=True)  # noqa: T201
        up = [*compose, "up", "--detach", *EXCHANGE_SERVICES]
        docker_lines(*up, seconds=START_SECONDS, cwd=snapshot, env=compose_environment)
        qlever_url, nrese_url = (
            "http://"
            + docker_lines(
                *compose,
                "port",
                service,
                getattr(exchange, f"{service}_port"),
                cwd=snapshot,
                env=compose_environment,
            )[0].strip()
            for service in EXCHANGE_SERVICES
        )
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
            "DMW_TEST_NRESE_ROOT": nrese_url,
            "DMW_TEST_NRESE_BINARY": str(
                nrese_binary(docker, nrese_image, gate_run, snapshot, compose_environment)
            ),
            "DMW_TEST_EXCHANGE_RESTART": "1",
        }
    stack = gate_run.search_stack
    print(f"\nStarting {stack.mongo} and {stack.mongot} (MongoDB Search).", flush=True)  # noqa: T201
    try:
        environment["DMW_TEST_MONGO_URL"] = mongo_search.start_disposable(
            docker, stack, gate_run.labels, profile, snapshot
        )
    except SearchStackError as error:
        raise GateError(str(error)) from error
    for label, ready in readiness:
        wait_until(label, ready)


def previous_release(snapshot: Path) -> dict[str, str]:
    """The previous release of the snapshot's commit, from the deploy record in the gate's
    checkout (deployed_release.environment); none for a snapshot that names no commit."""
    named = snapshot / ".gate-head"
    if not named.is_file():
        return {}
    return deployed_release.environment(ROOT, named.read_text(encoding="utf-8").strip())
