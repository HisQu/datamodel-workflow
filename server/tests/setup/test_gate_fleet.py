"""`just gate` runs as a fleet job: refused before any job when its options can't run, waited
for through coordinator restarts, read back to the gate's own summary line. A job the fleet
holds back is waited for; only an unreachable coordinator sends the gate back to this PC. What
the job is, from its unit and lane: test_gate_plan.py."""

from __future__ import annotations

import importlib
import shutil
import subprocess
import threading
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from tests.setup.gate_support import FICTIONAL_COMMIT, gate_unit

if TYPE_CHECKING:
    from types import ModuleType

    from tests.setup.gate_support import Unit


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
    monkeypatch.setattr(fleet.gta_input, "fleet_input", lambda _revision: {})

    spec = fleet.job(gate_unit("static"), Path("/checkout"))

    if expected is None:
        assert "owner" not in spec
    else:
        assert spec["owner"] == expected


# Spec: S8 slice 2 (31 Oct 2026): without the fleet the gate runs here the units it planned, one
# after another; the first that fails ends it. Named tests are one focused unit; without
# origin/v2 there is no change to classify, so every lane runs (fail closed).
@pytest.mark.usefixtures("fleet")
@pytest.mark.parametrize(
    ("argv", "failing", "labels"),
    [
        (["--tests", "tests/api"], None, ["focused"]),
        (
            [],
            None,
            [
                "static",
                "server-api",
                "server-seeding",
                "server-threads",
                "server-containers",
                "server-rest",
                "exchange",
                "visible-ids",
                "packaged",
                "tray",
            ],
        ),
        ([], "server-api", ["static", "server-api"]),
    ],
)
def test_a_gate_that_runs_here_runs_its_units_in_turn_until_one_fails(
    monkeypatch: pytest.MonkeyPatch,
    argv: list[str],
    failing: str | None,
    labels: list[str],
) -> None:
    cli = importlib.import_module("gate_runner.cli")
    ran: list[Unit] = []
    # A snapshot runs these tests, no git work tree: HEAD is given, origin/v2 is missing.
    monkeypatch.setattr(cli, "head", lambda **_: FICTIONAL_COMMIT)
    monkeypatch.setattr(cli.levels, "resolved", lambda *_args: None)
    monkeypatch.setattr(cli.fleet, "fleet_cli", lambda: None)
    # The named tests exist at the tip (refused otherwise: test_gate_quick_checks.py).
    monkeypatch.setattr(cli, "tracked_at", lambda *_args: True)
    # The full set holds the tray, which runs here only on Windows (test_gate_merge_input.py).
    monkeypatch.setattr(cli.sys, "platform", "win32")

    def local_gate(unit: Unit, **_kwargs: object) -> int:
        ran.append(unit)
        return 1 if unit.label == failing else 0

    monkeypatch.setattr(cli, "local_gate", local_gate)

    assert cli.main(argv) == (0 if failing is None else 1)
    assert [unit.label for unit in ran] == labels
    assert {unit.revision for unit in ran} == {FICTIONAL_COMMIT}
    if argv:
        assert ran[0].tests == ("tests/api",)


# Spec: BV-7 Purpose and S8 slice 2: options no run can honour are refused before the fleet is
# asked or a snapshot claimed: a merge gate needs what it decides, which only a merge gate takes;
# --plan prints what each purpose runs, so it takes none; a merge gate is a fleet job, never
# --local; named tests are no full gate.
@pytest.mark.usefixtures("fleet")
@pytest.mark.parametrize(
    "argv",
    [
        ["--purpose", "merge"],
        ["--purpose", "merge", "--decides", " "],
        ["--decides", "test"],
        ["--purpose", "build", "--decides", "test"],
        ["--plan", "--purpose", "build"],
        ["--plan", "--decides", "test"],
        ["--local", "--purpose", "merge", "--decides", "test"],
        ["--tests", "tests/api", "--purpose", "build"],
    ],
)
def test_invalid_purpose_is_refused_before_fleet_access(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], argv: list[str]
) -> None:
    cli = importlib.import_module("gate_runner.cli")
    monkeypatch.setattr(cli.fleet, "fleet_cli", lambda: pytest.fail("must not access fleet"))
    monkeypatch.setattr(cli, "local_gate", lambda *_a, **_k: pytest.fail("must not run locally"))
    monkeypatch.setattr(cli, "head", lambda **_: pytest.fail("must not read HEAD"))
    monkeypatch.setattr(cli.levels, "classified", lambda *_a: pytest.fail("must not classify"))
    assert cli.main(argv) == 1
    assert "--purpose" in capsys.readouterr().err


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


