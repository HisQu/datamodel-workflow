"""The run's containers while the server tests use them: mongod's memory over time, its own
counters over one connection (scripts/mongo/server-status.js), each container's exact peak
memory and CPU at the end, and Docker's `oom` and `die` events (CPU-02).

The tests need the MongoDB stack alive. When it dies or any container is OOM-killed, the watch
stops the tests at once and names why: every test after it would wait out its server
selection timeout for a database that is gone. The exchange tests restart their own
containers, so an exchange container's `die` is recorded, not fatal."""

from __future__ import annotations

import contextlib
import json
import re
import subprocess
import threading
from pathlib import Path
from typing import TYPE_CHECKING, Final

from .common import RUN_LABEL, capture
from .phases import now

if TYPE_CHECKING:
    from collections.abc import Callable

    from .runs import GateRun

SAMPLE_SECONDS: Final = 5
DOCKER_TIMEOUT_SECONDS: Final = 30
CGROUP: Final = "/sys/fs/cgroup"
MONGOD_MEMORY_KINDS: Final = ("anon", "file", "shmem")
"""mongod's memory.stat by kind: its own heap, page cache, and tmpfs (its data, index and oplog)."""
SERVER_STATUS_SCRIPT: Final = Path("scripts/mongo/server-status.js")


class ContainerWatch:
    """mongod's samples, and the run's containers' events, between `start` and `stop`."""

    def __init__(self, docker: str, gate_run: GateRun) -> None:
        self.docker, self.gate_run = docker, gate_run
        self.on_death: Callable[[str], None] = lambda _why: None
        """What stops the tests; set once they run."""
        self.mongod_samples: list[dict[str, object]] = []
        self.server_status: list[dict[str, object]] = []
        """mongod's own counters: allocator, cache, handles, pending drops, connections."""
        self.containers: dict[str, dict[str, object]] = {}
        """Each container still running at the end: its cgroup's peak memory and CPU seconds."""
        self.events: list[dict[str, object]] = []
        self.death: str | None = None
        """Why the watch stopped the tests, if it did."""
        self._stopping = threading.Event()
        self._events: subprocess.Popen[str] | None = None
        self._status: subprocess.Popen[str] | None = None
        self._threads: list[threading.Thread] = []
        self._readers: list[threading.Thread] = []
        """The threads reading Docker's events and mongod's counters, drained before a stop."""
        self._observed = False
        """mongod answered and the tests use the stack: from then on its end is a death."""

    def start(self) -> None:
        label = f"label={RUN_LABEL}={self.gate_run.run_id}"
        argv = [self.docker, "events", "--filter", "type=container", "--filter", label]
        argv += ["--filter", "event=oom", "--filter", "event=die", "--format", "{{json .}}"]
        self._events = _lines(argv)
        self._run(self._read_events, reader=True)
        self._run(self._sample)

    def observe_server(self, root: Path) -> None:
        """Once mongod answers: its counters every few seconds, over one connection. Without
        them the tests still run; the log says why they are missing."""
        mongo = self.gate_run.search_stack.mongo
        self._observed = True
        try:
            script = (root / SERVER_STATUS_SCRIPT).read_text(encoding="utf-8")
            argv = [self.docker, "exec", mongo, "mongosh", "--quiet", "--eval", script]
            self._status = _lines(argv)
            self._run(self._read_status, reader=True)
        except (OSError, RuntimeError) as error:
            self.server_status.append({"at": now(), "error": type(error).__name__})

    def _run(self, target: Callable[[], None], *, reader: bool = False) -> None:
        thread = threading.Thread(target=target, daemon=True)
        thread.start()
        self._threads.append(thread)
        if reader:
            self._readers.append(thread)

    def stop(self) -> None:
        """Before the run's containers are removed: their removal is no death. What Docker
        reported until now is read first, then the stack itself is asked, so a death the tests
        ended beside still counts, also one whose event never reached the reader (Sol S2-2 and
        r4, 31 Oct 2026); a second call changes nothing."""
        if self._stopping.is_set():
            return
        for reader in (self._events, self._status):
            if reader is not None:
                with contextlib.suppress(OSError):
                    reader.terminate()
                try:
                    reader.wait(DOCKER_TIMEOUT_SECONDS)
                except subprocess.TimeoutExpired:
                    reader.kill()
        for thread in self._readers:
            thread.join(DOCKER_TIMEOUT_SECONDS)
        if self._observed and self.death is None:
            self.death = self._stack_not_running()
        self._stopping.set()
        for thread in self._threads:
            thread.join(DOCKER_TIMEOUT_SECONDS)
        label = f"label={RUN_LABEL}={self.gate_run.run_id}"
        for name in self._docker(["ps", "--filter", label, "--format", "{{.Names}}"]).split():
            peak = self._cgroup(name, "memory.peak").strip()
            usage = re.search(r"^usage_usec (\d+)$", self._cgroup(name, "cpu.stat"), re.MULTILINE)
            self.containers[name] = {
                "peak_memory_bytes": int(peak) if peak.isdigit() else None,
                "cpu_seconds": None if usage is None else int(usage[1]) / 1_000_000,
            }

    def summary(self) -> dict[str, object]:
        return {
            "events": self.events,
            "stopped_tests": self.death,
            "containers": self.containers,
            "mongod_samples": self.mongod_samples,
            "mongod_server_status": self.server_status,
        }

    def _read_status(self) -> None:
        assert self._status is not None  # noqa: S101
        assert self._status.stdout is not None  # noqa: S101
        for line in self._status.stdout:
            if self._stopping.is_set():
                return
            with contextlib.suppress(ValueError):
                self.server_status.append(json.loads(line))

    def _read_events(self) -> None:
        assert self._events is not None  # noqa: S101
        assert self._events.stdout is not None  # noqa: S101
        stack = self.gate_run.search_stack
        for line in self._events.stdout:
            if self._stopping.is_set():
                return
            try:
                event = json.loads(line)
            except ValueError:
                continue
            attributes = event.get("Actor", {}).get("Attributes", {})
            name, action = str(attributes.get("name", "")), str(event.get("Action", ""))
            seen: dict[str, object] = {"at": now(), "container": name, "event": action}
            if "exitCode" in attributes:
                seen["exit_code"] = attributes["exitCode"]
            self.events.append(seen)
            fatal = action == "oom" or name in {stack.mongo, stack.mongot}
            if fatal and self.death is None:
                self.death = f"{name}: {action} at {seen['at']}{self._highest_mongod_sample()}"
                self.on_death(self.death)

    def _sample(self) -> None:
        """mongod's cgroup every few seconds: its memory, and that memory by kind."""
        mongo = self.gate_run.search_stack.mongo
        while not self._stopping.wait(SAMPLE_SECONDS):
            current = self._cgroup(mongo, "memory.current").strip()
            if not current.isdigit():
                continue
            values = dict(
                line.split(maxsplit=1)
                for line in self._cgroup(mongo, "memory.stat").splitlines()
                if " " in line
            )
            sample: dict[str, object] = {"at": now(), "memory_bytes": int(current)}
            sample |= {
                f"{kind}_bytes": int(values[kind]) for kind in MONGOD_MEMORY_KINDS if kind in values
            }
            self.mongod_samples.append(sample)

    def _highest_mongod_sample(self) -> str:
        values = [sample["memory_bytes"] for sample in self.mongod_samples]
        peak = max((value for value in values if isinstance(value, int)), default=None)
        return "" if peak is None else f"; mongod's highest sample {peak / 2**30:.2f} GiB"

    def _stack_not_running(self) -> str | None:
        """Why mongod or mongot can't be taken as alive now, from Docker's own record of them:
        gone (each runs with --rm, so a dead one is removed), stopped or OOM-killed. A probe
        that doesn't answer fails closed, unlike the watch's other readings: the verdict rests
        on it. None while both run."""
        stack = self.gate_run.search_stack
        names = (stack.mongo, stack.mongot)
        state = "{{.Name}} {{.State.Running}} {{.State.OOMKilled}}"
        try:
            probe = capture(
                [self.docker, "inspect", "--format", state, *names],
                timeout=DOCKER_TIMEOUT_SECONDS,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            return f"the databases could not be checked as the tests ended: {error}"
        states = dict(
            line.lstrip("/").split(" ", 1) for line in probe.stdout.splitlines() if " " in line
        )
        for name in names:
            if name not in states:
                # Docker CLI 28 says "No such object", 29 "no such object" (Sol r5).
                if f"no such object: {name}" in probe.stderr.lower():
                    return (
                        f"{name}: gone as the tests ended at {now()}{self._highest_mongod_sample()}"
                    )
                detail = (probe.stderr.strip() or probe.stdout.strip())[-300:]
                return f"the databases could not be checked as the tests ended: {detail}"
            running, oom_killed = states[name].split(" ", 1)
            if oom_killed == "true":
                return f"{name}: oom-killed as the tests ended{self._highest_mongod_sample()}"
            if running != "true":
                return f"{name}: stopped as the tests ended{self._highest_mongod_sample()}"
        return None

    def _cgroup(self, container: str, name: str) -> str:
        return self._docker(["exec", container, "cat", f"{CGROUP}/{name}"])

    def _docker(self, argv: list[str]) -> str:
        """A Docker command's output; empty if it failed: watching never fails the gate."""
        try:
            result = capture([self.docker, *argv], timeout=DOCKER_TIMEOUT_SECONDS)
        except (OSError, subprocess.TimeoutExpired):
            return ""
        return result.stdout if result.returncode == 0 else ""


def _lines(argv: list[str]) -> subprocess.Popen[str]:
    """A long-running Docker command whose output is read line by line."""
    return subprocess.Popen(  # noqa: S603 - argv built here, no shell
        argv,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
