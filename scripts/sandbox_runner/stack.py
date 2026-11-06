"""One disposable DMW stack inside a fleet job: MongoDB and mongot (scripts/mongo_search.py), the
server and the web app's dev server on free loopback ports, run from the snapshot slot's files.

Leaving the `with` block removes all of it, whatever ended the block. The containers carry the
job's `fleet.job` label and `--rm`, so the fleet's Docker sweep removes what an abrupt end
leaves."""

from __future__ import annotations

import json
import os
import secrets
import socket
import subprocess
import threading
import time
import tomllib
from typing import TYPE_CHECKING, BinaryIO, Final, Self

import mongo_search
from gate_runner.common import tool
from gate_runner.containers import http_ok
from gate_runner.process_tree import ProcessTree
from mongo_search import SearchStack, SearchStackError

from . import SandboxError

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path
    from types import TracebackType

# Every job has its own mongod, so one name serves them all and a snapshot restores as it is.
DATABASE_NAME: Final = "dmw_sandbox"
# The stack's MongoDB and mongot, with the caps they start with; the job declares them (job.py).
STACK_PROFILE: Final = mongo_search.PROFILES["focused"]
# Stored IRIs carry their base: one fixed base keeps a seed's IRIs valid in every later job,
# whatever port that job's web app gets (as tests/e2e/visible_text_world.py does). The variable
# outranks the configuration file (dmw/kernel/config/__init__.py), so the template stays as is.
IRI_BASE_VARIABLE: Final = "DMW_DATA__IDENTIFIERS__IRI_BASE"
IRI_BASE: Final = "http://dmw.sandbox.invalid/id"
# The template names the session cookie; the server's own default goes in, since the server's test
# helpers that stage worlds read that name (D1, 31 Oct: a name of the sandbox's own broke them).
SERVER_DEFAULTS: Final = "server/src/dmw/kernel/configuration_defaults.toml"
SERVER_TEMPLATE: Final = "scripts/templates/server.toml"
# What would set DMW or its seed up from outside the stack: the server's settings and the
# justfile's RG sample size. The stack's processes and seed commands never inherit them, so a
# seed holds only what its key covers (seeds.snapshot_key); the stack sets what it needs itself.
OUTSIDE_SETTINGS: Final = ("DMW_", "RG_SAMPLE_PER_VOLUME")
OWNER_LABEL: Final = "sandbox"
READY_SECONDS: Final = 240
# A held stack may need its first DMW library install before it answers.
HELD_READY_SECONDS: Final = 900
# Each service's stop, then its kill: a fleet stop sends SIGTERM and kills the step's slice after
# systemd's stop timeout, so the whole teardown stays well under a minute (the fleet's owner).
STOP_SECONDS: Final = 10
COPY_SECONDS: Final = 600
PIPE_CHUNK_BYTES: Final = 65536


def free_port(port: int = 0) -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", port))
        return int(probe.getsockname()[1])


def own_environment() -> dict[str, str]:
    """The job's environment for the stack's processes and its seed commands, without
    OUTSIDE_SETTINGS."""
    return {
        name: value
        for name, value in os.environ.items()
        if not name.startswith(OUTSIDE_SETTINGS)
    }


class Service:
    """A long-running command of the stack: its output into its log, stopped with all it started."""

    def __init__(
        self, argv: list[str], cwd: Path, env: dict[str, str], log: Path
    ) -> None:
        self.argv = argv
        self.log = log
        self._tree = ProcessTree(argv, cwd, env)
        self._pump = threading.Thread(target=self._copy_output, daemon=True)
        self._pump.start()

    def _copy_output(self) -> None:
        output = self._tree.process.stdout
        if output is None:
            return
        with self.log.open("ab") as sink:
            while chunk := os.read(output.fileno(), PIPE_CHUNK_BYTES):
                sink.write(chunk)
                sink.flush()

    def running(self) -> bool:
        return self._tree.process.poll() is None

    def wait(self) -> int:
        """Its exit code once it ends (a job's deadline interrupts the wait)."""
        code = self._tree.process.wait()
        self._pump.join(STOP_SECONDS)
        return code

    def stop(self) -> None:
        self._tree.stop()
        try:
            self._tree.process.wait(STOP_SECONDS)
        except subprocess.TimeoutExpired:
            self._tree.process.kill()
            self._tree.process.wait(STOP_SECONDS)
        self._pump.join(STOP_SECONDS)


