"""MongoDB Search beside a DMW mongod, as Path A (`just db-start`) starts it, and the one
disposable test stack, which the gate, cloud CI and the verify database start (content.md D-16;
docs/decisions-frontend.md F31). mongod runs as a single-node replica set that names mongot;
mongot syncs from it on the stack's own network. compose.yaml (Path B) cannot import this, so it
keeps literal copies of MONGOD_COMMAND and MONGOT_START, and
server/tests/setup/test_mongo_search.py checks them. Only the disposable stack's mongod carries
DISPOSABLE_MARKER, which the server's tests require of any MongoDB they write to (F144).
Standard library only.

As a script it starts and removes a disposable stack (`just verify`; cloud CI):
  python scripts/mongo_search.py run --owner <task> <name> <command>
        starts it, runs the command with DMW_TEST_MONGO_URL set, and removes it on every exit
  python scripts/mongo_search.py up <name> --owner <task> [--profile full-suite]
        prints DMW_TEST_MONGO_URL=...; `down <name>` removes exactly what `up` made
  python scripts/mongo_search.py subnet <network>
        prints a free subnet for another test network (`free_subnet`)
"""

from __future__ import annotations

import argparse
import hashlib
import ipaddress
import os
import re
import secrets
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pinned_versions
from docker_command import COMMAND_SECONDS, START_SECONDS, DockerUnanswered, run_docker
from docker_labels import label_arguments, owned

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence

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
PING: Final = "db.runCommand({ping: 1}).ok"
TEST_SUBNETS: Final = ipaddress.IPv4Network("10.213.0.0/16")
"""Where test networks take their /24 (`free_subnet`): outside Docker's default pools, so no
network Docker places by itself is in the way, and outside the app stack's fixed subnet
(compose.yaml), which a deploy rehearsal on the same host needs (TR-256). On 14 Dec no fleet
host had a route into it."""
SUBNET_ATTEMPTS: Final = 8
SUBNETS_FORMAT: Final = "{{.Name}}{{range .IPAM.Config}} {{.Subnet}}{{end}}"
READY_TIMEOUT_SECONDS: Final = 240
"""mongot takes up to a minute to report SERVING on a busy PC; a gate's host is busier."""

MONGO_CONTAINER_LIMITS: Final = (
    "--ulimit", "nofile=64000:64000",
    "--log-driver", "json-file",
    "--log-opt", "max-size=50m",
    "--log-opt", "max-file=3",
)  # fmt: skip
"""F39: MongoDB's recommended open-file limit and bounded logs for both containers."""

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
    "if [ -r /run/secrets/mongot.env ];"
    ' then sed -n "s/^MONGOT_PASSWORD=//p" /run/secrets/mongot.env | tr -d "\\r\\n";'
    ' else printf %s "$MONGOT_PASSWORD"; fi > /run/mongot/passwordFile'
    " && chmod 400 /run/mongot/passwordFile && unset MONGOT_PASSWORD"
    " && exec /mongot-community/mongot --config /etc/mongot/mongot.yml"
)
"""mongot's start, run by bash: its password file, then mongot. compose.yaml mounts mongot.env
read-only at /run/secrets/mongot.env, so `docker inspect` shows no password; the disposable
stacks here pass it in the environment."""


class SearchStackError(Exception):
    """A step of starting mongod and mongot failed."""


@dataclass(frozen=True, slots=True)
class Profile:
    """What a disposable stack may use: its containers' memory and CPUs. WiredTiger's cache is
    MongoDB's default, half of mongod's memory less 1 GiB, at least 256 MiB."""

    mongod_memory: str
    mongot_memory: str
    cpus: str

    def declared(self) -> list[dict[str, str | float]]:
        """The stack's containers as a fleet job declares them (the fleet's spec 9, F61): mongod
        and mongot, with the --memory (GiB, Docker's `g`) and --cpus start_disposable gives them."""
        return [
            {"name": name, "memory_gb": _gibibytes(memory), "cpus": float(self.cpus)}
            for name, memory in (("mongod", self.mongod_memory), ("mongot", self.mongot_memory))
        ]


def _gibibytes(memory: str) -> float:
    """A profile's Docker memory size, written in `g` (GiB)."""
    if not memory.endswith("g"):
        message = f"a profile's memory is written in g (GiB), not {memory!r}"
        raise ValueError(message)
    return float(memory.removesuffix("g"))


