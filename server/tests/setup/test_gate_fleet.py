"""`just gate` runs as a fleet job: one job per lane, built from its unit, waited for through
coordinator restarts, read back to the gate's own summary line. A job the fleet holds back is
waited for; only an unreachable coordinator sends the gate back to this PC."""

from __future__ import annotations

import importlib
import json
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING, Final

import pytest

from tests.setup.gate_support import FICTIONAL_COMMIT, gate_unit

if TYPE_CHECKING:
    from types import ModuleType

    from tests.setup.gate_support import Unit

SCRIPTS: Final = Path(__file__).resolve().parents[3] / "scripts"
# The fleet's owner set DMW's band: at or below 550, after OWL-RS's work (26 Oct 2026).
DMW_PRIORITY_CEILING: Final = 550


@pytest.fixture
def fleet(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    monkeypatch.syspath_prepend(str(SCRIPTS))
    return importlib.import_module("gate_runner.fleet")


def completed(code: int, stdout: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess([], code, stdout, "")


# Spec: tooling-fixes brief: FLEET_OWNER overrides T3CODE_THREAD_ID; without either,
# the job keeps the fleet's existing owner behaviour.
@pytest.mark.parametrize(
    ("owner", "thread_id", "expected"),
    [
        ("manual-owner", "sample-thread", "manual-owner"),
        ("manual-owner", None, "manual-owner"),
        (None, "sample-thread", "t3:sample-thread"),
        ("", "sample-thread", "t3:sample-thread"),
        (None, None, None),
        ("", "", None),
    ],
)
def test_a_gate_job_uses_the_explicit_owner_then_its_t3_thread(
    fleet: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    owner: str | None,
    thread_id: str | None,
    expected: str | None,
) -> None:
    for name, value in (("FLEET_OWNER", owner), ("T3CODE_THREAD_ID", thread_id)):
        if value is None:
            monkeypatch.delenv(name, raising=False)
        else:
            monkeypatch.setenv(name, value)
    monkeypatch.setattr(fleet.gta_input, "fleet_input", dict)

    spec = fleet.job(gate_unit("linux"), Path("/checkout"))

    if expected is None:
        assert "owner" not in spec
    else:
        assert spec["owner"] == expected


# Spec: S8 slice 1 (31 Oct 2026): a lane's needs pick one kind each (the fleet owner: one kind per
# need set, merge purpose on the job, F64); until F64 folds them, merge gates of the full and
# local kinds take their twins. The job's requested priority stays 540 (the fleet owns effective
# priority); the unit travels in the job's environment, its worker count filled from the ask.
@pytest.mark.parametrize(
    ("lane", "purpose", "kind"),
    [
        ("this-pc", "build", "dmw.gate-local"),
        ("this-pc", "merge", "dmw.gate-local-merge"),
        ("linux-full", "build", "dmw.gate-full"),
        ("linux-full", "merge", "dmw.gate-full-merge"),
        ("linux", None, "dmw.gate"),
        ("docker-pytest", None, "dmw.gate-docker"),
    ],
)
def test_each_lane_is_a_dmw_job_that_runs_its_unit_at_the_gated_commit(
    fleet: ModuleType, lane: str, purpose: str | None, kind: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FLEET_OWNER", "t3:sample-thread")
    gta = {"name": "gta", "source": {"git": "C:/mirror", "rev": "a" * 40}}
    monkeypatch.setattr(fleet.gta_input, "fleet_input", lambda: gta)
    decides = "batch C at e8fc21ae7" if purpose == "merge" else None
    stages = None if lane != "this-pc" else ["static-checks", "server-tests", "check-visible-ids"]
    tests = ("tests/api/a.py",) if lane == "docker-pytest" else ()
    unit = gate_unit(lane, stages, tests=tests, purpose=purpose, decides=decides)
    spec = fleet.job(unit, Path("C:/checkout"))
    (step,) = spec["steps"]

    assert spec["kind"] == kind
    assert (spec["group"], spec["owner"]) == ("dmw", "t3:sample-thread")
    assert spec["priority"] <= DMW_PRIORITY_CEILING
    assert spec["priority"] == 540
    assert spec["priority_reason"] == (decides if purpose == "merge" else fleet.PRIORITY_REASON)
    assert spec.get("priority_class") == ("merge-gate" if purpose == "merge" else None)
    # The job runs in its first git input; a host that can't read GTA gets the pinned one too.
    ships_gta = fleet.LANES[lane].ships_gta
    checkout = {"name": "checkout", "source": {"git": "C:/checkout", "rev": FICTIONAL_COMMIT}}
    assert spec["inputs"] == ([checkout, gta] if ships_gta else [checkout])
    assert spec["id"].startswith(f"dmw-gate-{lane}-{FICTIONAL_COMMIT[:8]}-")
    # No option travels as text: the step names the gate, the unit is in the environment.
    assert step[step.index("scripts/gate.py") :] == ["scripts/gate.py", "--fleet-job"]
    sent = importlib.import_module("gate_runner.plan").GateUnit.from_json(
        spec["env"][fleet.UNIT_VARIABLE]
    )
    cores = spec["requires"]["cores"]
    filled = gate_unit(lane, stages, tests=tests, purpose=purpose, decides=decides, workers=cores)
    assert sent == filled
    # The kind owns roles and hosts; a job only adds to them and names no host.
    assert "roles" not in spec["requires"]
    assert "hosts" not in spec["requires"]
    assert "prefer" not in spec


def test_the_linux_lanes_load_the_fleet_toolchain_and_the_full_one_needs_docker_and_chromium(
    fleet: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(fleet.gta_input, "fleet_input", dict)
    whole = ["static-checks", "server-tests", "check-visible-ids"]
    full = fleet.job(gate_unit("linux-full", whole, purpose="build"), Path("/c"))
    static = fleet.job(gate_unit("linux", workers=3), Path("/c"))

    for spec in (full, static):
        assert spec["steps"][0][:2] == ["sh", "-c"]
        assert "install-toolchain.sh env" in spec["steps"][0][2]
        assert spec["requires"]["os"] == "linux"
    # Spec: every full gate runs the browser check, so it needs the host's chromium-deps.
    assert full["requires"] == {
        "os": "linux",
        "has": ["chromium-deps", "docker"],
        "cores": 8,
        "ram_gb": 11,
    }
    assert (full["est_min"], full["stall_after_min"]) == (15, 30)
    assert "has" not in static["requires"]
    assert (
        importlib.import_module("gate_runner.plan")
        .GateUnit.from_json(static["env"][fleet.UNIT_VARIABLE])
        .workers
        == 3
    )


# Spec: the fleet owner, 31 Oct 2026: focused MongoDB tests go to dmw.gate-docker on the focused
# profile, about 3 GB from the proof's 1.2 GB peak; no exchange stack.
def test_focused_pytest_is_a_docker_job_for_the_named_tests_without_the_exchange_stack(
    fleet: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(fleet.gta_input, "fleet_input", dict)
    plan = importlib.import_module("gate_runner.plan")
    request = plan.Request(lane="docker-pytest", tests=("tests/api/a.py",))
    unit = plan.unit_for(request, FICTIONAL_COMMIT, None)
    spec = fleet.job(unit, Path("/c"))

    assert spec["kind"] == "dmw.gate-docker"
    assert spec["requires"] == {"os": "linux", "has": ["docker"], "cores": 2, "ram_gb": 3}
    assert unit.stages == {plan.Stage.SERVER_TESTS}
    assert unit.tests == ("tests/api/a.py",)
    assert plan.LANES[unit.lane].profile == "focused"


# Spec: the fleet owner, 31 Oct 2026: on dmw.gate-docker every container's --memory and --cpus
# fit within the job's ask, the containers together too; every lane of that kind is held to it.
def test_each_docker_lanes_containers_fit_within_its_ask(fleet: ModuleType) -> None:
    mongo_search = importlib.import_module("mongo_search")
    docker_lanes = {
        name: lane
        for name, lane in fleet.LANES.items()
        if fleet.KINDS[lane.needs] == "dmw.gate-docker"
    }
    assert docker_lanes  # the focused lane, at least
    for name, lane in docker_lanes.items():
        profile = mongo_search.PROFILES[lane.profile]
        memories = (profile.mongod_memory, profile.mongot_memory)
        assert all(memory.endswith("g") for memory in memories), name
        gibibytes = sum(float(memory.removesuffix("g")) for memory in memories)
        assert gibibytes * 2**30 <= lane.ask.ram_gb * 10**9, name
        assert 2 * float(profile.cpus) <= lane.ask.cores, name


@pytest.mark.usefixtures("fleet")
def test_a_focused_lane_without_named_tests_is_refused_before_any_job(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    cli = importlib.import_module("gate_runner.cli")
    monkeypatch.setattr(cli.fleet, "fleet_cli", lambda: pytest.fail("must not access fleet"))

    assert cli.main(["--on", "docker-pytest"]) == 1
    assert "--tests" in capsys.readouterr().err


@pytest.mark.usefixtures("fleet")
@pytest.mark.parametrize(
    ("argv", "stages"),
    [
        (["--on", "docker-pytest", "--tests", "tests/api"], {"server-tests"}),
        (["--on", "linux"], {"static-checks"}),
    ],
)
def test_a_gate_that_runs_here_instead_runs_the_same_unit(
    monkeypatch: pytest.MonkeyPatch, argv: list[str], stages: set[str]
) -> None:
    cli = importlib.import_module("gate_runner.cli")
    ran: list[Unit] = []
    monkeypatch.setattr(cli.fleet, "fleet_cli", lambda: None)

    def local_gate(unit: Unit, **_kwargs: object) -> int:
        ran.append(unit)
        return 0

    monkeypatch.setattr(cli, "local_gate", local_gate)

    assert cli.main(argv) == 0
    (unit,) = ran
    assert {str(stage) for stage in unit.stages} == stages
    assert list(unit.tests) == argv[3:]


@pytest.mark.usefixtures("fleet")
@pytest.mark.parametrize(
    "argv",
    [
        ["--on", "linux", "--tests", "tests/api"],
        ["--local", "--on", "linux", "--tests", "tests/api"],
    ],
)
def test_a_database_free_gate_refuses_named_tests_and_names_the_lane_that_runs_them(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], argv: list[str]
) -> None:
    cli = importlib.import_module("gate_runner.cli")
    started: list[str] = []
    monkeypatch.setattr(cli.fleet, "fleet_cli", lambda: started.append("fleet job"))
    monkeypatch.setattr(cli, "local_gate", lambda *_args, **_kwargs: started.append("local gate"))

    assert cli.main(argv) == 1

    # Refused before a job is queued or a snapshot claimed: nothing silently dropped.
    assert started == []
    error = capsys.readouterr().err
    assert "GATE FAILED: --tests" in error
    assert "--on docker-pytest --tests" in error


# Spec: BV-7 Purpose: full lanes require purpose and merge decisions before fleet access;
# static/focused lanes, --plan and --local take neither purpose nor decisions.
@pytest.mark.usefixtures("fleet")
@pytest.mark.parametrize(
    "argv",
    [
        ["--on", lane, *options]
        for lane in ("this-pc", "linux-full")
        for options in ([], ["--purpose", "merge"], ["--purpose", "merge", "--decides", " "])
    ]
    + [
        [*scope, *options]
        for scope in (["--on", "linux"], ["--on", "docker-pytest"], ["--plan"], ["--local"])
        for options in (["--purpose", "build"], ["--decides", "test"])
    ]
    + [["--purpose", "build", "--decides", "test"]],
)
def test_invalid_purpose_is_refused_before_fleet_access(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], argv: list[str]
) -> None:
    cli = importlib.import_module("gate_runner.cli")
    monkeypatch.setattr(cli.fleet, "fleet_cli", lambda: pytest.fail("must not access fleet"))
    monkeypatch.setattr(cli, "local_gate", lambda *_a, **_k: pytest.fail("must not run locally"))
    # No tray change: on a Linux host the tray refusal would come first (F2).
    no_stage = SimpleNamespace(packaged_in_full_gate=False, tray_in_full_gate=False)
    monkeypatch.setattr(cli.levels, "classified", lambda: no_stage)
    assert cli.main(argv) == 1
    assert "--purpose" in capsys.readouterr().err


# Spec: GR-1: a fleet job runs only the unit it was given; a unit that doesn't read, names
# another format or a short commit, or a stage its lane can't run, fails the job closed.
@pytest.mark.parametrize(
    ("change", "error"),
    [
        ({"format": "dmw-gate-unit/0"}, "doesn't read"),
        ({"revision": "0123abc"}, "full commit"),
        ({"stages": ["check-tray"], "lane": "linux-full"}, "can't run"),
        ({"stages": ["a-stage-nobody-knows"]}, "doesn't read"),
        ({"workers": 0}, "doesn't read"),
    ],
)
def test_a_unit_that_does_not_read_fails_the_job_closed(
    change: dict[str, object], error: str
) -> None:
    plan = importlib.import_module("gate_runner.plan")
    unit = gate_unit("linux-full", ["static-checks", "server-tests"], workers=2)
    assert plan.GateUnit.from_json(unit.to_json()) == unit
    text = json.dumps({**json.loads(unit.to_json()), **change})  # noqa: TID251 - the unit's wire form

    with pytest.raises(plan.GateError, match=error):
        plan.GateUnit.from_json(text)


def test_an_unreachable_coordinator_is_told_apart_from_a_refusal(
    fleet: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    answers = iter(
        [
            completed(fleet.COORDINATOR_UNREACHABLE),
            completed(0, '{"submitted": ["dmw-gate-1"]}'),
            completed(1),
            completed(0, ""),
        ]
    )
    monkeypatch.setattr(fleet, "capture", lambda *_args, **_kwargs: next(answers))
    spec = {"id": "dmw-gate-1"}

    assert fleet.submit("fleet", spec) is None
    assert fleet.submit("fleet", spec) == "dmw-gate-1"
    with pytest.raises(fleet.GateError, match="refused"):
        fleet.submit("fleet", spec)
    # An unreadable answer is never resubmitted: the job may be queued already.
    with pytest.raises(fleet.GateError, match="fleet list --mine"):
        fleet.submit("fleet", spec)


class FakeWaiter:
    """`fleet wait`: still waiting for `slices` timeouts, then exit `code` with `stdout`."""

    def __init__(self, slices: int, code: int, stdout: str) -> None:
        self.slices, self.code, self.stdout = slices, code, stdout
        self.returncode: int | None = None

    def __enter__(self) -> FakeWaiter:
        return self

    def __exit__(self, *_exception: object) -> None:
        return None

    def kill(self) -> None:
        """Called when the deadline passes before this waiter answers."""

    def communicate(self, timeout: float) -> tuple[str, None]:
        if self.slices:
            self.slices -= 1
            raise subprocess.TimeoutExpired(["fleet", "wait"], timeout)
        self.returncode = self.code
        return self.stdout, None


def test_waiting_survives_a_coordinator_restart_and_a_slow_queue(
    fleet: ModuleType, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    done = '{"id": "j", "state": "done", "note": "", "results": "R"}'
    # The first waiter sees the queue twice, then a coordinator restart; the second sees the end.
    waiters = iter([FakeWaiter(2, fleet.COORDINATOR_UNREACHABLE, ""), FakeWaiter(0, 0, done)])
    started: list[FakeWaiter] = []

    def popen(*_args: object, **_kwargs: object) -> FakeWaiter:
        started.append(waiter := next(waiters))
        return waiter

    monkeypatch.setattr(fleet.subprocess, "Popen", popen)
    reason = completed(0, "waits: kraris-gptler admits new work above its RAM floor")
    monkeypatch.setattr(fleet, "capture", lambda *_args, **_kwargs: reason)
    monkeypatch.setattr(fleet, "RETRY_SECONDS", 0)

    ended = fleet.wait("fleet", "j", fleet.time.monotonic() + 60)

    assert ended["state"] == "done"
    assert len(started) == 2  # one waiter per coordinator session, not one per slice
    # The reason is printed once while it stays the same.
    assert capsys.readouterr().out.count("RAM floor") == 1


def test_an_unreadable_wait_answer_is_waited_on_again_and_fails_closed_at_the_deadline(
    fleet: ModuleType, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # After the coordinator restart of 29 Oct 2026, 02:07, `fleet wait` ended with no JSON.
    done = '{"id": "j", "state": "done", "note": "", "results": "R"}'
    answers = iter([(1, ""), (0, "upstream connect error"), (0, "[]"), (0, done)])
    monkeypatch.setattr(
        fleet.subprocess, "Popen", lambda *_args, **_kwargs: FakeWaiter(0, *next(answers))
    )
    pause = fleet.RETRY_SECONDS
    monkeypatch.setattr(fleet, "RETRY_SECONDS", 0)

    assert fleet.wait("fleet", "j", fleet.time.monotonic() + 60)["state"] == "done"
    assert capsys.readouterr().out.count("gave no answer") == 3

    # The same unreadable answer until the deadline: the gate fails, naming it.
    monkeypatch.setattr(
        fleet.subprocess, "Popen", lambda *_args, **_kwargs: FakeWaiter(0, 0, "not json")
    )
    with pytest.raises(fleet.GateError, match=r"could not be read .*'not json'"):
        fleet.wait("fleet", "j", fleet.time.monotonic() + 0.05)

    # A coordinator that stays away (exit 4, no output) is named too, not an older answer.
    restarts = iter([FakeWaiter(0, 0, "not json")])
    monkeypatch.setattr(
        fleet.subprocess,
        "Popen",
        lambda *_args, **_kwargs: next(restarts, FakeWaiter(0, fleet.COORDINATOR_UNREACHABLE, "")),
    )
    with pytest.raises(fleet.GateError, match=r"could not be read \(exit 4, output ''\)"):
        fleet.wait("fleet", "j", fleet.time.monotonic() + 0.05)

    # The retry pause ends at the deadline: the gate fails then, not a full pause later.
    monkeypatch.setattr(fleet, "RETRY_SECONDS", pause)
    monkeypatch.setattr(
        fleet.subprocess,
        "Popen",
        lambda *_args, **_kwargs: FakeWaiter(0, fleet.COORDINATOR_UNREACHABLE, ""),
    )
    started = fleet.time.monotonic()
    with pytest.raises(fleet.GateError):
        fleet.wait("fleet", "j", started + 0.2)
    assert fleet.time.monotonic() - started < pause / 2


@pytest.mark.parametrize(
    ("state", "log", "code"),
    [
        ("done", "plan\n\nGATE PASSED at abc (dmw-gate-1): required outcomes passed.\n", 0),
        ("failed", "pytest output\n\nGATE FAILED: static checks failed\n", 1),
        ("failed", None, 1),
    ],
)
def test_the_job_ends_with_the_gates_own_summary_line(
    fleet: ModuleType,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    *,
    state: str,
    log: str | None,
    code: int,
) -> None:
    if log is not None:
        (tmp_path / fleet.LOG_NAME).write_text(log, encoding="utf-8")
    ended = {"id": "j", "state": state, "note": "exit 1", "results": str(tmp_path)}

    assert fleet.report("j", ended) == code

    printed = capsys.readouterr()
    last = (printed.out + printed.err).strip().splitlines()[-1]
    assert last.startswith("GATE PASSED" if code == 0 else "GATE FAILED")
    if state == "failed" and log is not None:
        assert "pytest output" in printed.out


def test_a_fleet_gate_reports_its_hosts_peak_memory_rise(
    fleet: ModuleType, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # The measurement each target's ram_gb comes from: the start minus the lowest sample.
    readings = iter([20.0, 17.5, 12.25, 15.0])
    monkeypatch.setattr(fleet, "available_memory_gb", lambda: next(readings, 15.0))
    monkeypatch.setattr(fleet, "MEMORY_SAMPLE_SECONDS", 0.01)

    with fleet.host_memory_sampled():
        fleet.time.sleep(0.2)

    assert "7.8 GB peak rise" in capsys.readouterr().out


def test_a_job_serves_the_pinned_gta_alone_from_the_fleets_shared_repository(
    fleet: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    gta_input = fleet.gta_input
    git = [
        shutil.which("git") or "git",
        "-c",
        "user.name=Fictional",
        "-c",
        "user.email=f@example.org",
    ]

    def run(*argv: str, check: bool = True) -> subprocess.CompletedProcess[str]:
        return subprocess.run([*git, *argv], capture_output=True, text=True, check=check)  # noqa: S603 - fixed git argv

    # The fleet's layout on a host: a shared bare repository holding the staged commits, and
    # the job's checkout a worktree of it.
    source, shared = tmp_path / "source", tmp_path / "repo.git"
    run("init", "-q", str(source))
    run("-C", str(source), "commit", "-q", "--allow-empty", "-m", "fictional pinned GTA")
    commit = run("-C", str(source), "rev-parse", "HEAD").stdout.strip()
    run("init", "-q", "--bare", str(shared))
    run("--git-dir", str(shared), "fetch", "-q", str(source), f"{commit}:refs/heads/fleet/{commit}")
    run(
        "--git-dir",
        str(shared),
        "worktree",
        "add",
        "-q",
        "--detach",
        str(tmp_path / "work"),
        commit,
    )
    monkeypatch.setattr(gta_input, "pinned_commit", lambda: commit)
    monkeypatch.delenv("GIT_SSH_COMMAND", raising=False)

    gta_input.serve_from_checkout(tmp_path / "work", tmp_path)

    served = run("ls-remote", "ssh://git@github.com/HisQu/GTA.git").stdout
    assert served.split() == [commit, "HEAD", commit, "refs/heads/pinned"]
    other = run("ls-remote", "ssh://git@github.com/HisQu/Other.git", check=False)
    assert other.returncode != 0
    assert "only HisQu/GTA.git is served" in other.stderr
