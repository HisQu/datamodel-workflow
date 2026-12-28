"""What the gate records and watches (CPU-02): each phase's times and process-tree CPU seconds
with the JUnit report in its results, and a MongoDB stack that dies or a container killed for
memory stops the server tests at once, naming why. An exchange test restarting its own
container is no death. Fictional runs only; no Docker."""

from __future__ import annotations

import importlib
import io
import json
import subprocess
import sys
import threading
from typing import TYPE_CHECKING, ClassVar, Final, override

import pytest

from dmw.kernel.json_forms import compact_json_text

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from pathlib import Path
    from types import ModuleType

RUN_ID: Final = "dmw-gate-0000abcd"
NO_CONTAINERS: Final = subprocess.CompletedProcess(["docker"], 0, "", "")


def module(name: str) -> ModuleType:
    return importlib.import_module(f"gate_runner.{name}")


# Spec: PI-4: stopping a phase (the death watch stops the server tests') kills its running process
# and its descendants, and a tree that attaches to it afterwards is stopped as it attaches.
def test_a_phase_stop_kills_running_and_later_trees(tmp_path: Path) -> None:
    processes, phase_module = importlib.import_module("process_tree"), module("phases")
    phases = phase_module.PhaseLog(RUN_ID, "0000abc", phase_module.Scope.FULL)
    command = [
        sys.executable,
        "-c",
        "import subprocess,sys,time; "
        "subprocess.Popen([sys.executable,'-c','import time;time.sleep(120)']); "
        "print('ready',flush=True); time.sleep(120)",
    ]
    with phases.phase("server-tests") as phase:
        for late in (False, True):
            tree = processes.ProcessTree(command, tmp_path, None)
            try:
                if not late:
                    assert tree.process.stdout.readline().strip() == b"ready"
                phase.attach(tree)
                if not late:
                    phase.stop()
                tree.process.communicate(timeout=5)  # inherited stdout proves the child ended too
                assert tree.process.returncode != 0
            finally:
                tree.stop()
                tree.process.communicate(timeout=5)
                if sys.platform == "win32":
                    tree.wait()  # close the job handle after communicate reaps the process


def test_the_phase_log_records_times_and_cpu_and_keeps_the_junit_report(tmp_path: Path) -> None:
    common, log_module = module("common"), module("phases")
    phases = log_module.PhaseLog(RUN_ID, "0000abc", log_module.Scope.FULL)
    with phases.phase("busy") as phase:
        common.run([sys.executable, "-c", "sum(range(10**6))"], tmp_path, quiet=True, phase=phase)
    with pytest.raises(common.GateError), phases.phase("broken") as phase:
        common.run([sys.executable, "-c", "raise SystemExit(3)"], tmp_path, quiet=True, phase=phase)
    with phases.phase("no command"):
        pass
    junit = tmp_path / "junit.xml"
    junit.write_text("<testsuites/>", encoding="utf-8")

    phases.write(tmp_path / "results", junit, "`python` failed (exit 3).")

    log = json.loads((tmp_path / "results" / "gate-phases.json").read_text(encoding="utf-8"))
    assert (log["scope"], log["outcome"]) == ("full", "failed")
    busy, broken, idle = log["phases"]
    assert (busy["name"], busy["status"], broken["status"]) == ("busy", "passed", "failed")
    assert busy["cpu_seconds"] > 0
    assert idle["cpu_seconds"] is None, "no command ran: nothing was measured"
    assert busy["started_at"] <= busy["ended_at"]
    assert (tmp_path / "results" / "gate-outcomes.xml").read_text(encoding="utf-8")


def test_a_phase_stopped_before_its_command_starts_stops_it_at_once(tmp_path: Path) -> None:
    """A database can die before the tests' processes exist; they must not run on regardless."""
    common, log_module = module("common"), module("phases")
    phases = log_module.PhaseLog(RUN_ID, "0000abc", log_module.Scope.FULL)
    sleeper = [sys.executable, "-c", "import time; time.sleep(120)"]
    with phases.phase("server-tests") as phase:
        phase.stop()
        with pytest.raises(common.GateError):
            common.run(sleeper, tmp_path, quiet=True, phase=phase)
    assert phase.wall_seconds is not None
    assert phase.wall_seconds < 60


class FakeWatch:
    """A watch whose MongoDB dies while the tests run."""

    last: ClassVar[FakeWatch]
    late: ClassVar[bool] = False
    """It reports the death only when stopped, after the tests ended."""

    def __init__(self, _docker: str, _gate_run: object) -> None:
        self.death: str | None = None
        self.on_death: Callable[[str], None] = lambda _why: None
        self.stopped = False
        FakeWatch.last = self

    def start(self) -> None:
        pass

    def observe_server(self, _root: Path) -> None:
        pass

    def die(self) -> None:
        self.death = f"{RUN_ID}-mongo: oom at 2026-10-27T16:08:41"
        self.on_death(self.death)

    def stop(self) -> None:
        if FakeWatch.late and not self.stopped:
            self.die()
        self.stopped = True

    def summary(self) -> dict[str, object]:
        return {"stopped_tests": self.death}


