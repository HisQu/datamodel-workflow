"""MongoDB Search beside a DMW mongod, as Path A (`just db-start`), the gate and the verify
database start it (content.md D-16; docs/decisions-frontend.md F31). mongod runs as a
single-node replica set that names mongot; mongot syncs from it on the stack's own network.
compose.yaml (Path B) cannot import this, so it keeps literal copies of MONGOD_COMMAND and
MONGOT_START, and server/tests/setup/test_mongo_search.py checks them. Standard library only.

As a script it starts and removes the verify database (.claude/skills/verify/SKILL.md, step 1):
  python scripts/mongo_search.py up <name> --owner <task>     prints DMW_TEST_MONGO_URL=...
  python scripts/mongo_search.py down <name>                  removes exactly what `up` made
"""

from __future__ import annotations

import argparse
import os
import secrets
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pinned_versions

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

REPOSITORY_ROOT: Final = Path(__file__).resolve().parents[1]
REPLICA_SET: Final = "rs0"
# Each stack's network names its two members alike, so scripts/mongo/mongot.yml and
# scripts/mongo/replica-set.js serve every stack.
MONGO_ALIAS: Final = "mongo"
MONGOT_ALIAS: Final = "mongot"
MONGOT_GRPC_PORT: Final = 27028
MONGOT_CONFIG: Final = "scripts/mongo/mongot.yml"
REPLICA_SET_SETUP: Final = "scripts/mongo/replica-set.js"
MONGOT_PASSWORD_VARIABLE: Final = "MONGOT_PASSWORD"  # noqa: S105 - the variable's name
PASSWORD_BYTES: Final = 24
READY_TIMEOUT_SECONDS: Final = 120

MONGOD_COMMAND: Final = (
    "mongod",
    "--bind_ip_all",
    "--replSet",
    REPLICA_SET,
    "--setParameter",
    f"mongotHost={MONGOT_ALIAS}:{MONGOT_GRPC_PORT}",
    "--setParameter",
    f"searchIndexManagementHostAndPort={MONGOT_ALIAS}:{MONGOT_GRPC_PORT}",
    "--setParameter",
    "skipAuthenticationToSearchIndexManagementServer=false",
    "--setParameter",
    "useGrpcForSearch=true",
    "--setParameter",
    "searchTLSMode=disabled",
)
"""mongod as the replica-set member mongot syncs from, and the address it reaches mongot at."""

IN_MEMORY_OPLOG: Final = ("--oplogSize", "512")
"""The oplog of a mongod whose data is in memory (the gate, the verify database), in MB. On
tmpfs the default is 5% of the file system with a 990 MB floor, all of it in the container's
memory: in the gate, with the tests' data, it pushed mongod past its limit (OOM-killed in
dmw-gate-56d1202c, 27 Oct 2026). 512 MB keeps a window far beyond what mongot lags behind."""

MONGOT_START: Final = (
    'printf %s "$MONGOT_PASSWORD" > /run/mongot/passwordFile'
    " && chmod 400 /run/mongot/passwordFile && unset MONGOT_PASSWORD"
    " && exec /mongot-community/mongot --config /etc/mongot/mongot.yml"
)
"""mongot's start, run by bash: its password file from the environment, then mongot."""


class SearchStackError(Exception):
    """A step of starting mongod and mongot failed."""


@dataclass(frozen=True, slots=True)
class SearchStack:
    """The containers of one mongod and its mongot, and the network they share."""

    mongo: str
    mongot: str
    network: str

    @classmethod
    def named(cls, prefix: str) -> SearchStack:
        return cls(mongo=f"{prefix}-mongo", mongot=f"{prefix}-mongot", network=f"{prefix}-net")


def new_password() -> str:
    """mongot's password for one start: hex, so it needs no escaping anywhere."""
    return secrets.token_hex(PASSWORD_BYTES)


def label_arguments(labels: Mapping[str, str]) -> list[str]:
    return [argument for key, value in labels.items() for argument in ("--label", f"{key}={value}")]


