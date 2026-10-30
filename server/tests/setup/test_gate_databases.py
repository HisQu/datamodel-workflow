"""The gate's server tests against its databases: required outcomes come from pytest's own report,
the stacks are cleaned up whatever fails, pytest gets only test inputs, and failed tests rerun
once before the cleanup (BV-5)."""

from __future__ import annotations

import os
import subprocess
import sys
from typing import TYPE_CHECKING

import pytest

from tests.setup.gate_support import (
    REPOSITORY,
    SAMPLE_RUN_ID,
    SCRIPT,
    QuietWatch,
    phase_log,
    sample_run,
)

if TYPE_CHECKING:
    from pathlib import Path
    from types import ModuleType


# Spec: finding 2 requires marker/node-ID outcomes, independent of skip reason text.
@pytest.mark.parametrize("outcome", ["skip", "xfail"])
@pytest.mark.parametrize("gate", ["outcomes"], indirect=True)
def test_required_outcomes_use_pytest_reports(
    gate: ModuleType, tmp_path: Path, outcome: str
) -> None:
    test_file = tmp_path / "test_required.py"
    test_file.write_text(
        "import pytest\n"
        "@pytest.mark.mongo_integration\n"
        f"def test_required(): pytest.{outcome}('unrelated wording')\n"
        "def test_optional(): pytest.skip('optional')\n",
        encoding="utf-8",
    )
    report = tmp_path / "outcomes.xml"
    result = subprocess.run(  # noqa: S603
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "-p",
            "gate",
            str(test_file),
            f"--junitxml={report}",
        ],
        cwd=tmp_path,
        env={**os.environ, "PYTHONPATH": str(SCRIPT.parent)},
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    rejected = gate.forbidden_outcomes(report)
    assert len(rejected) == 1
    assert "test_required" in rejected[0]


@pytest.mark.parametrize("gate", ["outcomes"], indirect=True)
def test_missing_outcome_report_fails_closed(gate: ModuleType, tmp_path: Path) -> None:
    with pytest.raises(gate.GateError, match="outcome report"):
        gate.forbidden_outcomes(tmp_path / "missing.xml")


# Spec: finding 1 requires cleanup after readiness failure and preserves both failures.
@pytest.mark.parametrize("gate", ["containers"], indirect=True)
def test_readiness_and_cleanup_errors_are_both_reported(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    removed: list[str] = []
    gate_run = sample_run()
    monkeypatch.setattr(gate, "tool", lambda name: name)

    def start_disposable(*_args: object) -> str:
        assert (tmp_path / ".gate-override.yml").is_file()
        return "mongodb://127.0.0.1:1/?directConnection=true"

    def not_ready(*_args: object) -> None:
        message = "MongoDB was not ready"
        raise gate.GateError(message)

    def remove_run(_docker: str, run_id: str) -> list[str]:
        removed.append(run_id)
        return ["compose cleanup failed"]

    monkeypatch.setattr(gate.mongo_search, "start_disposable", start_disposable)
    monkeypatch.setattr(gate, "run", lambda *_args, **_kwargs: "")
    monkeypatch.setattr(gate, "wait_until", not_ready)
    monkeypatch.setattr(gate, "remove_run", remove_run)
    monkeypatch.setattr(gate, "ContainerWatch", QuietWatch)
    with pytest.raises(gate.GateError) as caught:
        gate.test_against_databases(
            tmp_path,
            ["pytest"],
            gate.Exchange.read((REPOSITORY / "compose.exchange.yml").read_text(encoding="utf-8")),
            "nrese",
            gate_run,
            phase_log(),
            rerun=["rerun"],
            with_exchange=True,
        )
    assert "MongoDB was not ready" in str(caught.value)
    assert "compose cleanup failed" in str(caught.value)
    assert removed == [SAMPLE_RUN_ID]


# Spec: BV-3(a), BV-7(5): pytest gets test URLs from Docker, never Compose interpolation inputs.
@pytest.mark.parametrize("gate", ["containers"], indirect=True)
@pytest.mark.parametrize("with_exchange", [True, False])
def test_pytest_does_not_inherit_compose_interpolation_inputs(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, with_exchange: bool
) -> None:
    exchange = gate.Exchange.read((REPOSITORY / "compose.exchange.yml").read_text(encoding="utf-8"))
    compose_inputs = {
        "DMW_NRESE_IMAGE": "nrese",
        exchange.qlever_port_variable: "41111",
        exchange.nrese_port_variable: "41112",
    }
    for name, value in compose_inputs.items():
        monkeypatch.setenv(name, value)
    seen: list[dict[str, str]] = []
    monkeypatch.setattr(gate, "tool", lambda name: name)
    monkeypatch.setattr(gate, "wait_until", lambda *_args: None)
    monkeypatch.setattr(gate.mongo_search, "start_disposable", lambda *_args: "mongodb://fictional")
    monkeypatch.setattr(gate, "remove_run", lambda *_args: [])
    monkeypatch.setattr(gate, "ContainerWatch", QuietWatch)

    def run(cmd: list[str], _cwd: Path, env: dict[str, str], **_kw: object) -> str:
        seen.append(dict(env))
        if "port" in cmd:
            assert cmd[-2:] in (["qlever", "7001"], ["nrese", "8080"])
            return "127.0.0.1:42221\n" if cmd[-2] == "qlever" else "127.0.0.1:42222\n"
        return ""

    monkeypatch.setattr(gate, "run", run)

    gate.test_against_databases(
        tmp_path,
        ["pytest"],
        exchange,
        "nrese",
        sample_run(),
        phase_log(),
        rerun=["rerun"],
        with_exchange=with_exchange,
    )

    if with_exchange:
        assert seen[0]["DMW_NRESE_IMAGE"] == "nrese"
        assert exchange.qlever_port_variable not in seen[0]
        assert exchange.nrese_port_variable not in seen[0]
        assert seen[-1]["DMW_TEST_QLEVER_URL"] == "http://127.0.0.1:42221"
        assert seen[-1]["DMW_TEST_QLEVER_TOKEN"] == exchange.token
        assert seen[-1]["DMW_TEST_NRESE_URL"] == "http://127.0.0.1:42222/dataset/data"
        assert seen[-1]["DMW_TEST_EXCHANGE_RESTART"] == "1"
    assert not compose_inputs.keys() & seen[-1].keys()
    assert seen[-1]["COMPOSE_PROJECT_NAME"] == f"{SAMPLE_RUN_ID}-exchange"
    assert seen[-1]["DMW_TEST_MONGO_URL"] == "mongodb://fictional"
    assert seen[-1]["PYTHONUNBUFFERED"] == "1"
    assert str(tmp_path / "scripts") in seen[-1]["PYTHONPATH"].split(os.pathsep)


# Spec: BV-5 (b): the gate's pytest plugin lists exactly the tests that failed or errored, also
# when xdist runs them in workers, so the gate can rerun them by node ID.
@pytest.mark.parametrize("gate", ["outcomes"], indirect=True)
def test_the_plugin_lists_the_failed_and_errored_tests_under_xdist(
    gate: ModuleType, tmp_path: Path
) -> None:
    (tmp_path / "test_fictional.py").write_text(
        "import pytest\n"
        "@pytest.fixture\n"
        "def broken():\n"
        "    raise RuntimeError('a fictional setup error')\n"
        "def test_passes(): pass\n"
        "def test_fails(): assert False\n"
        "def test_errors(broken): pass\n"
        "@pytest.mark.parametrize('n', [1, 2])\n"
        "def test_one_case_fails(n): assert n == 1\n",
        encoding="utf-8",
    )
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "gate", "-n", "2", "test_fictional.py"],
        cwd=tmp_path,
        env={**os.environ, "PYTHONPATH": str(SCRIPT.parent)},
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 1, result.stdout + result.stderr
    assert gate.failed_tests(tmp_path) == [
        "test_fictional.py::test_errors",
        "test_fictional.py::test_fails",
        "test_fictional.py::test_one_case_fails[2]",
    ]