PROFILES: Final = {
    "focused": Profile(mongod_memory="1g", mongot_memory="1g", cpus="1"),
    # The whole server suite in parallel workers (`just gate`, cloud CI); mongod holds its data,
    # index and capped oplog in memory (tmpfs). Measured with test-database slots
    # (dmw-gate-this-pc-3818b7c8-0c1b, 27 Oct 2026, 2,565 tests, 8 workers): mongod 1.35 GiB
    # peak, its cache 71 MiB, mongot 0.61 GiB. 2g leaves about half the peak as margin; it was
    # 5g with a 1 GB cache cap while every test dropped its own database (5.0 GiB, at the cap).
    "full-suite": Profile(mongod_memory="2g", mongot_memory="2g", cpus="2"),
    # mongot as compose.yaml sizes it in production (1 GiB, 2 CPUs), for measuring how long it
    # takes to make a corpus searchable there (scripts/search_prepare_bench.py).
    "production": Profile(mongod_memory="2g", mongot_memory="1g", cpus="2"),
}
DEFAULT_PROFILE: Final = "focused"
"""What `run` and `up` start unless `--profile` names another, as `just check-visible-ids` does."""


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


def mongo_network_arguments(stack: SearchStack) -> list[str]:
    """`docker run` arguments that put mongod on the stack's network, as mongot reaches it."""
    return ["--network", stack.network, "--network-alias", MONGO_ALIAS]


def loopback_url(address: str) -> str:
    """The URL a client on the host uses for a member published on a loopback port: the member
    names itself `mongo`, which only the stack's network resolves."""
    return f"mongodb://{address}/?directConnection=true"


def _docker(
    argv: list[str], password: str | None = None, *, seconds: float = COMMAND_SECONDS
) -> subprocess.CompletedProcess[str]:
    """Run a Docker command within `seconds` (docker_command); a password reaches it only
    through the environment."""
    environment = None if password is None else {**os.environ, MONGOT_PASSWORD_VARIABLE: password}
    return run_docker(argv, env=environment, seconds=seconds)


def _checked(
    argv: list[str], password: str | None = None, *, seconds: float = COMMAND_SECONDS
) -> str:
    result = _docker(argv, password, seconds=seconds)
    if result.returncode != 0:
        detail = (result.stderr.strip() or result.stdout.strip())[-2000:]
        message = f"`{' '.join(argv[:4])} ...` failed (exit {result.returncode}): {detail}"
        raise SearchStackError(message)
    return result.stdout


def candidate_subnet(name: str, attempt: int = 0) -> ipaddress.IPv4Network:
    """The /24 the test network `name` tries at `attempt`: from TEST_SUBNETS, by its name's
    digest, so concurrent runs differ."""
    start = int.from_bytes(hashlib.sha256(name.encode()).digest()[:2], "big")
    return list(TEST_SUBNETS.subnets(new_prefix=24))[(start + attempt) % 256]


def held_subnets(docker: str) -> list[str]:
    """Each network on the host with its subnets (SUBNETS_FORMAT), one line each. Another job may
    remove a listed network before it is inspected (tidy-edges' gate, 20 Dec 2026: "network ...
    not found"): then each is inspected alone, and one that failed and is no longer listed is
    skipped; one still listed fails as before."""
    names = _checked([docker, "network", "ls", "--quiet"]).split()
    inspect = [docker, "network", "inspect", "--format", SUBNETS_FORMAT]
    if (shown := _docker([*inspect, *names])).returncode == 0:
        return shown.stdout.splitlines()
    lines: list[str] = []
    for network in names:
        if (alone := _docker([*inspect, network])).returncode == 0:
            lines += alone.stdout.splitlines()
        elif network in _checked([docker, "network", "ls", "--quiet"]).split():
            _checked([*inspect, network])  # raises with Docker's own reason
    return lines


def free_subnet(docker: str, name: str) -> str:
    """The first of `name`'s SUBNET_ATTEMPTS candidates no network on the host overlaps; the
    networks in the way, named, when none is free."""
    taken = [
        (held, ipaddress.ip_network(subnet))
        for held, *subnets in (line.split() for line in held_subnets(docker) if line.strip())
        for subnet in subnets
    ]
    for attempt in range(SUBNET_ATTEMPTS):
        candidate = candidate_subnet(name, attempt)
        if not any(candidate.overlaps(subnet) for _, subnet in taken):
            return str(candidate)
    clashes = ", ".join(sorted({held for held, subnet in taken if subnet.overlaps(TEST_SUBNETS)}))
    message = f"No free test subnet for {name} in {TEST_SUBNETS}: networks there: {clashes}."
    raise SearchStackError(message)


