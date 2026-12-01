"""A deploy rehearsal takes its stack down on every way out: a failure, its deadline and `fleet
cancel`. Every container, volume, network and built image it makes carries its fleet job and its
owner, and its teardown removes only what carries both (docs/deploy.md, D-12).

The witness, 2 Nov 2026: a rehearsal cancelled while held left its network and five volumes on
its sandbox host, and the next rehearsal there failed on "Pool overlaps". The fleet stops a
cancelled job's step with SIGTERM to its process group, then stops the job's slice, which sends
every process left in it SIGTERM again (fleet-scheduler's host agent, posix.stop): the second
signal cut the step's own `compose down`, and the network and volumes carried no label."""

from __future__ import annotations

import importlib
import json
import os
import signal
import subprocess
import sys
from typing import TYPE_CHECKING, Final

import pytest

from dmw.kernel.json_forms import compact_json_text
from tests.setup.mongo_support import SCRIPTS

if TYPE_CHECKING:
    from pathlib import Path
    from types import ModuleType

JOB: Final = "dmw-rehearse-0123abcd-ef01"
OWNED: Final = (f"label=fleet.job={JOB}", "label=dmw.owner=deploy-rehearse")

# A step under run_step whose body holds until it is stopped, then takes a second to tear down.
STEP: Final = """
import sys, time
from pathlib import Path
sys.path.insert(0, sys.argv[2])
from sandbox_runner.job_body import run_step
results = Path(sys.argv[1])

def body():
    try:
        print("ready", flush=True)
        time.sleep(60)
        return "passed"
    finally:
        print("tearing down", flush=True)
        time.sleep(1)
        (results / "torn-down").write_text("done", encoding="utf-8")

sys.exit(run_step(results / "summary.json", {"outcome": "interrupted"}, 5, body))
"""
# A step whose body ends by itself, then tears down as hold() does: stops ignored first.
ENDING_STEP: Final = """
import sys, time
from pathlib import Path
sys.path.insert(0, sys.argv[2])
from sandbox_runner.job_body import ignore_stops, run_step
results = Path(sys.argv[1])

def body():
    try:
        return "passed"
    finally:
        ignore_stops()
        print("tearing down", flush=True)
        time.sleep(1)
        (results / "torn-down").write_text("done", encoding="utf-8")

sys.exit(run_step(results / "summary.json", {"outcome": "interrupted"}, 5, body))
"""