def mongo_network_arguments(stack: SearchStack) -> list[str]:
    """`docker run` arguments that put mongod on the stack's network, as mongot reaches it."""
    return ["--network", stack.network, "--network-alias", MONGO_ALIAS]


def loopback_url(address: str) -> str:
    """The URL a client on the host uses for a member published on a loopback port: the member
    names itself `mongo`, which only the stack's network resolves."""
    return f"mongodb://{address}/?directConnection=true"


def _docker(argv: list[str], password: str | None = None) -> subprocess.CompletedProcess[str]:
    """Run a Docker command; a password reaches it only through the environment."""
    environment = None if password is None else {**os.environ, MONGOT_PASSWORD_VARIABLE: password}
    return subprocess.run(  # noqa: S603 - argv built here, no shell
        argv,
        env=environment,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def _checked(argv: list[str], password: str | None = None) -> str:
    result = _docker(argv, password)
    if result.returncode != 0:
        detail = (result.stderr.strip() or result.stdout.strip())[-2000:]
        message = f"`{' '.join(argv[:4])} ...` failed (exit {result.returncode}): {detail}"
        raise SearchStackError(message)
    return result.stdout


def create_network(docker: str, stack: SearchStack, labels: Mapping[str, str]) -> None:
    """The stack's network, unless it exists already."""
    if _docker([docker, "network", "inspect", stack.network]).returncode != 0:
        _checked([docker, "network", "create", *label_arguments(labels), stack.network])


def prepare_replica_set(docker: str, stack: SearchStack, password: str, root: Path) -> None:
    """Initiate the replica set if it is new, wait for the primary, and give mongot's user this
    password (scripts/mongo/replica-set.js). mongod must answer already."""
    script = (root / REPLICA_SET_SETUP).read_text(encoding="utf-8")
    exec_argv = [docker, "exec", "--env", MONGOT_PASSWORD_VARIABLE, stack.mongo]
    _checked([*exec_argv, "mongosh", "--quiet", "--eval", script], password)


def start_mongot(  # noqa: PLR0913
    docker: str,
    stack: SearchStack,
    password: str,
    root: Path,
    *,
    labels: Mapping[str, str],
    memory: str,
    cpus: str | None,
    data: Sequence[str],
) -> None:
    """Start mongot with --rm; `data` mounts its index folder, /data/mongot."""
    config = (root / MONGOT_CONFIG).resolve()
    _checked(
        [
            docker, "run", "--detach", "--rm", "--name", stack.mongot,
            *label_arguments(labels),
            "--network", stack.network, "--network-alias", MONGOT_ALIAS,
            "--memory", memory, *(["--cpus", cpus] if cpus else []),
            "--env", MONGOT_PASSWORD_VARIABLE,
            "--volume", f"{config}:/etc/mongot/mongot.yml:ro",
            "--tmpfs", "/run/mongot",
            *data,
            "--entrypoint", "bash",
            pinned_versions.parse(
                (root / pinned_versions.VERSIONS_FILE).read_text(encoding="utf-8")
            ).images["mongot"].reference,
            "-c", MONGOT_START,
        ],
        password,
    )  # fmt: skip


def mongot_ready(docker: str, stack: SearchStack) -> bool:
    """mongot's health endpoint answers SERVING (HTTP 200). A mongot that stopped fails at once:
    started with --rm, its log went with it, so waiting longer cannot help."""
    probe = [docker, "exec", stack.mongot, "curl", "--silent", "--fail", "localhost:8080/health"]
    if _docker(probe).returncode == 0:
        return True
    state = [docker, "container", "inspect", "--format", "{{.State.Running}}", stack.mongot]
    if _docker(state).stdout.strip() != "true":
        message = (
            f"{stack.mongot} stopped while starting. Start it again without --rm "
            "(scripts/mongo_search.py, start_mongot) and read `docker logs` to see why."
        )
        raise SearchStackError(message)
    return False


def wait_for_mongot(
    docker: str, stack: SearchStack, timeout: float = READY_TIMEOUT_SECONDS
) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if mongot_ready(docker, stack):
            return
        time.sleep(2)
    message = f"{stack.mongot} did not report SERVING within {timeout:.0f} s."
    raise SearchStackError(message)


# ---------------------------------------------------------------- the verify database


def _mongo_answers(docker: str, stack: SearchStack) -> bool:
    ping = [
        docker,
        "exec",
        stack.mongo,
        "mongosh",
        "--quiet",
        "--eval",
        "db.runCommand({ping: 1}).ok",
    ]
    return _docker(ping).stdout.strip() == "1"


def start_disposable(  # noqa: PLR0913
    docker: str,
    stack: SearchStack,
    labels: Mapping[str, str],
    *,
    memory: str,
    mongot_memory: str,
    cpus: str,
    root: Path = REPOSITORY_ROOT,
) -> str:
    """mongod and mongot with their data in memory, mongod on a loopback port Docker picks;
    the URL for DMW_TEST_MONGO_URL. Remove them with `remove_disposable`."""
    images = pinned_versions.parse((root / pinned_versions.VERSIONS_FILE).read_text("utf-8")).images
    create_network(docker, stack, labels)
    _checked(
        [
            docker, "run", "--detach", "--rm", "--name", stack.mongo,
            *label_arguments(labels), *mongo_network_arguments(stack),
            "--tmpfs", "/data/db", "--tmpfs", "/data/configdb",
            "--memory", memory, "--cpus", cpus,
            "--publish", "127.0.0.1::27017",
            images["mongo"].reference, *MONGOD_COMMAND, *IN_MEMORY_OPLOG,
        ]
    )  # fmt: skip
    deadline = time.monotonic() + READY_TIMEOUT_SECONDS
    while not _mongo_answers(docker, stack):
        if time.monotonic() > deadline:
            message = f"{stack.mongo} did not answer within {READY_TIMEOUT_SECONDS} s."
            raise SearchStackError(message)
        time.sleep(1)
    password = new_password()
    prepare_replica_set(docker, stack, password, root)
    data = ["--tmpfs", "/data/mongot"]
    start_mongot(
        docker, stack, password, root, labels=labels, memory=mongot_memory, cpus=cpus, data=data
    )
    wait_for_mongot(docker, stack)
    published = _checked([docker, "port", stack.mongo, "27017/tcp"]).splitlines()
    address = next((line for line in published if line.startswith("127.0.0.1:")), None)
    if address is None:
        message = f"{stack.mongo} publishes no loopback port: {published}"
        raise SearchStackError(message)
    return loopback_url(address)


def remove_disposable(docker: str, stack: SearchStack) -> None:
    """Remove exactly the stack's two containers and its network, if they exist."""
    _docker([docker, "rm", "--force", "--volumes", stack.mongot, stack.mongo])
    _docker([docker, "network", "rm", stack.network])


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[1])
    commands = parser.add_subparsers(dest="command", required=True)
    up = commands.add_parser("up", help="start mongod and mongot in memory, print the URL")
    up.add_argument("name", help="the prefix of the containers and network, e.g. dmw-verify-<task>")
    up.add_argument("--owner", required=True, help="the dmw.owner label: your task")
    up.add_argument("--memory", default="1g", help="mongod's memory limit")
    up.add_argument("--mongot-memory", default="1g", help="mongot's memory limit")
    up.add_argument("--cpus", default="1")
    down = commands.add_parser("down", help="remove what `up` started under this name")
    down.add_argument("name")
    options = parser.parse_args(arguments)
    stack = SearchStack.named(options.name)
    if options.command == "down":
        remove_disposable("docker", stack)
        return 0
    try:
        url = start_disposable(
            "docker",
            stack,
            {"dmw.owner": options.owner},
            memory=options.memory,
            mongot_memory=options.mongot_memory,
            cpus=options.cpus,
        )
    except (SearchStackError, OSError) as error:
        remove_disposable("docker", stack)
        sys.stderr.write(f"{error}\nRemoved {stack.mongo}, {stack.mongot} and {stack.network}.\n")
        return 1
    sys.stdout.write(f"DMW_TEST_MONGO_URL={url}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
