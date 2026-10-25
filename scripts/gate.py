"""The gate before a push: `just check` on a clean snapshot of HEAD, with every database and
required exchange test run once, with explicit opt-in exclusions.

  1. `git archive HEAD` into `.local/gate/` (git-ignored). Installed packages are kept between
     runs (server and tool `.venv`, `node_modules`), so a run after the first reinstalls nothing.
  2. `just check-except-server-tests` in the snapshot: `just check` without the server tests,
     which step 4 runs.
  3. A disposable MongoDB at the digest `compose.yaml` pins, and the QLever and NRESE stack of
     `compose.exchange.yml` under its own project name. Everything is labelled `dmw.owner=gate`,
     bounded in memory and removed at the end, also after a failure.
  4. The whole server test suite against them. The gate fails if one database or exchange test
     was skipped or xfailed, except the explicitly listed opt-in stack exclusions.

NRESE is a local image: build it once with `just nrese-build`.

  python scripts/gate.py [--dry-run] [--only-mongo] [--tests PATH ...] [--clean]

`--tests` (paths below `server/`) runs just those tests against the databases, without
`just check-except-server-tests`. `--dry-run` prints the plan and starts nothing. Standard
library only.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import shutil
import socket
import subprocess
import sys
import tarfile
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final
from xml.etree import ElementTree

if TYPE_CHECKING:
    import pytest

ROOT: Final = Path(__file__).resolve().parent.parent
SNAPSHOT_FOLDER: Final = Path(".local") / "gate"
KEPT_FOLDER: Final = Path(".local") / "gate-kept"
TRACKED_FILES: Final = ".gate-tracked-files"
OWNER_LABEL: Final = "dmw.owner=gate"
MONGO_CONTAINER: Final = "dmw-gate-mongo"
# `just check` without the server tests: the gate runs those once, against the databases.
CHECK_RECIPE: Final = "check-except-server-tests"
EXCHANGE_PROJECT: Final = "dmw-gate-exchange"
MEMORY_LIMIT: Final = "2g"
CPU_LIMIT: Final = "2"
READY_TIMEOUT_SECONDS: Final = 240
# Explicit opt-in exclusions: these stacks are not started by this gate.
OPT_IN_EXCLUSIONS: Final = {
    "tests/data/knowledge/test_real_researchspace.py": "requires the owned ResearchSpace stack",
    "tests/api/routes/test_companion_sign_in_live.py": "requires the owned Hydra sign-in stack",
}
EXCHANGE_TEST: Final = "tests/data/knowledge/test_real_exchange.py"
OUTCOME_REPORT: Final = ".gate-outcomes.xml"
EXCHANGE_OVERRIDE: Final = f"""services:
  qlever:
    labels: {{dmw.owner: gate}}
    mem_limit: {MEMORY_LIMIT}
    cpus: {CPU_LIMIT}
  nrese:
    labels: {{dmw.owner: gate}}
    mem_limit: {MEMORY_LIMIT}
    cpus: {CPU_LIMIT}
"""


class GateError(Exception):
    """The gate failed, or could not run."""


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


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Pytest plugin: carry structural coverage requirements into its own JUnit report."""
    for item in items:
        if item.get_closest_marker("mongo_integration") or item.nodeid.startswith(EXCHANGE_TEST):
            item.user_properties.append(("dmw_gate_required", "true"))


def forbidden_outcomes(report: Path) -> list[str]:
    """JUnit represents both skips and expected failures as skipped test cases."""
    try:
        root = ElementTree.parse(report).getroot()  # noqa: S314 - our own pytest report
    except (OSError, ElementTree.ParseError) as error:
        message = f"Missing or invalid pytest outcome report: {error}"
        raise GateError(message) from error
    return [
        f"{case.get('classname')}::{case.get('name')}: {skipped.get('type', 'skipped')}"
        for case in root.iter("testcase")
        if case.find("properties/property[@name='dmw_gate_required'][@value='true']") is not None
        for skipped in case.findall("skipped")
    ]


def preserved_folders(root: Path) -> list[Path]:
    """Installed packages worth keeping between snapshots, relative to `root`."""
    found = [Path("server/.venv"), Path("connector/node_modules"), Path("frontend/node_modules")]
    found += [Path("tools") / tool.name / ".venv" for tool in (root / "tools").glob("*")]
    return [relative for relative in found if (root / relative).is_dir()]