@pytest.fixture
def stack_module(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    monkeypatch.setenv("FLEET_JOB", JOB)
    monkeypatch.delenv("DMW_TEST_DOCKER_LABELS", raising=False)
    return importlib.import_module("deploy_rehearsal_stack")


# Spec: the orchestrator, 2 Nov 2026 (tooling follow-ups, item 1): the teardown runs on cancel.
# The fleet's second SIGTERM, which reaches every process in the job's slice, does not cut it.
@pytest.mark.skipif(sys.platform == "win32", reason="the steps run on the fleet's Linux hosts")
def test_a_cancelled_steps_teardown_outlasts_the_fleets_second_sigterm(tmp_path: Path) -> None:
    step = [sys.executable, "-c", STEP, str(tmp_path), str(SCRIPTS)]
    with subprocess.Popen(step, stdout=subprocess.PIPE, text=True) as child:  # noqa: S603
        assert child.stdout is not None
        try:
            assert child.stdout.readline().strip() == "ready"
            child.send_signal(signal.SIGTERM)  # `fleet cancel`: the step's process group
            assert child.stdout.readline().strip() == "tearing down"
            child.send_signal(signal.SIGTERM)  # the job's slice stopped: every process in it
            assert child.wait(timeout=30) == 1
        finally:
            if child.poll() is None:
                child.kill()
    assert (tmp_path / "torn-down").read_text(encoding="utf-8") == "done"
    summary = json.loads((tmp_path / "summary.json").read_text(encoding="utf-8"))
    assert summary["outcome"] == "failed: SIGTERM"


# Spec: Sol r1 S1: a cancel whose first SIGTERM arrives during the teardown itself (a rehearsal
# that holds 0 hours, or ends on a failure) cuts it neither; the step keeps its outcome.
@pytest.mark.skipif(sys.platform == "win32", reason="the steps run on the fleet's Linux hosts")
def test_a_cancel_during_the_teardown_cuts_it_neither(tmp_path: Path) -> None:
    step = [sys.executable, "-c", ENDING_STEP, str(tmp_path), str(SCRIPTS)]
    with subprocess.Popen(step, stdout=subprocess.PIPE, text=True) as child:  # noqa: S603
        assert child.stdout is not None
        try:
            assert child.stdout.readline().strip() == "tearing down"
            child.send_signal(signal.SIGTERM)  # `fleet cancel`: the step's process group
            child.send_signal(signal.SIGTERM)  # the job's slice stopped: every process in it
            assert child.wait(timeout=30) == 0
        finally:
            if child.poll() is None:
                child.kill()
    assert (tmp_path / "torn-down").read_text(encoding="utf-8") == "done"
    summary = json.loads((tmp_path / "summary.json").read_text(encoding="utf-8"))
    assert summary["outcome"] == "passed"


# A step whose teardown, stops ignored, meets a Docker that never answers: a stand-in command
# that starts a process of its own, as `docker` starts `docker compose`, and never ends.
UNANSWERED_STEP: Final = """
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[2])
from docker_command import run_docker
from sandbox_runner.job_body import ignore_stops, run_step
results = Path(sys.argv[1])
hung = (
    "import subprocess, sys, time;"
    "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)']);"
    "open(sys.argv[1], 'w').write(str(child.pid)); time.sleep(60)"
)
def body():
    try:
        return "passed"
    finally:
        ignore_stops()
        run_docker([sys.executable, "-c", hung, str(results / "plugin.pid")], seconds=2)
sys.exit(run_step(results / "summary.json", {"outcome": "interrupted"}, 5, body))
"""


# Spec: the orchestrator, 1 Dec 2026 (M7): a Docker that doesn't answer during a rehearsal's
# teardown, which no stop interrupts, ends the step with that cause and the fleet's exit code
# for it (125), and takes what the command started with it, instead of holding the step past
# its deadline (dmw-rehearse-rg-move-3-5899, 30 Nov).
@pytest.mark.skipif(sys.platform == "win32", reason="the steps run on the fleet's Linux hosts")
def test_a_docker_that_doesnt_answer_ends_the_teardown_with_its_cause(tmp_path: Path) -> None:
    step = [sys.executable, "-c", UNANSWERED_STEP, str(tmp_path), str(SCRIPTS)]

    ended = subprocess.run(step, capture_output=True, text=True, timeout=30, check=False)  # noqa: S603

    assert ended.returncode == 125, ended.stderr
    summary = json.loads((tmp_path / "summary.json").read_text(encoding="utf-8"))
    assert str(summary["outcome"]).startswith("failed: Docker didn't answer within 2 s: ")
    plugin = int((tmp_path / "plugin.pid").read_text(encoding="utf-8"))
    with pytest.raises(ProcessLookupError):
        os.kill(plugin, 0)


def _blocks(text: str, section: str) -> dict[str, list[str]]:
    """The entries of one top-level section of a compose file this module writes, each with its
    lines, stripped and unquoted."""
    entries: dict[str, list[str]] = {}
    inside, current = False, ""
    for line in text.splitlines():
        if not line.startswith(" "):
            inside = line == f"{section}:"
        elif inside and line.startswith("  ") and not line.startswith("   "):
            current = line.strip().removesuffix(":")
            entries[current] = []
        elif inside:
            entries[current].append(line.strip().replace('"', ""))
    return entries


# Spec: the same item: every container, volume and network the rehearsal makes carries its job
# and its owner; a volume or network it does not make (external) is left alone. The fleet owner,
# 2 Nov 2026 (F126; fleet-jobs skill, "Docker"): an image it builds carries the owner only,
# never `fleet.job`, which a later job's container from it would inherit and the fleet's sweep
# would then remove as this job's leftover.
def test_the_stack_labels_all_it_runs_and_stores_and_its_images_by_owner_only(
    stack_module: ModuleType, stack: object, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    caps = stack_module.REHEARSAL_CAPS
    built = {"web", "server"}
    configured = {
        "services": {
            name: {
                "image": f"{name}:fictional",
                **({"build": {"context": "."}} if name in built else {}),
            }
            for name in caps
        },
        "volumes": {
            "mongo-data": {"name": "rehearsal_mongo-data"},
            "server-data": {"name": "rehearsal_server-data"},
            "shared-cache": {"name": "shared-cache", "external": True},
        },
        "networks": {"dmw": {"name": "rehearsal_dmw", "ipam": {}}},
    }
    answer = subprocess.CompletedProcess([], 0, compact_json_text(configured), "")
    monkeypatch.setattr(stack_module, "run_docker", lambda _argv: answer)
    monkeypatch.setattr(stack_module, "logged", lambda *_args, **_options: 0)
    tree = tmp_path / "new"
    tree.mkdir()
    (tmp_path / "install").mkdir()
    (tmp_path / "install" / "deploy.env").write_text("", encoding="utf-8")  # Caddy's front

    stack.up(tree)  # type: ignore[attr-defined]

    overrides = tmp_path / "new-overrides.yml"
    assert stack.compose[-2:] == ["--file", str(overrides)]  # type: ignore[attr-defined]
    text = overrides.read_text(encoding="utf-8")
    owned = ["labels:", f"fleet.job: {JOB}", "dmw.owner: deploy-rehearse"]
    assert _blocks(text, "volumes") == {"mongo-data": owned, "server-data": owned}
    assert _blocks(text, "networks") == {"dmw": owned}
    services = _blocks(text, "services")
    assert all(lines[:3] == owned for lines in services.values())
    images = {
        name: lines[lines.index("build:") + 1 :]
        for name, lines in services.items()
        if "build:" in lines
    }
    assert images == {name: ["labels:", "dmw.owner: deploy-rehearse"] for name in built}


class FakeDocker:
    """`docker <kind> ls` and `rm` as gate_runner.runs runs them: each kind lists what `left`
    holds of it until it is removed; a kind in `stuck` stays, and the first `cut[kind]` removals
    of a kind fail as docker calls a SIGTERM cuts."""

    def __init__(
        self,
        left: dict[str, list[str]],
        stuck: frozenset[str] = frozenset(),
        cut: dict[str, int] | None = None,
    ) -> None:
        self.left = left
        self.stuck = stuck
        self.cut = dict(cut or {})
        self.listed: list[str] = []
        self.filters: list[tuple[str, ...]] = []
        self.removed: list[tuple[str, tuple[str, ...]]] = []

    def __call__(self, _docker: str, *argv: str) -> list[str]:
        if "--filter" in argv:
            kind = "container" if argv[0] == "ps" else argv[0]
            self.listed.append(kind)
            self.filters.append(tuple(argv[i + 1] for i, a in enumerate(argv) if a == "--filter"))
            return list(self.left.get(kind, []))
        kind = "container" if argv[0] == "rm" else argv[0]
        identifiers = tuple(a for a in argv[1:] if not a.startswith("--") and a != "rm")
        self.removed.append((kind, identifiers))
        if self.cut.get(kind, 0) > 0:
            self.cut[kind] -= 1
            message = f"`docker {kind} rm` failed: terminated"
            raise importlib.import_module("gate_runner.common").GateError(message)
        if kind not in self.stuck:
            self.left[kind] = []
        return []


@pytest.fixture
def stack(stack_module: ModuleType, tmp_path: Path) -> object:
    installation = importlib.import_module("deploy_installation").Installation(tmp_path / "install")
    built = stack_module.RehearsalStack(installation, tmp_path, (18080, 18443))
    built.compose = ["docker", "compose", "--file", "fictional.yml"]
    return built


# Spec: the same item: when the stack's own `compose down` was cut (as the fleet's second
# SIGTERM cuts it), the end removes what still carries both the job's and the owner's labels,
# containers first, and names nothing else. Images it leaves to compose's `--rmi local` and the
# hosts' caches: they carry no job, and the fleet never sweeps them (F126).
def test_the_end_removes_what_still_carries_the_jobs_labels(
    stack_module: ModuleType, stack: object, monkeypatch: pytest.MonkeyPatch
) -> None:
    docker = FakeDocker({"volume": ["rehearsal_mongo-data"], "network": ["5f1e"], "image": ["9a"]})
    monkeypatch.setattr(importlib.import_module("gate_runner.runs"), "docker_lines", docker)
    monkeypatch.setattr(stack_module, "logged", lambda *_args, **_options: 130)

    ended = stack.end()  # type: ignore[attr-defined]

    assert (ended.down_exit, ended.left) == (130, ())
    assert docker.removed == [("volume", ("rehearsal_mongo-data",)), ("network", ("5f1e",))]
    assert "image" not in docker.listed
    assert docker.filters
    assert all(set(OWNED) <= set(filters) for filters in docker.filters)


# Spec: the same item: what the end could not remove is named, so the step fails on it.
def test_the_end_names_what_it_could_not_remove(
    stack_module: ModuleType, stack: object, monkeypatch: pytest.MonkeyPatch
) -> None:
    docker = FakeDocker({"network": ["5f1e"]}, stuck=frozenset({"network"}))
    monkeypatch.setattr(importlib.import_module("gate_runner.runs"), "docker_lines", docker)
    monkeypatch.setattr(stack_module, "logged", lambda *_args, **_options: 0)

    ended = stack.end()  # type: ignore[attr-defined]

    assert ended.left == (("network", "5f1e"),)


# Spec: Sol r1 S1 and r2: a cancel during the end signals the step's docker calls too, twice
# (its process group, then the job's slice); after a rehearsal's own end both can fall on the
# removal by label, each cutting one call: a later pass finishes it.
@pytest.mark.parametrize("cuts", [1, 2])
def test_removals_the_fleets_signals_cut_are_finished_by_a_later_pass(
    stack_module: ModuleType, stack: object, monkeypatch: pytest.MonkeyPatch, cuts: int
) -> None:
    docker = FakeDocker({"volume": ["rehearsal_mongo-data"]}, cut={"volume": cuts})
    monkeypatch.setattr(importlib.import_module("gate_runner.runs"), "docker_lines", docker)
    monkeypatch.setattr(stack_module, "logged", lambda *_args, **_options: 0)

    ended = stack.end()  # type: ignore[attr-defined]

    assert ended.left == ()
    assert docker.removed == [("volume", ("rehearsal_mongo-data",))] * (cuts + 1)


class FakeStack:
    """The rehearsal's stack as hold() uses it: each end is counted in `events`, and leaves
    `left`."""

    events: list[str] = []  # noqa: RUF012 - one list per test, reset by the test
    left: tuple[tuple[str, str], ...] = ()

    def __init__(self, *_args: object) -> None:
        self.installation = _args[0]

    def end(self) -> object:
        FakeStack.events.append("end")
        return importlib.import_module("deploy_rehearsal_stack").Ended(0, FakeStack.left)

    def finish(self, summary: dict[str, object]) -> None:
        """The real stack's finish, over this stack's end."""
        importlib.import_module("deploy_rehearsal_stack").RehearsalStack.finish(self, summary)


# Spec: the same item: hold() ends the stack once on every way out (the rehearsal's outcome, a
# failure, a stop), with stops ignored from before the end starts (Sol r1 S1), and fails when
# the end left anything.
@pytest.mark.usefixtures("stack_module")
@pytest.mark.parametrize("way_out", ["held", "failure", "stop"])
@pytest.mark.parametrize("left", [(), (("volume", "rehearsal_mongo-data"),)])
def test_hold_ends_the_stack_on_every_way_out(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    way_out: str,
    left: tuple[tuple[str, str], ...],
) -> None:
    rehearse = importlib.import_module("deploy_rehearse")
    job_body = importlib.import_module("sandbox_runner.job_body")
    monkeypatch.setenv("FLEET_OUT", str(tmp_path / "results"))
    # Its work folder goes beside the checkout: here, in this test's own folder.
    monkeypatch.setattr(rehearse, "REPOSITORY_ROOT", tmp_path / "checkout")
    monkeypatch.setattr(FakeStack, "events", [])
    monkeypatch.setattr(FakeStack, "left", left)
    monkeypatch.setattr(rehearse, "RehearsalStack", FakeStack)
    # The summary's tool commit comes from git, which a gate's snapshot lacks.
    monkeypatch.setattr(rehearse, "new_summary", lambda commit: {"commit": commit})
    # This test's process keeps its signal handlers: the call is recorded, not made.
    monkeypatch.setattr(
        importlib.import_module("deploy_rehearsal_stack"),
        "ignore_stops",
        lambda: FakeStack.events.append("stops ignored"),
    )

    def rehearsed(*_args: object) -> str:
        if way_out == "stop":
            signalled = "SIGTERM"
            raise job_body.JobStopped(signalled)
        if way_out == "failure":
            failed = "the stack didn't start"
            raise rehearse.SandboxError(failed)
        return "held"

    monkeypatch.setattr(rehearse, "_rehearse", rehearsed)
    ran: list[str] = []

    def run_step(_file: Path, summary: dict[str, object], _minutes: int, body: object) -> int:
        try:
            summary["outcome"] = body()  # type: ignore[operator]
        except (rehearse.SandboxError, job_body.JobStopped) as error:
            summary["outcome"] = f"failed: {error}"
        ran.append(str(summary["outcome"]))
        return 0

    monkeypatch.setattr(rehearse, "run_step", run_step)

    commits = ["--commit", "0" * 40, "--tool-commit", "1" * 40]
    rehearse.main(["hold", *commits, "--name", "fictional", "--hold-minutes", "0"])

    assert FakeStack.events == ["stops ignored", "end"]
    if left:
        assert ran == ["failed: the stack didn't go down: volume rehearsal_mongo-data"]
    else:
        expected = {"held": "held", "failure": "failed: the stack didn't start"}
        assert ran == [expected.get(way_out, "failed: SIGTERM")]
