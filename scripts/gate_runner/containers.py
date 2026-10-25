# ruff: noqa: PLR0913, PLR0917
"""Owned database stacks and readiness checks."""

from __future__ import annotations

import os
import re
import socket
import subprocess
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import TYPE_CHECKING

from .common import (
    CPU_LIMIT,
    EXCHANGE_OVERRIDE,
    EXCHANGE_PROJECT,
    MEMORY_LIMIT,
    MONGO_CONTAINER,
    OWNER_LABEL,
    READY_TIMEOUT_SECONDS,
    GateError,
    run,
    tool,
)

if TYPE_CHECKING:
    import argparse
    from collections.abc import Callable
    from pathlib import Path


@dataclass(frozen=True, slots=True)
class Exchange:
    """What compose.exchange.yml publishes, read from the file so the gate repeats no value."""

    qlever_port: int
    nrese_port: int
    token: str

    @classmethod
    def read(cls, compose_text: str) -> Exchange:
        token = re.search(r"--access-token (\S+)", compose_text)
        if token is None:
            message = "compose.exchange.yml sets no QLever access token."
            raise GateError(message)
        return cls(
            qlever_port=published_port(compose_text, "qlever"),
            nrese_port=published_port(compose_text, "nrese"),
            token=token[1],
        )


def published_port(compose_text: str, service: str) -> int:
    block = re.search(rf"^  {service}:\n((?:    .*\n|\n)+)", compose_text, re.MULTILINE)
    port = None if block is None else re.search(r'ports: \["127\.0\.0\.1:(\d+):', block[1])
    if port is None:
        message = f"compose.exchange.yml publishes no loopback port for {service}."
        raise GateError(message)
    return int(port[1])


def pinned_mongo_image(compose_text: str) -> str:
    image = re.search(r"^\s*image: (mongo@sha256:[0-9a-f]{64})\s*$", compose_text, re.MULTILINE)
    if image is None:
        message = "compose.yaml pins no mongo image by digest."
        raise GateError(message)
    return image[1]


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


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
    arguments: argparse.Namespace,
    snapshot: Path,
    pytest: list[str],
    exchange: Exchange,
    mongo_image: str,
    nrese_image: str,
) -> str:
    docker = tool("docker")
    port = free_port()
    environment = {
        **os.environ,
        "PYTHONPATH": os.pathsep.join(
            filter(None, [str(snapshot / "scripts"), os.environ.get("PYTHONPATH", "")])
        ),
        "DMW_TEST_MONGO_URL": f"mongodb://127.0.0.1:{port}",
        "COMPOSE_PROJECT_NAME": EXCHANGE_PROJECT,
        "DMW_NRESE_IMAGE": nrese_image,
    }
    compose = [docker, "compose", "-f", "compose.exchange.yml", "-f", ".gate-override.yml"]
    (snapshot / ".gate-override.yml").write_text(EXCHANGE_OVERRIDE, encoding="utf-8")
    failure: BaseException | None = None
    cleanup_errors: list[str] = []
    try:
        run(
            [
                docker,
                "run",
                "--detach",
                "--rm",
                "--name",
                MONGO_CONTAINER,
                "--label",
                OWNER_LABEL,
                "--memory",
                MEMORY_LIMIT,
                "--cpus",
                CPU_LIMIT,
                "--publish",
                f"127.0.0.1:{port}:27017",
                mongo_image,
            ],
            snapshot,
        )
        wait_until(
            "MongoDB",
            lambda: (
                subprocess.run(  # noqa: S603
                    [
                        docker,
                        "exec",
                        MONGO_CONTAINER,
                        "mongosh",
                        "--quiet",
                        "--eval",
                        "db.runCommand({ping: 1}).ok",
                    ],
                    capture_output=True,
                    text=True,
                    check=False,
                ).stdout.strip()
                == "1"
            ),
        )
        if not arguments.only_mongo:
            run([*compose, "up", "--detach", "qlever", "nrese"], snapshot, environment)
            wait_until(
                "QLever and NRESE",
                lambda: (
                    http_ok(
                        f"http://127.0.0.1:{exchange.qlever_port}/?query=ASK%7B%7D", exchange.token
                    )
                    and http_ok(f"http://127.0.0.1:{exchange.nrese_port}/readyz")
                ),
            )
            environment |= {
                "DMW_TEST_QLEVER_URL": f"http://127.0.0.1:{exchange.qlever_port}",
                "DMW_TEST_QLEVER_TOKEN": exchange.token,
                "DMW_TEST_NRESE_URL": f"http://127.0.0.1:{exchange.nrese_port}/dataset/data",
                "DMW_TEST_EXCHANGE_RESTART": "1",
            }
        return run(pytest, snapshot, environment)
    except BaseException as error:
        failure = error
        raise
    finally:
        try:
            if not arguments.only_mongo:
                run([*compose, "down", "--volumes", "--remove-orphans"], snapshot, environment)
        except (GateError, OSError) as error:
            cleanup_errors.append(str(error))
        finally:
            try:
                if container_exists(docker, MONGO_CONTAINER):
                    run(
                        [docker, "rm", "--force", "--volumes", MONGO_CONTAINER],
                        snapshot,
                        quiet=True,
                    )
            except (GateError, OSError) as error:
                cleanup_errors.append(str(error))
        if cleanup_errors:
            message = "cleanup failed: " + "; ".join(cleanup_errors)
            if failure is not None:
                message = f"{failure}; {message}"
            raise GateError(message) from failure


def container_exists(docker: str, container: str) -> bool:
    result = subprocess.run(  # noqa: S603
        [docker, "ps", "--all", "--quiet", "--filter", f"name=^{container}$"],
        capture_output=True,
        text=True,
        check=False,
    )
    return bool(result.stdout.strip())