def create_network(docker: str, stack: SearchStack, labels: Mapping[str, str]) -> None:
    """The stack's network on its own subnet (`free_subnet`), unless it exists already."""
    if _docker([docker, "network", "inspect", stack.network]).returncode != 0:
        subnet = ["--subnet", free_subnet(docker, stack.network)]
        _checked([docker, "network", "create", *subnet, *label_arguments(labels), stack.network])
        sys.stderr.write(f"Network {stack.network} on {subnet[1]}.\n")


def prepare_replica_set(docker: str, stack: SearchStack, password: str, root: Path) -> None:
    """Initiate the replica set if it is new, wait for the primary, and give mongot's user this
    password (scripts/mongo/replica-set.js). mongod must answer already."""
    script = (root / REPLICA_SET_SETUP).read_text(encoding="utf-8")
    exec_argv = [docker, "exec", "--env", MONGOT_PASSWORD_VARIABLE, stack.mongo]
    _checked([*exec_argv, "mongosh", "--quiet", "--eval", script], password)


DISPOSABLE_MARKER: Final = ("local", "dmw_disposable", "disposable")
"""Where a disposable stack's start marks its mongod (database, collection, the document's _id):
the proof that tests may write there and empty what they lease (F144). Nothing else writes it.
`local` is never replicated, dumped or restored, and production's DMW user can't read it.
server/tests/mongo_databases.py, which reads it, keeps a literal copy that its test compares."""
LOCAL_WRITES: Final = "mongodb://127.0.0.1:27017/?directConnection=true&retryWrites=false"
"""mongod from inside its container, for a write to `local`."""


def mark_disposable(docker: str, stack: SearchStack) -> None:
    """Mark the stack's mongod as one this module started for tests or a sandbox (F144)."""
    database, collection, identifier = DISPOSABLE_MARKER
    # Docker's container names hold letters, digits, `_`, `.` and `-`: safe in a string literal.
    marker = f'{{_id: "{identifier}", stack: "{stack.mongo}"}}'
    write = (
        f'db.getSiblingDB("{database}").getCollection("{collection}")'
        f'.replaceOne({{_id: "{identifier}"}}, {marker}, {{upsert: true}})'
    )
    # A replica set member refuses a retryable write to `local`, mongosh's default.
    _checked([docker, "exec", stack.mongo, "mongosh", "--quiet", LOCAL_WRITES, "--eval", write])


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
            *MONGO_CONTAINER_LIMITS,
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
        seconds=START_SECONDS,  # it may pull its image first
    )  # fmt: skip


def wait_for_mongot(docker: str, stack: SearchStack) -> None:
    """Until mongot's health endpoint answers SERVING (HTTP 200)."""
    probe = [docker, "exec", stack.mongot, "curl", "--silent", "--fail", "localhost:8080/health"]
    _wait_until(docker, stack.mongot, lambda: _docker(probe).returncode == 0)


def _wait_until(docker: str, container: str, ready: Callable[[], bool]) -> None:
    """A container that stopped fails at once: started with --rm, its log went with it, so
    waiting longer cannot help."""
    deadline = time.monotonic() + READY_TIMEOUT_SECONDS
    state = [docker, "container", "inspect", "--format", "{{.State.Running}}", container]
    while not ready():
        if _docker(state).stdout.strip() != "true":
            message = (
                f"{container} stopped while starting. Start it again without --rm "
                "(scripts/mongo_search.py) and read `docker logs` to see why."
            )
            raise SearchStackError(message)
        if time.monotonic() > deadline:
            message = f"{container} was not ready within {READY_TIMEOUT_SECONDS} s."
            raise SearchStackError(message)
        time.sleep(2)


# ---------------------------------------------------------------- the disposable stack