# Spec: the product lead, 31 Oct 2026: a job whose checks left something to apply (such as
# check-generated's patch) names the folder in its results that holds it.
def test_the_report_names_what_the_checks_left_to_apply(
    fleet: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / fleet.LOG_NAME).write_text("GATE FAILED: check-generated\n", encoding="utf-8")
    (tmp_path / fleet.CHECK_OUTPUTS_RESULT).mkdir()
    ended = {"id": "j", "state": "failed", "note": "exit 1", "results": str(tmp_path)}

    assert fleet.report("j", ended) == 1
    assert f"Check outputs: {tmp_path / fleet.CHECK_OUTPUTS_RESULT}" in capsys.readouterr().out


# Spec: S8 slice 2 (31 Oct 2026): a gate's lanes are fleet jobs waited for together (since 7 Nov
# 2026 one of the fleet's own sets); each job's summary is read back, a failed lane included, then
# one last line names the lanes that failed and those the set cancelled once one had; the gate
# passes only when every lane passed.
@pytest.mark.parametrize(
    ("failing", "cancelled", "verdict"),
    [
        ((), (), "GATE PASSED at {}: lanes static, server, packaged passed."),
        (("server",), (), "GATE FAILED at {}: lanes server failed."),
        (
            ("static",),
            ("server", "packaged"),
            "GATE FAILED at {}: lanes static failed; lanes server, packaged cancelled.",
        ),
    ],
)
def test_a_fleet_gate_reads_every_lane_and_names_those_that_failed(
    fleet: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    *,
    failing: tuple[str, ...],
    cancelled: tuple[str, ...],
    verdict: str,
) -> None:
    fleet_set = importlib.import_module("gate_runner.fleet_set")

    def lane(job_id: str) -> str:
        return job_id.split("-")[2]

    def wait(_cli: str, job_id: str, _deadline: float) -> dict[str, str]:
        state = "done"
        if lane(job_id) in failing:
            state = "failed"
        elif lane(job_id) in cancelled:
            state = "cancelled"
        return {"id": job_id, "state": state}

    reported: list[str] = []

    def report(job_id: str, _ended: dict[str, str]) -> int:
        reported.append(lane(job_id))
        return 1 if lane(job_id) in failing + cancelled else 0

    def submitted(_cli: str, payload: dict[str, object]) -> object:
        members = tuple(str(job["id"]) for job in payload["job"])  # type: ignore[attr-defined]
        return fleet_set.SubmittedSet("dmw-gate-set", members, replayed=False)

    monkeypatch.setenv("FLEET_OWNER", "t3:sample-thread")
    monkeypatch.setattr(fleet.gta_input, "fleet_input", lambda _revision: {})
    monkeypatch.setattr(fleet_set, "move_gate_ref", lambda _checkout, _revision: None)
    monkeypatch.setattr(fleet_set, "submit_lock", lambda _checkout: tmp_path / "submit.lock")
    monkeypatch.setattr(fleet_set, "submit_set", submitted)
    monkeypatch.setattr(fleet_set.supersede, "cancel_superseded", lambda *_args: [])
    monkeypatch.setattr(fleet, "wait", wait)
    monkeypatch.setattr(fleet, "report", report)
    units = [gate_unit("static"), gate_unit("server"), gate_unit("packaged")]
    deadlines = fleet.Deadlines(run_minutes=60, start_minutes=60)

    code = fleet_set.run_set("fleet", units, Path("/c"), deadlines)

    assert reported == ["static", "server", "packaged"]
    assert code == (1 if failing else 0)
    printed = capsys.readouterr()
    last = (printed.out + printed.err).strip().splitlines()[-1]
    assert last == verdict.format(FICTIONAL_COMMIT[:9])