# Spec: CPU-02: a MongoDB that dies stops the tests and fails the gate, naming it; Sol S2-2
# (31 Oct 2026): so does one whose death Docker reported only as the tests ended and passed.
@pytest.mark.parametrize("late", [False, True])
def test_a_mongodb_that_dies_stops_the_server_tests_and_the_gate_names_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, late: bool
) -> None:
    containers, runs = module("containers"), module("runs")
    removed: list[str] = []
    monkeypatch.setattr(FakeWatch, "late", late)

    def pytest_run(*_args: object, **_kwargs: object) -> str:
        if late:
            return "1 passed"
        FakeWatch.last.die()
        message = "`pytest` failed (exit 1)."
        raise containers.GateError(message)

    monkeypatch.setattr(containers, "tool", lambda name: name)
    monkeypatch.setattr(containers, "ContainerWatch", FakeWatch)
    monkeypatch.setattr(containers, "start_databases", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(containers, "run", pytest_run)
    monkeypatch.setattr(containers, "remove_run", lambda _docker, run_id: removed.append(run_id))
    log_module = module("phases")
    phases = log_module.PhaseLog(RUN_ID, "0000abc", log_module.Scope.FULL)

    with pytest.raises(containers.GateError) as caught:
        containers.test_against_databases(
            tmp_path,
            ["pytest"],
            containers.Exchange("Q", "N", "7001", "8080", (), "fictional"),
            "nrese",
            runs.GateRun(RUN_ID, 1),
            phases,
            rerun=["rerun"],
            with_exchange=False,
            profile=containers.mongo_search.PROFILES["full-suite"],
        )

    assert str(caught.value).startswith(f"the server tests were stopped: {RUN_ID}-mongo: oom")
    assert FakeWatch.last.stopped
    assert removed == [RUN_ID]
    assert [(phase.name, phase.status) for phase in phases.phases] == [
        ("databases", "passed"),
        ("server-tests", "failed"),
        ("cleanup", "passed"),
    ]
    assert phases.containers == {"stopped_tests": FakeWatch.last.death}


class FakeEvents:
    """`docker events`, followed as a process tree (docker_command.follow_docker), that has
    reported its lines."""

    def __init__(self, lines: list[dict[str, object]]) -> None:
        self.process = self
        self.stdout = io.StringIO("".join(compact_json_text(line) + "\n" for line in lines))

    def stop(self) -> None:
        pass

    def wait(self, _timeout: float | None = None) -> int:
        return 0


def event(action: str, name: str) -> dict[str, object]:
    return {"Action": action, "Actor": {"Attributes": {"name": name, "exitCode": "137"}}}


@pytest.mark.parametrize(
    ("events", "death"),
    [
        ([event("die", f"{RUN_ID}-exchange-qlever-1")], None),
        ([event("oom", f"{RUN_ID}-exchange-nrese-1")], f"{RUN_ID}-exchange-nrese-1: oom"),
        (
            [event("die", f"{RUN_ID}-exchange-qlever-1"), event("die", f"{RUN_ID}-mongot")],
            f"{RUN_ID}-mongot: die",
        ),
        (
            [event("oom", f"{RUN_ID}-mongo"), event("die", f"{RUN_ID}-mongo")],
            f"{RUN_ID}-mongo: oom",
        ),
    ],
)
def test_the_watch_stops_the_tests_for_a_dead_database_or_any_oom_but_not_a_restart(
    monkeypatch: pytest.MonkeyPatch, events: list[dict[str, object]], death: str | None
) -> None:
    watch_module, runs = module("watch"), module("runs")
    monkeypatch.setattr(watch_module, "follow_docker", lambda _argv: FakeEvents(events))
    monkeypatch.setattr(watch_module, "SAMPLE_SECONDS", 3600)
    monkeypatch.setattr(watch_module, "run_docker", lambda *_args, **_kwargs: NO_CONTAINERS)
    stopped: list[str] = []
    watch = watch_module.ContainerWatch("docker", runs.GateRun(RUN_ID, 1))
    watch.on_death = stopped.append

    watch.start()
    watch._threads[0].join()  # noqa: SLF001 - the event reader ends with its stream
    watch.stop()

    assert len(watch.events) == len(events)
    if death is None:
        assert (watch.death, stopped) == (None, [])
    else:
        assert watch.death is not None
        assert watch.death.startswith(death)
        assert stopped == [watch.death]


# Spec: the orchestrator, 27 Dec 2026 (S2): a container's recorded peak holds through a restart. The
# exchange tests restart QLever and NRESE; their new cgroup's peak starts again, so the end alone
# read 0.02 GB of both.
def test_a_containers_peak_is_the_highest_it_reached_before_or_after_a_restart(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    watch_module, runs = module("watch"), module("runs")
    qlever, sampled = f"{RUN_ID}-exchange-qlever-1", threading.Event()
    peaks = iter(["300", "700"])  # then it restarts

    def run_docker(argv: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        said = ""
        if argv[1] == "ps":
            said = f"{qlever}\n"
        elif argv[2] == qlever and argv[-1].endswith("memory.peak"):
            said = next(peaks, "20")
            if said == "20":
                sampled.set()
        return subprocess.CompletedProcess(argv, 0, said, "")

    monkeypatch.setattr(watch_module, "follow_docker", lambda _argv: FakeEvents([]))
    monkeypatch.setattr(watch_module, "SAMPLE_SECONDS", 0.01)
    monkeypatch.setattr(watch_module, "run_docker", run_docker)
    watch = watch_module.ContainerWatch("docker", runs.GateRun(RUN_ID, 1))

    watch.start()
    assert sampled.wait(5)
    watch.stop()

    assert watch.containers[qlever]["peak_memory_bytes"] == 700


class HeldEvents(FakeEvents):
    """`docker events` whose reported lines reach the reader only as the watch stops it."""

    def __init__(self, lines: list[dict[str, object]]) -> None:
        super().__init__(lines)
        self.released = threading.Event()
        self.reported = self.stdout
        self.stdout = self.after_release()  # type: ignore[assignment]

    def after_release(self) -> Iterator[str]:
        self.released.wait(5)
        yield from self.reported

    @override
    def stop(self) -> None:
        self.released.set()


# Spec: Sol S2-2 (31 Oct 2026): what Docker reported before the stop is read before the watch
# stops reading, so a MongoDB's death as the tests ended still counts.
def test_a_death_docker_reported_before_the_stop_still_counts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    watch_module, runs = module("watch"), module("runs")
    held = HeldEvents([event("oom", f"{RUN_ID}-mongo")])
    monkeypatch.setattr(watch_module, "follow_docker", lambda _argv: held)
    monkeypatch.setattr(watch_module, "SAMPLE_SECONDS", 3600)
    monkeypatch.setattr(watch_module, "run_docker", lambda *_args, **_kwargs: NO_CONTAINERS)
    watch = watch_module.ContainerWatch("docker", runs.GateRun(RUN_ID, 1))

    watch.start()
    watch.stop()
    watch.stop()  # a second stop changes nothing

    assert watch.death is not None
    assert watch.death.startswith(f"{RUN_ID}-mongo: oom")


def inspected(code: int, stdout: str, stderr: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(["docker", "inspect"], code, stdout, stderr)


# Spec: Sol r4 (31 Oct 2026): an event Docker never wrote out before the stop is lost, so once
# the tests have used the stack, the watch asks Docker for mongod and mongot themselves: gone,
# stopped or OOM-killed is a death, and a probe that doesn't answer fails closed, never a pass.
@pytest.mark.parametrize(
    ("probe", "death"),
    [
        (inspected(0, f"/{RUN_ID}-mongo true false\n/{RUN_ID}-mongot true false\n"), None),
        (
            inspected(
                1, f"/{RUN_ID}-mongot true false\n", f"Error: No such object: {RUN_ID}-mongo"
            ),
            f"{RUN_ID}-mongo: gone as the tests ended",
        ),
        (  # Docker CLI 29's spelling
            inspected(
                1, f"/{RUN_ID}-mongo true false\n", f"error: no such object: {RUN_ID}-mongot"
            ),
            f"{RUN_ID}-mongot: gone as the tests ended",
        ),
        (
            inspected(0, f"/{RUN_ID}-mongo false false\n/{RUN_ID}-mongot true false\n"),
            f"{RUN_ID}-mongo: stopped as the tests ended",
        ),
        (
            inspected(0, f"/{RUN_ID}-mongo true false\n/{RUN_ID}-mongot true true\n"),
            f"{RUN_ID}-mongot: oom-killed as the tests ended",
        ),
        (
            inspected(1, "", "Cannot connect to the Docker daemon"),
            "the databases could not be checked as the tests ended: Cannot connect",
        ),
    ],
)
def test_a_stack_that_no_longer_runs_when_the_tests_end_is_a_death(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    probe: subprocess.CompletedProcess[str],
    death: str | None,
) -> None:
    watch_module, runs = module("watch"), module("runs")
    monkeypatch.setattr(watch_module, "follow_docker", lambda _argv: FakeEvents([]))
    monkeypatch.setattr(watch_module, "SAMPLE_SECONDS", 3600)

    def run_docker(argv: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        return probe if argv[1] == "inspect" else NO_CONTAINERS

    monkeypatch.setattr(watch_module, "run_docker", run_docker)
    watch = watch_module.ContainerWatch("docker", runs.GateRun(RUN_ID, 1))

    watch.start()
    watch.observe_server(tmp_path)  # the stack answered; no counters script in this folder
    watch.stop()

    if death is None:
        assert watch.death is None
    else:
        assert watch.death is not None
        assert watch.death.startswith(death)
