"""The gate's server tests against its databases: required outcomes come from pytest's own report,
the stacks are cleaned up whatever fails, pytest gets only test inputs, and failed tests rerun
once before the cleanup (BV-5)."""

from __future__ import annotations

import importlib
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


@pytest.fixture(autouse=True)
def _a_free_subnet_without_docker(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("mongo_search.free_subnet", lambda *_args: "10.213.0.0/24")


# Spec: finding 1 requires cleanup after readiness failure and preserves both failures; so does a
# failure before the databases (28 Dec 2026), where a lane holds NRESE's image by a container.
@pytest.mark.parametrize("gate", ["containers"], indirect=True)
@pytest.mark.parametrize("before", [True, False])
def test_readiness_and_cleanup_errors_are_both_reported(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, before: bool
) -> None:
    removed: list[str] = []
    gate_run = sample_run()
    monkeypatch.setattr(gate, "tool", lambda name: name)

    def held() -> None:
        assert not (tmp_path / ".gate-override.yml").exists()  # its subnet is chosen after
        if before:
            message = "no image to hold"
            raise gate.GateError(message)

    def start_disposable(*_args: object) -> str:
        assert not before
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
    monkeypatch.setattr(gate, "docker_lines", lambda *_args, **_kwargs: ["127.0.0.1:1"])
    # The binary's copy (one step, nrese_artefact) runs Docker the same way.
    monkeypatch.setattr(
        importlib.import_module("nrese_artefact"), "docker_lines", lambda *_a, **_k: ["c"]
    )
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
            profile=gate.mongo_search.PROFILES["full-suite"],
            with_exchange=True,
            before=held,
        )
    assert ("no image to hold" if before else "MongoDB was not ready") in str(caught.value)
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

    def docker_lines(*argv: str, env: dict[str, str], **_kw: object) -> list[str]:
        seen.append(dict(env))
        if "port" in argv:
            assert list(argv[-2:]) in (["qlever", "7001"], ["nrese", "8080"])
            return ["127.0.0.1:42221"] if argv[-2] == "qlever" else ["127.0.0.1:42222"]
        return ["fictional-container"] if "create" in argv else []

    def run(_cmd: list[str], _cwd: Path, env: dict[str, str], **_kw: object) -> str:
        seen.append(dict(env))
        return ""

    monkeypatch.setattr(gate, "docker_lines", docker_lines)
    # The binary's copy (one step, nrese_artefact) runs Docker the same way.
    monkeypatch.setattr(importlib.import_module("nrese_artefact"), "docker_lines", lambda *_a: [])
    monkeypatch.setattr(gate, "run", run)

    gate.test_against_databases(
        tmp_path,
        ["pytest"],
        exchange,
        "nrese",
        sample_run(),
        phase_log(),
        rerun=["rerun"],
        profile=gate.mongo_search.PROFILES["full-suite"],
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
        assert seen[-1]["DMW_TEST_NRESE_BINARY"].endswith("nrese-server")
    assert not compose_inputs.keys() & seen[-1].keys()
    assert seen[-1]["COMPOSE_PROJECT_NAME"] == f"{SAMPLE_RUN_ID}-exchange"
    assert seen[-1]["DMW_TEST_MONGO_URL"] == "mongodb://fictional"
    assert seen[-1]["PYTHONUNBUFFERED"] == "1"
    assert str(tmp_path / "scripts") in seen[-1]["PYTHONPATH"].split(os.pathsep)


# Spec: BV-5 (b): the gate's pytest plugin lists each test's observed outcome by its own node ID,
# also when xdist runs it in a worker and decorates a grouped test's ID, a group a conftest adds
# late included, as tests/conftest.py adds library_seed (Sol r1 S1, r2), so the gate can rerun
# the failed ones by ID.
@pytest.mark.parametrize("gate", ["outcomes"], indirect=True)
def test_the_plugin_lists_each_outcome_by_its_own_node_id_under_xdist(
    gate: ModuleType, tmp_path: Path
) -> None:
    (tmp_path / "conftest.py").write_text(
        "import pytest\n"
        "@pytest.hookimpl(tryfirst=True)\n"
        "def pytest_collection_modifyitems(items):\n"
        "    for item in items:\n"
        "        if item.name == 'test_grouped_late_fails':\n"
        "            item.add_marker(pytest.mark.xdist_group('late'))\n",
        encoding="utf-8",
    )
    (tmp_path / "test_fictional.py").write_text(
        "import pytest\n"
        "@pytest.fixture\n"
        "def broken():\n"
        "    raise RuntimeError('a fictional setup error')\n"
        "def test_passes(): pass\n"
        "def test_skips(): pytest.skip('fictional')\n"
        "def test_fails(): assert False\n"
        "def test_errors(broken): pass\n"
        "@pytest.mark.xdist_group('fictional')\n"
        "def test_grouped_fails(): assert False\n"
        "def test_grouped_late_fails(): assert False\n"
        "@pytest.mark.parametrize('n', [1, 2])\n"
        "def test_one_case_fails(n): assert n == 1\n",
        encoding="utf-8",
    )
    command = [sys.executable, "-m", "pytest", "-q", "-p", "gate", "-n", "2", "--dist=loadgroup"]
    result = subprocess.run(  # noqa: S603 - this interpreter's pytest on a fictional test file
        [*command, "test_fictional.py"],
        cwd=tmp_path,
        env={**os.environ, "PYTHONPATH": str(SCRIPT.parent)},
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 1, result.stdout + result.stderr
    assert gate.listed_outcomes(tmp_path) == {
        "test_fictional.py::test_errors": "failed",
        "test_fictional.py::test_fails": "failed",
        "test_fictional.py::test_grouped_fails": "failed",
        "test_fictional.py::test_grouped_late_fails": "failed",
        "test_fictional.py::test_one_case_fails[1]": "passed",
        "test_fictional.py::test_one_case_fails[2]": "failed",
        "test_fictional.py::test_passes": "passed",
        "test_fictional.py::test_skips": "skipped",
    }


# Spec: Sol r2 S1: xdist's `@<group>` comes off every node ID form it can be on (a crashed
# worker's synthetic report too), and an `@` that belongs to the ID stays.
@pytest.mark.parametrize("gate", ["outcomes"], indirect=True)
@pytest.mark.parametrize(
    ("decorated", "own"),
    [
        ("tests/a.py::test_x@library_seed", "tests/a.py::test_x"),
        ("tests/a.py::Case::test_x[1]@shipped_library", "tests/a.py::Case::test_x[1]"),
        ("tests/a.py::test_x[ada@example.org]", "tests/a.py::test_x[ada@example.org]"),
        ("tests/a.py::test_x[ada@example.org]@g", "tests/a.py::test_x[ada@example.org]"),
        ("tests/a.py::test_x[a::b@c]", "tests/a.py::test_x[a::b@c]"),
        ("tests/at@folder/a.py::test_x", "tests/at@folder/a.py::test_x"),
        ("tests/a.py", "tests/a.py"),
    ],
)
def test_xdist_groups_come_off_node_ids_and_nothing_else(
    gate: ModuleType, decorated: str, own: str
) -> None:
    assert gate.own_node_id(decorated) == own


class StoppableTree:
    """A process tree a phase can stop."""

    def __init__(self) -> None:
        self.stopped = False

    def stop(self) -> None:
        self.stopped = True


# Spec: BV-5 (b): failed server tests rerun once, by node ID, without xdist, against the
# databases still up (before the cleanup), and the gate stays failed. Only an observed pass is
# "passed on rerun" (Sol r1 S2); a failing rerun is a failed phase (S3); a database that dies
# during the rerun stops the rerun and makes it show nothing (S4). Past the limit, no rerun.
@pytest.mark.parametrize("gate", ["containers"], indirect=True)
@pytest.mark.parametrize("case", ["classified", "limit", "died"])
def test_failed_server_tests_rerun_once_before_cleanup_and_the_gate_stays_failed(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    listing = tmp_path / "server" / gate.TEST_OUTCOMES
    listing.parent.mkdir()
    failed = [f"tests/a.py::test_{number}" for number in range(21 if case == "limit" else 3)]
    calls: list[str] = []
    watches: list[QuietWatch] = []
    tree = StoppableTree()

    class Watch(QuietWatch):
        def __init__(self, docker: str, gate_run: object) -> None:
            super().__init__(docker, gate_run)
            watches.append(self)

    def remove_run(*_args: object) -> list[str]:
        calls.append("cleanup")
        return []

    def run(cmd: list[str], *_args: object, **kw: object) -> str:
        if cmd[0] == "pytest":
            calls.append("tests")
            listing.write_text("".join(f"failed {nodeid}\n" for nodeid in failed), encoding="utf-8")
        elif cmd[0] == "rerun":
            calls.append("rerun")
            assert cmd == ["rerun", *failed]
            if case == "died":
                kw["phase"].attach(tree)  # type: ignore[attr-defined]
                watches[0].death = "dmw-gate-0000abcd-mongo: oom"
                watches[0].on_death(watches[0].death)
            # test_2 has no outcome: the rerun stopped before it, as `-x` would.
            listing.write_text(f"failed {failed[0]}\npassed {failed[1]}\n", encoding="utf-8")
        else:
            return ""
        message = "pytest failed"
        raise gate.GateError(message)

    monkeypatch.setattr(gate, "tool", lambda name: name)
    monkeypatch.setattr(gate, "wait_until", lambda *_args: None)
    monkeypatch.setattr(gate.mongo_search, "start_disposable", lambda *_args: "mongodb://fictional")
    monkeypatch.setattr(gate, "ContainerWatch", Watch)
    monkeypatch.setattr(gate, "run", run)
    monkeypatch.setattr(gate, "remove_run", remove_run)
    phases = phase_log()
    with pytest.raises(gate.GateError) as caught:
        gate.test_against_databases(
            tmp_path,
            ["pytest"],
            gate.Exchange.read((REPOSITORY / "compose.exchange.yml").read_text(encoding="utf-8")),
            "nrese",
            sample_run(),
            phases,
            rerun=["rerun"],
            profile=gate.mongo_search.PROFILES["full-suite"],
            with_exchange=False,
        )
    verdict = str(caught.value)
    statuses = {phase.name: phase.status for phase in phases.phases}  # type: ignore[attr-defined]
    assert verdict.startswith("pytest failed")
    assert statuses["server-tests"] == "failed"
    if case == "limit":
        assert calls == ["tests", "cleanup"]
        assert "more than 20: one cause, not rerun" in verdict
        return
    assert calls == ["tests", "rerun", "cleanup"]
    assert statuses["server-tests-rerun"] == "failed"
    if case == "died":
        assert tree.stopped
        assert "The databases died during the rerun" in verdict
        assert "passed on rerun" not in verdict
    else:
        assert f"failed again: {failed[0]}" in verdict
        assert f"passed on rerun: {failed[1]}" in verdict
        assert f"not rerun (no outcome): {failed[2]}" in verdict


# Spec: Sol r2 S4: a database that died after the server tests stopped, before the rerun began,
# stops the rerun as it starts, and the rerun shows nothing.
@pytest.mark.parametrize("gate", ["containers"], indirect=True)
def test_a_death_before_the_rerun_stops_it_as_it_starts(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = tmp_path / "server"
    folder.mkdir()
    (folder / gate.TEST_OUTCOMES).write_text("failed tests/a.py::test_0\n", encoding="utf-8")
    watch = QuietWatch("docker", sample_run())
    watch.death = "dmw-gate-0000abcd-mongo: oom"
    tree = StoppableTree()

    def run(_cmd: list[str], *_args: object, **kw: object) -> str:
        kw["phase"].attach(tree)  # type: ignore[attr-defined]
        message = "pytest was stopped"
        raise gate.GateError(message)

    monkeypatch.setattr(gate, "run", run)
    verdict = gate.rerun_failures(tmp_path, ["rerun"], {}, phase_log(), watch)

    assert tree.stopped
    assert "The databases died during the rerun" in verdict