# Spec: BV-5 (b): failed server tests rerun once, by node ID, without xdist, against the
# databases still up (before the cleanup); each is named failed again or passed on rerun, and
# the gate stays failed. Past the rerun limit nothing reruns.
@pytest.mark.parametrize("gate", ["containers"], indirect=True)
@pytest.mark.parametrize("failures", [2, 21])
def test_failed_server_tests_rerun_once_before_cleanup_and_the_gate_stays_failed(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, failures: int
) -> None:
    listing = tmp_path / "server" / gate.FAILED_TESTS
    listing.parent.mkdir()
    failed = [f"tests/a.py::test_{number}" for number in range(failures)]
    calls: list[str] = []
    monkeypatch.setattr(gate, "tool", lambda name: name)
    monkeypatch.setattr(gate, "wait_until", lambda *_args: None)
    monkeypatch.setattr(gate.mongo_search, "start_disposable", lambda *_args: "mongodb://fictional")
    monkeypatch.setattr(gate, "ContainerWatch", QuietWatch)

    def remove_run(*_args: object) -> list[str]:
        calls.append("cleanup")
        return []

    def run(cmd: list[str], *_args: object, **_kw: object) -> str:
        if cmd[0] == "pytest":
            calls.append("tests")
            listing.write_text("".join(f"{nodeid}\n" for nodeid in failed), encoding="utf-8")
        elif cmd[0] == "rerun":
            calls.append("rerun")
            assert cmd == ["rerun", *failed]
            listing.write_text(f"{failed[0]}\n", encoding="utf-8")
        else:
            return ""
        message = "pytest failed"
        raise gate.GateError(message)

    monkeypatch.setattr(gate, "run", run)
    monkeypatch.setattr(gate, "remove_run", remove_run)
    with pytest.raises(gate.GateError) as caught:
        gate.test_against_databases(
            tmp_path,
            ["pytest"],
            gate.Exchange.read((REPOSITORY / "compose.exchange.yml").read_text(encoding="utf-8")),
            "nrese",
            sample_run(),
            phase_log(),
            rerun=["rerun"],
            with_exchange=False,
        )
    verdict = str(caught.value)
    assert verdict.startswith("pytest failed")
    if failures > gate.RERUN_LIMIT:
        assert calls == ["tests", "cleanup"]
        assert "not rerun" in verdict
    else:
        assert calls == ["tests", "rerun", "cleanup"]
        assert f"failed again: {failed[0]}" in verdict
        assert f"passed on rerun: {failed[1]}" in verdict
