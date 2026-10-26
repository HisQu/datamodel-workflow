"""`just gate` runs as a fleet job: one job per target, built from code, waited for through
coordinator restarts, read back to the gate's own summary line. A job the fleet holds back is
waited for; only an unreachable coordinator sends the gate back to this PC."""

from __future__ import annotations

import importlib
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

if TYPE_CHECKING:
    from types import ModuleType

SCRIPTS: Final = Path(__file__).resolve().parents[3] / "scripts"
COMMIT: Final = "0123456789abcdef0123456789abcdef01234567"
# The fleet's owner set DMW's band: at or below 550, after OWL-RS's work (26 Oct 2026).
DMW_PRIORITY_CEILING: Final = 550


@pytest.fixture
def fleet() -> ModuleType:
    sys.path.insert(0, str(SCRIPTS))
    return importlib.import_module("gate_runner.fleet")


def completed(code: int, stdout: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess([], code, stdout, "")


@pytest.mark.parametrize("target", ["this-pc", "docker-host", "linux"])
def test_each_target_is_a_dmw_job_that_runs_the_gate_on_the_committed_head(
    fleet: ModuleType, target: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FLEET_OWNER", "t3:sample-thread")
    spec = fleet.job(target, COMMIT, Path("C:/checkout"), ["--only-mongo"])
    step = spec["steps"][0]

    assert spec["kind"] == fleet.TARGETS[target].kind
    assert (spec["group"], spec["owner"]) == ("dmw", "t3:sample-thread")
    assert spec["priority"] <= DMW_PRIORITY_CEILING
    assert spec["priority_reason"]
    assert spec["inputs"] == [{"name": "checkout", "source": {"git": "C:/checkout", "rev": COMMIT}}]
    assert spec["id"].startswith(f"dmw-gate-{target}-{COMMIT[:8]}-")
    gate_argv = step[step.index("scripts/gate.py") :]
    assert gate_argv[1:3] == ["--local", "--fleet-job"]
    assert "--only-mongo" in gate_argv
    # Without --workers, the gate uses as many workers as the job asks cores.
    assert gate_argv[-2:] == ["--workers", str(spec["requires"]["cores"])]
    # The kind owns roles and capabilities; a job only adds to them.
    assert "roles" not in spec["requires"]


def test_the_linux_targets_load_the_fleet_toolchain_and_the_full_one_needs_docker(
    fleet: ModuleType,
) -> None:
    full = fleet.job("docker-host", COMMIT, Path("/c"), [])
    static = fleet.job("linux", COMMIT, Path("/c"), ["--workers", "3"])

    for spec in (full, static):
        assert spec["steps"][0][:2] == ["sh", "-c"]
        assert "install-toolchain.sh env" in spec["steps"][0][2]
        assert spec["requires"]["os"] == "linux"
    assert full["requires"]["has"] == ["docker"]
    assert "--exchange-if-built" in full["steps"][0]
    assert "has" not in static["requires"]
    assert "--static-only" in static["steps"][0]
    assert static["prefer"] == ["khaleesi-wsl", "gamergrill"]
    assert static["steps"][0][-2:] == ["--workers", "3"]


def test_an_unreachable_coordinator_is_told_apart_from_a_failing_cli(
    fleet: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    answers = iter([completed(fleet.COORDINATOR_UNREACHABLE), completed(0, "[]"), completed(1)])
    monkeypatch.setattr(fleet.subprocess, "run", lambda *_args, **_kwargs: next(answers))

    assert not fleet.coordinator_reachable("fleet")
    assert fleet.coordinator_reachable("fleet")
    with pytest.raises(fleet.GateError, match="fleet list"):
        fleet.coordinator_reachable("fleet")


def test_waiting_survives_a_coordinator_restart_and_a_slow_queue(
    fleet: ModuleType, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def fake_run(argv: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        verb = argv[1]
        calls.append(verb)
        if verb == "why":
            return completed(0, "waits: kraris-gptler admits new work above its RAM floor")
        if calls.count("wait") == 1:
            raise subprocess.TimeoutExpired(argv, 1)
        if calls.count("wait") == 2:  # the second wait meets a restart
            return completed(fleet.COORDINATOR_UNREACHABLE)
        return completed(0, '{"id": "j", "state": "done", "note": "", "results": "R"}')

    calls: list[str] = []
    monkeypatch.setattr(fleet.subprocess, "run", fake_run)
    monkeypatch.setattr(fleet, "RETRY_SECONDS", 0)

    ended = fleet.wait("fleet", "j", fleet.time.monotonic() + 60)

    assert ended["state"] == "done"
    assert calls == ["wait", "why", "wait", "wait"]
    assert "RAM floor" in capsys.readouterr().out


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
