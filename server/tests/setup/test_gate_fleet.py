"""`just gate` runs as a fleet job: refused before any job when its options can't run, waited
for through coordinator restarts, read back to the gate's own summary line. A job the fleet
holds back is waited for; only an unreachable coordinator sends the gate back to this PC. What
the job is, from its unit and lane: test_gate_plan.py."""

from __future__ import annotations

import importlib
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace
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

    spec = fleet.job(gate_unit("linux"), Path("/checkout"))

    if expected is None:
        assert "owner" not in spec
    else:
        assert spec["owner"] == expected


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
    # A snapshot runs these tests, no git work tree: HEAD is given, origin/v2 is missing.
    monkeypatch.setattr(cli, "head", lambda **_: FICTIONAL_COMMIT)
    monkeypatch.setattr(cli.levels, "resolved", lambda *_args: None)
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
    monkeypatch.setattr(cli.levels, "classified", lambda *_args: no_stage)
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