class Stack:
    """The databases from `with`; the server and web app from `start_app` to `stop_app`.

    A held stack spans two steps of one job: the first keeps its databases (`keep_databases`)
    and the second attaches to them by their name and URL (`started_url`), on the same scratch
    folder and web port, and removes them when it ends."""

    def __init__(
        self,
        files: Path,
        scratch: Path,
        logs: Path,
        name: str,
        labels: Mapping[str, str],
        *,
        web_port: int | None = None,
        started_url: str | None = None,
    ) -> None:
        self.files = files
        self.scratch = scratch
        self.logs = logs
        self.search = SearchStack.named(name)
        self.labels = {**labels, "dmw.owner": OWNER_LABEL}
        self.data_directory = scratch / "server-data"
        self.setup_token = secrets.token_urlsafe(24)
        self.server_port, self.web_port = free_port(), web_port or free_port()
        self.origin = f"http://127.0.0.1:{self.web_port}"
        self.docker = tool("docker")
        self.configuration = scratch / "dmw.server.toml"
        self.provenance_mapping: Path | None = None
        self.mongo_url = started_url or ""
        self._kept = False
        self._services: list[Service] = []

    def __enter__(self) -> Self:
        """The databases, and the server's configuration for them. A start that fails or is
        stopped part way removes what it made: `__exit__` runs only after this returns."""
        try:
            if not self.mongo_url:
                self.mongo_url = mongo_search.start_disposable(
                    self.docker,
                    self.search,
                    self.labels,
                    STACK_PROFILE,
                    self.files,
                )
            else:
                self.attached()
            self.configuration.write_text(self.server_configuration(), encoding="utf-8")
        except SearchStackError as error:
            mongo_search.remove_disposable(self.docker, self.search)
            raise SandboxError(str(error)) from error
        except BaseException:
            mongo_search.remove_disposable(self.docker, self.search)
            raise
        return self

    def attached(self) -> None:
        """The databases a job's earlier step kept, still running. A stop between the job's
        steps (an eviction) lets the fleet's sweep take them."""
        containers = [self.search.mongo, self.search.mongot]
        inspected = subprocess.run(
            [
                self.docker,
                "container",
                "inspect",
                "--format",
                "{{.State.Running}}",
                *containers,
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if inspected.returncode != 0 or inspected.stdout.split() != ["true", "true"]:
            message = (
                f"the databases the job's up step kept ({self.search.mongo}) are gone"
            )
            raise SandboxError(message)

    def keep_databases(self) -> None:
        """Leave the databases to the job's next step, if this block ends without an error."""
        self._kept = True

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        try:
            self.stop_app()
        finally:
            if not (self._kept and error is None) and (
                remaining := mongo_search.remove_disposable(self.docker, self.search)
            ):
                message = f"could not remove or check {', '.join(remaining)}"
                raise SandboxError(message) from error

    def server_environment(self) -> dict[str, str]:
        """What the server, and a seed staged before it, read their configuration from."""
        return {
            **own_environment(),
            "DMW_LOCAL_CONFIGURATION_FILE": str(self.configuration),
            IRI_BASE_VARIABLE: IRI_BASE,
        }

    def start_app(self, *, ready_seconds: int = READY_SECONDS) -> None:
        """The server and the web app on the databases, until both answer through the web app.
        Each is registered as it starts, so a start stopped part way still stops it."""
        web = {
            **own_environment(),
            "DMW_DEV_SERVER_URL": f"http://127.0.0.1:{self.server_port}",
        }
        server = [tool("uv"), "run", "--no-sync", "--directory", "server", "dmw-server"]
        vite = [
            tool("node"), "node_modules/vite/bin/vite.js",
            "--host", "127.0.0.1", "--port", str(self.web_port), "--strictPort",
        ]  # fmt: skip
        self._services.append(
            Service(
                server, self.files, self.server_environment(), self.logs / "server.log"
            )
        )
        self._services.append(
            Service(vite, self.files / "frontend", web, self.logs / "web.log")
        )
        deadline = time.monotonic() + ready_seconds
        while not ready(self.origin):
            if not all(service.running() for service in self._services):
                message = "the server or the web app stopped; see logs/server.log and logs/web.log"
                raise SandboxError(message)
            if time.monotonic() > deadline:
                message = f"the app did not answer within {ready_seconds} s; see logs/server.log"
                raise SandboxError(message)
            time.sleep(2)

    def stop_app(self) -> None:
        for service in reversed(self._services):
            service.stop()
        self._services = []

    def server_configuration(self) -> str:
        """The local server template (scripts/templates/server.toml), filled for this stack."""
        template = (self.files / SERVER_TEMPLATE).read_text(encoding="utf-8")
        rendered = template.format(
            server_port=self.server_port,
            mongo_url=self.mongo_url,
            database_name=DATABASE_NAME,
            setup_token=self.setup_token,
            session_cookie_name=self.default_cookie_name(),
            data_directory=self.data_directory.as_posix(),
            origin=self.origin,
        )
        if self.provenance_mapping is not None:
            # JSON strings are TOML basic strings too; never interpolate an unquoted path.
            section = "[data.knowledge]\n"
            if rendered.count(section) != 1:
                raise SandboxError(
                    "server template must contain one data.knowledge section"
                )
            rendered = rendered.replace(
                section,
                section
                + "provenance_mapping_file = "
                + json.dumps(self.provenance_mapping.as_posix())
                + "\n",
            )
        return rendered

    def default_cookie_name(self) -> str:
        defaults = tomllib.loads(
            (self.files / SERVER_DEFAULTS).read_text(encoding="utf-8")
        )
        return str(defaults["accounts"]["session_cookie"]["name"])

    def dump_database(self, archive: Path) -> None:
        """The database as mongodump's gzipped archive (the mongo image ships the tools)."""
        dump = ["mongodump", "--quiet", "--archive", "--gzip", f"--db={DATABASE_NAME}"]
        with archive.open("wb") as sink:
            self._copy(
                [self.docker, "exec", self.search.mongo, *dump],
                subprocess.DEVNULL,
                sink,
            )

    def restore_database(self, archive: Path) -> None:
        restore = ["mongorestore", "--quiet", "--archive", "--gzip", "--drop"]
        with archive.open("rb") as source:
            interactive = [self.docker, "exec", "--interactive", self.search.mongo]
            self._copy([*interactive, *restore], source, subprocess.DEVNULL)

    def _copy(
        self, argv: list[str], stdin: int | BinaryIO, stdout: int | BinaryIO
    ) -> None:
        result = subprocess.run(
            argv,
            stdin=stdin,
            stdout=stdout,
            stderr=subprocess.PIPE,
            timeout=COPY_SECONDS,
            check=False,
        )
        if result.returncode != 0:
            detail = result.stderr.decode("utf-8", "replace").strip()[-1500:]
            command = next(
                word for word in argv if word.startswith("mongo") and "-" not in word
            )
            message = f"{command} in {self.search.mongo} failed (exit {result.returncode}): {detail}"
            raise SandboxError(message)


def ready(origin: str) -> bool:
    """The app answers its readiness check through the web app (the gate's own probe)."""
    return http_ok(f"{origin}/api/health/ready")
