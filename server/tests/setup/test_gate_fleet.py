"""`just gate` runs as a fleet job: one job per target, built from code, waited for through
coordinator restarts, read back to the gate's own summary line. A job the fleet holds back is
waited for; only an unreachable coordinator sends the gate back to this PC."""

from __future__ import annotations

import importlib
import shutil
import subprocess
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from tests.setup.worktree_support import commit, git

if TYPE_CHECKING:
    import argparse
    from types import ModuleType

SCRIPTS: Final = Path(__file__).resolve().parents[3] / "scripts"
COMMIT: Final = "0123456789abcdef0123456789abcdef01234567"
# The fleet's owner set DMW's band: at or below 550, after OWL-RS's work (26 Oct 2026).
DMW_PRIORITY_CEILING: Final = 550


@pytest.fixture
def fleet(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    monkeypatch.syspath_prepend(str(SCRIPTS))
    return importlib.import_module("gate_runner.fleet")


def completed(code: int, stdout: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess([], code, stdout, "")


# Spec: PI-5 gates the merge tree without refs; current tips stay HEAD, conflicts and stale
# --purpose merge tips refuse before submission.
@pytest.mark.parametrize("state", ["behind", "conflict", "contains", "stale-merge"])
def test_fleet_input_contains_current_integration(
    fleet: ModuleType, shared: Path, monkeypatch: pytest.MonkeyPatch, state: str
) -> None:
    cli = importlib.import_module("gate_runner.cli")
    base = git(shared, "rev-parse", "HEAD").strip()
    commit(shared, "notes.txt", "integration fix\n")
    integration = git(shared, "rev-parse", "HEAD").strip()
    git(shared, "update-ref", "refs/remotes/origin/v2", integration)
    git(shared, "checkout", "-q", "-b", "builder", integration if state == "contains" else base)
    commit(shared, "notes.txt" if state == "conflict" else "builder.txt", "builder change\n")
    tip = git(shared, "rev-parse", "HEAD").strip()
    refs = git(shared, "show-ref")
    monkeypatch.setattr(cli, "ROOT", shared)
    monkeypatch.setattr(cli, "head", lambda **_: tip)
    monkeypatch.setattr(fleet, "fleet_cli", lambda: "fleet")
    inputs: list[str] = []

    def job(_target: str, rev: str, *_args: object, **_kwargs: object) -> dict[str, object]:
        inputs.append(rev)
        return {}

    monkeypatch.setattr(fleet, "job", job)
    purpose = "merge" if state == "stale-merge" else "build"
    arguments = cli.parser().parse_args(["--dry-run", "--purpose", purpose])
    if state in {"conflict", "stale-merge"}:
        with pytest.raises(
            cli.GateError, match="notes.txt" if state == "conflict" else "merge origin/v2 first"
        ):
            cli.fleet_gate(arguments)
        assert inputs == []
    else:
        assert cli.fleet_gate(arguments) == 0
        (gated,) = inputs
        if state == "contains":
            assert gated == tip
        else:
            assert git(shared, "show", "-s", "--format=%P", gated).split() == [tip, integration]
            merged_tree = git(shared, "merge-tree", "--write-tree", "origin/v2", tip).strip()
            assert git(shared, "rev-parse", f"{gated}^{{tree}}").strip() == merged_tree
            assert git(shared, "show", f"{gated}:notes.txt") == "integration fix\n"
    assert git(shared, "rev-parse", "HEAD").strip() == tip
    assert git(shared, "show-ref") == refs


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

    spec = fleet.job("linux", COMMIT, Path("/checkout"), [], None)

    if expected is None:
        assert "owner" not in spec
    else:
        assert spec["owner"] == expected


# Spec: BV-7 Purpose/D3: purpose selects each full target's kind and priority reason;
# the job's requested priority stays 540 (the fleet owns effective priority).
@pytest.mark.parametrize(
    ("target", "purpose", "kind"),
    [
        ("this-pc", "build", "dmw.gate-local"),
        ("this-pc", "merge", "dmw.gate-local-merge"),
        ("linux-full", "build", "dmw.gate-full"),
        ("linux-full", "merge", "dmw.gate-full-merge"),
        ("linux", None, "dmw.gate"),
        ("docker-pytest", None, "dmw.gate"),
    ],
)
def test_each_target_is_a_dmw_job_that_runs_the_gate_on_the_committed_head(
    fleet: ModuleType, target: str, purpose: str | None, kind: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FLEET_OWNER", "t3:sample-thread")
    gta = {"name": "gta", "source": {"git": "C:/mirror", "rev": "a" * 40}}
    monkeypatch.setattr(fleet.gta_input, "fleet_input", lambda: gta)
    spec = fleet.job(
        target,
        COMMIT,
        Path("C:/checkout"),
        ["--only-mongo"],
        None,
        purpose=purpose,
        decides="batch C at e8fc21ae7",
    )
    step = spec["steps"][0]

    assert spec["kind"] == kind
    assert (spec["group"], spec["owner"]) == ("dmw", "t3:sample-thread")
    assert spec["priority"] <= DMW_PRIORITY_CEILING
    assert spec["priority"] == 540
    assert spec["priority_reason"] == (
        "batch C at e8fc21ae7" if purpose == "merge" else fleet.PRIORITY_REASON
    )
    # The job runs in its first git input; a host that can't read GTA gets the pinned one too.
    ships_gta = fleet.TARGETS[target].ships_gta
    checkout = {"name": "checkout", "source": {"git": "C:/checkout", "rev": COMMIT}}
    assert spec["inputs"] == ([checkout, gta] if ships_gta else [checkout])
    assert ("--gta-from-fleet-input" in step) == ships_gta
    assert spec["id"].startswith(f"dmw-gate-{target}-{COMMIT[:8]}-")
    gate_argv = step[step.index("scripts/gate.py") :]
    assert gate_argv[1:3] == ["--local", "--fleet-job"]
    assert "--only-mongo" in gate_argv
    # Without --workers, the gate uses as many workers as the job asks cores.
    assert gate_argv[-2:] == ["--workers", str(spec["requires"]["cores"])]
    # The kind owns roles and capabilities; a job only adds to them.
    assert "roles" not in spec["requires"]


def test_the_linux_targets_load_the_fleet_toolchain_and_the_full_one_needs_docker_and_chromium(
    fleet: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(fleet.gta_input, "fleet_input", dict)
    full = fleet.job("linux-full", COMMIT, Path("/c"), [], None, purpose="build")
    static = fleet.job("linux", COMMIT, Path("/c"), [], 3)

    for spec in (full, static):
        assert spec["steps"][0][:2] == ["sh", "-c"]
        assert "install-toolchain.sh env" in spec["steps"][0][2]
        assert spec["requires"]["os"] == "linux"
    # Spec: every full gate runs the browser check, so it needs the host's chromium-deps.
    assert full["requires"] == {
        "os": "linux",
        "has": ["docker", "chromium-deps"],
        "cores": 8,
        "ram_gb": 11,
    }
    assert (full["est_min"], full["stall_after_min"]) == (15, 30)
    assert "has" not in static["requires"]
    assert "--static-only" in static["steps"][0]
    assert static["prefer"] == ["khaleesi-wsl", "gamergrill"]
    assert static["steps"][0][-2:] == ["--workers", "3"]


def test_focused_pytest_is_a_docker_job_for_the_named_tests_without_the_exchange_stack(
    fleet: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(fleet.gta_input, "fleet_input", dict)
    spec = fleet.job("docker-pytest", COMMIT, Path("/c"), ["--tests", "tests/api/a.py"], None)
    step = spec["steps"][0]

    assert spec["kind"] == "dmw.gate"
    assert spec["requires"] == {"has": ["docker"], "os": "linux", "cores": 4, "ram_gb": 6}
    assert "--only-mongo" in step
    assert step[step.index("--tests") :][:2] == ["--tests", "tests/api/a.py"]
    assert "--static-only" not in step


def test_a_focused_target_without_named_tests_is_refused_before_any_job(
    fleet: ModuleType,
) -> None:
    cli = importlib.import_module("gate_runner.cli")

    with pytest.raises(fleet.GateError, match="--tests"):
        cli.fleet_gate(cli.parser().parse_args(["--on", "docker-pytest"]))


@pytest.mark.usefixtures("fleet")
@pytest.mark.parametrize(
    ("argv", "option"),
    [
        (["--on", "docker-pytest", "--tests", "tests/api"], "only_mongo"),
        (["--on", "linux"], "static_only"),
    ],
)
def test_a_gate_that_runs_here_instead_keeps_its_targets_options(
    monkeypatch: pytest.MonkeyPatch, argv: list[str], option: str
) -> None:
    cli = importlib.import_module("gate_runner.cli")
    ran: list[argparse.Namespace] = []

    def local_gate(arguments: argparse.Namespace) -> int:
        ran.append(arguments)
        return 0

    monkeypatch.setattr(cli, "fleet_gate", lambda _arguments: None)
    monkeypatch.setattr(cli, "local_gate", local_gate)

    assert cli.main(argv) == 0
    assert getattr(ran[0], option)
    assert ran[0].tests == (argv[3:] or None)


@pytest.mark.usefixtures("fleet")
@pytest.mark.parametrize(
    "argv",
    [
        ["--on", "linux", "--tests", "tests/api"],
        ["--local", "--static-only", "--tests", "tests/api"],
    ],
)
def test_a_database_free_gate_refuses_named_tests_and_names_the_target_that_runs_them(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], argv: list[str]
) -> None:
    cli = importlib.import_module("gate_runner.cli")
    started: list[str] = []
    monkeypatch.setattr(cli, "fleet_gate", lambda _arguments: started.append("fleet job"))
    monkeypatch.setattr(cli, "local_gate", lambda _arguments: started.append("local gate"))

    assert cli.main(argv) == 1

    # Refused before a job is queued or a snapshot claimed: nothing silently dropped.
    assert started == []
    error = capsys.readouterr().err
    assert "GATE FAILED: --tests" in error
    assert "--on docker-pytest --tests" in error


# Spec: BV-7 Purpose: full targets require purpose and merge decisions before fleet access;
# static/focused targets, --plan and --local take neither purpose nor decisions.
@pytest.mark.usefixtures("fleet")
@pytest.mark.parametrize(
    "argv",
    [
        ["--on", target, *options]
        for target in ("this-pc", "linux-full")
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
    monkeypatch.setattr(cli, "local_gate", lambda _: pytest.fail("must not run locally"))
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