def refresh_snapshot(snapshot: Path, kept: Path, archive: subprocess.Popen[bytes]) -> None:
    """Replace the snapshot's files with the archive's, moving installed packages out and back."""
    for relative in preserved_folders(snapshot):
        target = kept / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            remove_tree(target)
        shutil.move(snapshot / relative, target)
    remove_tree(snapshot)
    snapshot.mkdir(parents=True)
    assert archive.stdout is not None
    with tarfile.open(fileobj=archive.stdout, mode="r|") as tar:
        tar.extractall(snapshot, filter="data")
    if archive.wait() != 0:
        message = "git archive HEAD failed."
        raise GateError(message)
    for relative in preserved_folders(kept):
        target = snapshot / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            remove_tree(target)
        shutil.move(kept / relative, target)
    remove_tree(kept)


def remove_tree(path: Path) -> None:
    def make_writable(
        function: Callable[[str], object], location: str, _error: BaseException
    ) -> None:
        Path(location).chmod(0o700)
        function(location)

    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path, onexc=make_writable)
    elif path.exists() or path.is_symlink():
        path.unlink()


def run(
    argv: list[str], cwd: Path, env: dict[str, str] | None = None, *, quiet: bool = False
) -> str:
    """Run a command, echo its output as it comes, return it; GateError on a non-zero exit."""
    if not quiet:
        print(f"\n$ {' '.join(argv)}", flush=True)
    process = subprocess.Popen(  # noqa: S603 - argv built here, no shell
        argv,
        cwd=cwd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert process.stdout is not None
    lines: list[str] = []
    for line in process.stdout:
        lines.append(line)
        if not quiet:
            print(line, end="", flush=True)
    code = process.wait()
    if code != 0:
        message = f"`{' '.join(argv)}` failed (exit {code})."
        raise GateError(message)
    return "".join(lines)


def tool(name: str) -> str:
    found = shutil.which(name)
    if found is None:
        message = f"{name} is not installed; the gate needs git, just, uv, node and docker."
        raise GateError(message)
    return found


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
    request = urllib.request.Request(
        url, headers={"Authorization": f"Bearer {token}"} if token else {}
    )  # noqa: S310
    try:
        with urllib.request.urlopen(request, timeout=5) as response:  # noqa: S310
            return bool(response.status == 200)
    except (OSError, urllib.error.URLError):
        return False


def git_show(repository: Path, name: str) -> str:
    return run([tool("git"), "show", f"HEAD:{name}"], repository, quiet=True)


def nrese_image_tag() -> str:
    """The local NRESE image tag, as the justfile derives it from the OWL-RS commit."""
    argv = [tool("just"), "--justfile", str(ROOT / "justfile"), "--evaluate", "nrese_image"]
    return run(argv, ROOT, quiet=True).strip()


def install_node_packages(snapshot: Path) -> None:
    """`npm ci` only when the lock file changed since the last install."""
    for package in ("connector", "frontend"):
        lock = snapshot / package / "package-lock.json"
        stamp = snapshot / package / "node_modules" / ".gate-lock"
        digest = hashlib.sha256(lock.read_bytes()).hexdigest()
        if stamp.is_file() and stamp.read_text(encoding="utf-8") == digest:
            continue
        run([tool("npm"), "--prefix", package, "ci", "--no-audit", "--no-fund"], snapshot)
        stamp.write_text(digest, encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--dry-run", action="store_true", help="print the plan, start nothing")
    parser.add_argument("--only-mongo", action="store_true", help="leave out the exchange stack")
    parser.add_argument(
        "--tests", nargs="+", metavar="PATH", help="server test paths; no other check"
    )
    parser.add_argument("--clean", action="store_true", help="delete the snapshot afterwards")
    arguments = parser.parse_args(argv)
    try:
        return gate(arguments)
    except GateError as error:
        print(f"\nGATE FAILED: {error}", file=sys.stderr)
        return 1


def gate(arguments: argparse.Namespace) -> int:
    git, docker = tool("git"), tool("docker")
    head = run([git, "rev-parse", "--short", "HEAD"], ROOT, quiet=True).strip()
    mongo_image = pinned_mongo_image(git_show(ROOT, "compose.yaml"))
    exchange = Exchange.read(git_show(ROOT, "compose.exchange.yml"))
    nrese_image = nrese_image_tag()
    snapshot = ROOT / SNAPSHOT_FOLDER
    pytest = [
        tool("uv"),
        "run",
        "--no-sync",
        "--directory",
        "server",
        "pytest",
        "-q",
        "-rsx",
        "-p",
        "gate",
        f"--junitxml={OUTCOME_REPORT}",
        "-p",
        "no:cacheprovider",
    ]
    pytest += arguments.tests or []
    exclusions = [*OPT_IN_EXCLUSIONS]
    # An exclusion for a moved or deleted test would silently exclude nothing.
    stale = [path for path in exclusions if not (ROOT / "server" / path).is_file()]
    if stale:
        message = "opt-in exclusions name missing test files: " + ", ".join(stale)
        raise GateError(message)
    if arguments.only_mongo:
        exclusions.append(EXCHANGE_TEST)
    pytest += [f"--ignore={name}" for name in exclusions]
    print("Gate plan:")
    for number, step in enumerate(
        plan(arguments, head, mongo_image, nrese_image, exchange, pytest), start=1
    ):
        print(f"  {number}. {step}")
    if arguments.dry_run:
        return 0
    if not arguments.only_mongo:
        run([docker, "image", "inspect", nrese_image, "--format", "{{.Id}}"], ROOT, quiet=True)
    archive = subprocess.Popen(
        [git, "archive", "--format=tar", "HEAD"], cwd=ROOT, stdout=subprocess.PIPE
    )  # noqa: S603
    refresh_snapshot(snapshot, ROOT / KEPT_FOLDER, archive)
    (snapshot / ".gate-head").write_text(head, encoding="utf-8")
    # The snapshot is no git work tree: checks that list tracked files read this list instead.
    listing = [git, "ls-tree", "-r", "-z", "--name-only", "HEAD"]
    tracked = subprocess.run(listing, cwd=ROOT, capture_output=True, check=True).stdout  # noqa: S603
    (snapshot / TRACKED_FILES).write_bytes(tracked)
    try:
        run([tool("uv"), "sync", "--directory", "server", "--locked"], snapshot)
        if not arguments.tests:
            install_node_packages(snapshot)
            run([tool("just"), CHECK_RECIPE], snapshot)
        test_against_databases(arguments, snapshot, pytest, exchange, mongo_image, nrese_image)
        skipped = forbidden_outcomes(snapshot / "server" / OUTCOME_REPORT)
        if skipped:
            message = "required tests skipped or xfailed:\n  " + "\n  ".join(skipped)
            raise GateError(message)
    finally:
        if arguments.clean:
            remove_tree(snapshot)
    print(f"\nGATE PASSED at {head}: required outcomes passed. Excluded: {', '.join(exclusions)}.")
    return 0


def plan(  # noqa: PLR0913
    arguments: argparse.Namespace,
    head: str,
    mongo_image: str,
    nrese_image: str,
    exchange: Exchange,
    pytest: list[str],
) -> list[str]:
    steps = [f"snapshot of HEAD {head} in {SNAPSHOT_FOLDER.as_posix()} (installed packages kept)"]
    if not arguments.tests:
        steps.append(f"just {CHECK_RECIPE}")
    steps.append(
        f"disposable MongoDB {mongo_image} as {MONGO_CONTAINER} "
        f"({OWNER_LABEL}, {MEMORY_LIMIT}, {CPU_LIMIT} cpus)"
    )
    if not arguments.only_mongo:
        steps.append(
            f"exchange stack as project {EXCHANGE_PROJECT}: QLever on {exchange.qlever_port}, "
            f"NRESE ({nrese_image}) on {exchange.nrese_port}"
        )
    steps.append("uv " + " ".join(pytest[1:]))
    steps.append("fail on a skip or xfail of any mongo_integration or exchange test")
    steps.extend(f"exclude {name}: {reason}" for name, reason in OPT_IN_EXCLUSIONS.items())
    if arguments.only_mongo:
        steps.append(f"exclude {EXCHANGE_TEST}: --only-mongo leaves the exchange stack out")
    steps.append("remove the containers, their volumes and the project")
    return steps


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


if __name__ == "__main__":
    sys.exit(main())