# Spec: the orchestrator, 31 Oct 2026: the gate decides once, by purpose, whether a failed
# lane cancels the rest: a merge gate does, freeing the fleet; a builder's gate doesn't. Since 7 Nov
# 2026 the fleet's set does it (`fail = "stop-rest"`), not the waiter.
@pytest.mark.parametrize(("purpose", "cancels"), [("merge", True), ("build", False), (None, False)])
def test_only_a_merge_gate_cancels_its_lanes_on_the_first_failure(
    fleet: ModuleType, monkeypatch: pytest.MonkeyPatch, purpose: str | None, *, cancels: bool
) -> None:
    fleet_set = importlib.import_module("gate_runner.fleet_set")
    monkeypatch.setenv("FLEET_OWNER", "t3:sample-thread")
    monkeypatch.setattr(fleet.gta_input, "fleet_input", lambda _revision: {})
    decides = "batch C at e8fc21ae7" if purpose == "merge" else None
    units = [gate_unit("static", purpose=purpose, decides=decides)]
    deadlines = fleet.Deadlines(run_minutes=60, start_minutes=60)

    payload = fleet_set.gate_set(units, Path("/c"), deadlines)

    assert payload["set"]["fail"] == ("stop-rest" if cancels else "continue")


def test_a_fleet_gate_reports_its_hosts_peak_memory_rise(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    memory = importlib.import_module("gate_runner.memory")
    # The host's rise: the start minus the lowest sample, its containers and other work in it.
    readings = [20.0, 17.5, 12.25, 15.0]
    sampled = threading.Event()

    def available_memory_gb() -> float:
        if readings:
            return readings.pop(0)
        sampled.set()  # every reading taken: the sampler has seen the lowest
        return 15.0

    monkeypatch.setattr(memory, "available_memory_gb", available_memory_gb)
    monkeypatch.setattr(memory, "SAMPLE_SECONDS", 0.01)

    with memory.memory_sampled(cgroup=None):
        assert sampled.wait(5)

    assert "7.8 GB peak rise" in capsys.readouterr().out


# Spec: the orchestrator and the fleet owner, 31 Oct 2026 (the kernel OOM-killed a process of
# batch 8's server lane, dmw-gate-server-608338ed-3d7c, at its job cgroup's limit): a fleet gate
# also prints its job cgroup's own peak, which holds only the step's processes, against the limit
# set on it or a parent, with the largest anonymous and shared (tmpfs) memory it sampled.
def test_a_fleet_gate_reports_its_jobs_own_memory_peak_against_its_limit(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    memory = importlib.import_module("gate_runner.memory")
    cgroups = tmp_path / "cgroup"
    job = cgroups / "fleet.slice" / "job-7.scope"
    job.mkdir(parents=True)
    (cgroups / "fleet.slice" / "memory.max").write_text(f"{11 * 2**30}\n", encoding="ascii")
    (job / "memory.max").write_text("max\n", encoding="ascii")
    (job / "memory.current").write_text("0\n", encoding="ascii")
    (job / "memory.peak").write_text(f"{int(6.5 * 2**30)}\n", encoding="ascii")
    stat = f"anon {int(5.25 * 2**30)}\nfile 100\nshmem {int(0.5 * 2**30)}\n"
    (job / "memory.stat").write_text(stat, encoding="ascii")
    self_cgroup = tmp_path / "self-cgroup"
    self_cgroup.write_text("1:name=systemd:/x\n0::/fleet.slice/job-7.scope\n", encoding="ascii")
    monkeypatch.setattr(memory, "CGROUPS", cgroups)
    monkeypatch.setattr(memory, "available_memory_gb", lambda: 10.0)

    assert memory.job_cgroup(cgroups, self_cgroup) == job
    with memory.memory_sampled(cgroup=job):
        pass

    last = capsys.readouterr().out.strip().splitlines()[-1]
    assert "6.5 GB peak of a 11.0 GB limit" in last
    assert "at most 5.2 GB anonymous and 0.5 GB shared (tmpfs)" in last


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