def start_disposable(
    docker: str,
    stack: SearchStack,
    labels: Mapping[str, str],
    profile: Profile,
    root: Path = REPOSITORY_ROOT,
) -> str:
    """mongod and mongot with their data in memory, mongod on a loopback port Docker picks;
    the URL for DMW_TEST_MONGO_URL. Remove them with `remove_disposable`."""
    images = pinned_versions.parse((root / pinned_versions.VERSIONS_FILE).read_text("utf-8")).images
    create_network(docker, stack, labels)
    _checked(
        [
            docker, "run", "--detach", "--rm", "--name", stack.mongo,
            *MONGO_CONTAINER_LIMITS,
            *label_arguments(labels), *mongo_network_arguments(stack),
            "--tmpfs", "/data/db", "--tmpfs", "/data/configdb",
            "--memory", profile.mongod_memory, "--cpus", profile.cpus,
            "--publish", "127.0.0.1::27017",
            images["mongo"].reference, *MONGOD_COMMAND, *IN_MEMORY_OPLOG,
        ],
        seconds=START_SECONDS,  # it may pull its image first
    )  # fmt: skip
    ping = [docker, "exec", stack.mongo, "mongosh", "--quiet", "--eval", PING]
    _wait_until(docker, stack.mongo, lambda: _docker(ping).stdout.strip() == "1")
    password = new_password()
    prepare_replica_set(docker, stack, password, root)
    mark_disposable(docker, stack)
    start_mongot(
        docker,
        stack,
        password,
        root,
        labels=labels,
        memory=profile.mongot_memory,
        cpus=profile.cpus,
        data=["--tmpfs", "/data/mongot"],
    )
    wait_for_mongot(docker, stack)
    published = _checked([docker, "port", stack.mongo, "27017/tcp"]).splitlines()
    address = next((line for line in published if line.startswith("127.0.0.1:")), None)
    if address is None:
        message = f"{stack.mongo} publishes no loopback port: {published}"
        raise SearchStackError(message)
    return loopback_url(address)


def remove_disposable(docker: str, stack: SearchStack) -> list[str]:
    """Remove exactly the stack's two containers and its network, if they exist; what is
    still there afterwards."""
    _docker([docker, "rm", "--force", "--volumes", stack.mongot, stack.mongo])
    _docker([docker, "network", "rm", stack.network])
    containers = [
        name for name in (stack.mongot, stack.mongo) if _still_there(docker, "container", name)
    ]
    return containers + ([stack.network] if _still_there(docker, "network", stack.network) else [])


def _still_there(docker: str, kind: str, name: str) -> bool:
    """Unless Docker says it has no such object: a Docker that does not answer proves nothing."""
    try:
        inspected = _docker([docker, kind, "inspect", name])
    except DockerUnanswered:
        return True
    return inspected.returncode == 0 or re.search(r"No such|not found", inspected.stderr) is None


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[1])
    commands = parser.add_subparsers(dest="command", required=True)
    up = commands.add_parser("up", help="start mongod and mongot in memory, print the URL")
    run = commands.add_parser("run", help="start a stack, run a command against it, remove it")
    for starting in (up, run):
        starting.add_argument("name", help="the containers' and network's prefix: dmw-<task>")
        starting.add_argument(
            "--owner",
            required=True,
            help="the dmw.owner label: your task; inside a gate run its labels (docker_labels.py)",
        )
        starting.add_argument(
            "--profile",
            choices=PROFILES,
            default=DEFAULT_PROFILE,
            help="the containers' limits: focused tests (default) or the whole server suite",
        )
    run.add_argument("argv", nargs=argparse.REMAINDER, help="-- the command; it gets the URL")
    down = commands.add_parser("down", help="remove what `up` started under this name")
    down.add_argument("name")
    subnet = commands.add_parser("subnet", help="print a free subnet for this test network")
    subnet.add_argument("name")
    options = parser.parse_args(arguments)
    if options.command == "subnet":
        sys.stdout.write(free_subnet("docker", options.name) + "\n")
        return 0
    stack = SearchStack.named(options.name)
    if options.command == "down":
        return _removed(stack)
    kept = False
    code = 1
    try:
        url = start_disposable("docker", stack, owned(options.owner), PROFILES[options.profile])
        if options.command == "up":
            sys.stdout.write(f"DMW_TEST_MONGO_URL={url}\n")
            kept = True
            return 0
        command = options.argv[1:] if options.argv[:1] == ["--"] else options.argv
        code = subprocess.run(  # noqa: S603 - the caller's own command
            command, env={**os.environ, "DMW_TEST_MONGO_URL": url}, check=False
        ).returncode
    except (SearchStackError, OSError) as error:
        sys.stderr.write(f"{error}\n")
    finally:
        # Interrupted too: what `run` or a failed `up` started never outlives it.
        if not kept and _removed(stack):
            code = 1
    return code


def _removed(stack: SearchStack) -> int:
    """Remove the stack; 1, said aloud, if any of it is still there."""
    if remaining := remove_disposable("docker", stack):
        sys.stderr.write(f"Could not remove or check {', '.join(remaining)}; remove it by hand.\n")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
