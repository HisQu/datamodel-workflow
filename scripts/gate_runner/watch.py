"""The run's containers while the server tests use them: Docker's samples of each, mongod's
memory by kind, and Docker's `oom` and `die` events (CPU-02).

The tests need the MongoDB stack alive. When it dies or any container is OOM-killed, the watch
stops the tests at once and names why: every test after it would wait out its server
selection timeout for a database that is gone. The exchange tests restart their own
containers, so an exchange container's `die` is recorded, not fatal. At the end each container
still running reports its cgroup's exact peak memory and CPU seconds."""

from __future__ import annotations

import json
import re
import subprocess
import threading
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final

from .common import RUN_LABEL, capture
from .phases import now

if TYPE_CHECKING:
    from collections.abc import Callable

    from .runs import GateRun

SAMPLE_SECONDS: Final = 5
STATS_TIMEOUT_SECONDS: Final = 30
UNITS: Final = {
    "b": 1,
    "kb": 1000,
    "mb": 1000**2,
    "gb": 1000**3,
    "kib": 1024,
    "mib": 1024**2,
    "gib": 1024**3,
}
MONGOD_MEMORY_KINDS: Final = ("anon", "file", "shmem")
"""mongod's memory.stat by kind: its own heap, page cache, and tmpfs (its data, index and oplog)."""
CGROUP: Final = "/sys/fs/cgroup"
FATAL_EVENTS: Final = frozenset({"oom"})


def size_bytes(text: str) -> int | None:
    """`310.9MiB` as Docker prints a size; None if unreadable."""
    found = re.fullmatch(r"\s*([\d.]+)\s*([A-Za-z]+)\s*", text)
    if found is None or (unit := UNITS.get(found[2].lower())) is None:
        return None
    return round(float(found[1]) * unit)


@dataclass(slots=True)
class ContainerRecord:
    samples: list[dict[str, object]] = field(default_factory=list)
    peak_memory_bytes: int | None = None
    """The cgroup's own peak at the end (memory.peak), else the highest sample."""
    cpu_seconds: float | None = None
    """The cgroup's CPU time at the end (cpu.stat); None if it ended before."""


class ContainerWatch:
    """Samples and events of the run's containers between `start` and `stop`."""

    def __init__(self, docker: str, gate_run: GateRun) -> None:
        self.docker, self.gate_run = docker, gate_run
        self.on_death: Callable[[str], None] = lambda _why: None
        """What stops the tests; set once they run."""
        self.containers: dict[str, ContainerRecord] = {}
        self.events: list[dict[str, object]] = []
        self.death: str | None = None
        """Why the watch stopped the tests, if it did."""
        self._stopping = threading.Event()
        self._lock = threading.Lock()
        self._events: subprocess.Popen[str] | None = None
        self._threads: list[threading.Thread] = []

    def start(self) -> None:
        label = f"label={RUN_LABEL}={self.gate_run.run_id}"
        argv = [self.docker, "events", "--filter", "type=container", "--filter", label]
        argv += ["--filter", "event=oom", "--filter", "event=die", "--format", "{{json .}}"]
        self._events = subprocess.Popen(  # noqa: S603 - argv built here, no shell
            argv,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        for target in (self._read_events, self._sample):
            thread = threading.Thread(target=target, daemon=True)
            thread.start()
            self._threads.append(thread)

    def stop(self) -> None:
        """Before the run's containers are removed: their removal is no death."""
        self._stopping.set()
        if self._events is not None:
            self._events.terminate()
            self._events.wait()
        for thread in self._threads:
            thread.join()
        for name in self._running():
            self._final(name)

    def summary(self) -> dict[str, object]:
        return {
            "sample_seconds": SAMPLE_SECONDS,
            "events": self.events,
            "stopped_tests": self.death,
            "containers": {
                name: {
                    "peak_memory_bytes": record.peak_memory_bytes,
                    "cpu_seconds": record.cpu_seconds,
                    "samples": record.samples,
                }
                for name, record in self.containers.items()
            },
        }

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
            with self._lock:
                self.events.append(seen)
            fatal = action in FATAL_EVENTS or name in {stack.mongo, stack.mongot}
            if fatal and self.death is None:
                peak = self._highest_sample(name)
                shown = "" if peak is None else f"; highest sample {peak / 2**30:.2f} GiB"
                self.death = f"{name}: {action} at {seen['at']}{shown}"
                self.on_death(self.death)

    def _sample(self) -> None:
        stack = self.gate_run.search_stack
        while not self._stopping.wait(SAMPLE_SECONDS):
            names = self._running()
            if not names:
                continue
            stats = self._capture(["stats", "--no-stream", "--format", "{{json .}}", *names])
            mongod = self._memory_kinds(stack.mongo) if stack.mongo in names else {}
            at = now()
            for line in stats.splitlines():
                try:
                    found = json.loads(line)
                except ValueError:
                    continue
                name = str(found.get("Name", ""))
                usage, _, limit = str(found.get("MemUsage", "")).partition("/")
                sample: dict[str, object] = {
                    "at": at,
                    "memory_bytes": size_bytes(usage),
                    "memory_limit_bytes": size_bytes(limit),
                    "cpu_percent": _percent(str(found.get("CPUPerc", ""))),
                }
                if name == stack.mongo:
                    sample |= mongod
                with self._lock:
                    self.containers.setdefault(name, ContainerRecord()).samples.append(sample)

    def _running(self) -> list[str]:
        label = f"label={RUN_LABEL}={self.gate_run.run_id}"
        return self._capture(["ps", "--filter", label, "--format", "{{.Names}}"]).split()

    def _memory_kinds(self, name: str) -> dict[str, int]:
        text = self._capture(["exec", name, "cat", f"{CGROUP}/memory.stat"])
        values = dict(line.split(maxsplit=1) for line in text.splitlines() if " " in line)
        return {
            f"{kind}_bytes": int(values[kind]) for kind in MONGOD_MEMORY_KINDS if kind in values
        }

    def _final(self, name: str) -> None:
        """The cgroup's exact peak memory and CPU time; samples' highest where it can't say."""
        record = self.containers.setdefault(name, ContainerRecord())
        peak = self._capture(["exec", name, "cat", f"{CGROUP}/memory.peak"]).strip()
        cpu = self._capture(["exec", name, "cat", f"{CGROUP}/cpu.stat"])
        usage = re.search(r"^usage_usec (\d+)$", cpu, re.MULTILINE)
        record.peak_memory_bytes = int(peak) if peak.isdigit() else self._highest_sample(name)
        record.cpu_seconds = None if usage is None else int(usage[1]) / 1_000_000

    def _highest_sample(self, name: str) -> int | None:
        with self._lock:
            record = self.containers.get(name)
            values = [
                value
                for sample in (record.samples if record else [])
                if isinstance(value := sample.get("memory_bytes"), int)
            ]
        return max(values, default=None)

    def _capture(self, argv: list[str]) -> str:
        """A Docker command's output; empty if it failed: watching never fails the gate."""
        try:
            result = capture([self.docker, *argv], timeout=STATS_TIMEOUT_SECONDS)
        except (OSError, subprocess.TimeoutExpired):
            return ""
        return result.stdout if result.returncode == 0 else ""


def _percent(text: str) -> float | None:
    try:
        return float(text.strip().rstrip("%"))
    except ValueError:
        return None
