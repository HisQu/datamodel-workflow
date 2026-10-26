"""`just gate` is the one full run before a push: `just check` on a snapshot of HEAD, then the whole
server suite against a disposable MongoDB and the exchange stack. It must fail when a database or
exchange test is skipped, and it must read every value it needs from the files that declare it."""

from __future__ import annotations

import argparse
import importlib
import io
import os
import re
import socket
import subprocess
import sys
import tarfile
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

if TYPE_CHECKING:
    from types import ModuleType

REPOSITORY: Final = Path(__file__).resolve().parents[3]
SCRIPT: Final = REPOSITORY / "scripts" / "gate.py"
SAMPLE_RUN_ID: Final = "dmw-gate-0000abcd"


@pytest.fixture
def gate(request: pytest.FixtureRequest) -> ModuleType:
    sys.path.insert(0, str(SCRIPT.parent))
    return importlib.import_module(f"gate_runner.{request.param}")


def sample_run() -> object:
    """A fixed gate run for asserting names and labels (the `gate` fixture puts it on the path)."""
    return importlib.import_module("gate_runner.runs").GateRun(SAMPLE_RUN_ID, 1)


class FakeArchive:
    """What `git archive` returns: a tar stream and an exit code."""

    def __init__(self, files: dict[str, str]) -> None:
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode="w") as tar:
            for name, text in files.items():
                data = text.encode()
                info = tarfile.TarInfo(name)
                info.size = len(data)
                tar.addfile(info, io.BytesIO(data))
        buffer.seek(0)
        self.stdout = buffer

    def wait(self) -> int:
        return 0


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


@pytest.mark.parametrize("gate", ["containers"], indirect=True)
def test_the_gate_reads_port_variables_volumes_and_token_from_the_exchange_compose_file(
    gate: ModuleType,
) -> None:
    exchange = gate.Exchange.read((REPOSITORY / "compose.exchange.yml").read_text(encoding="utf-8"))

    assert exchange.qlever_port_variable == "DMW_EXCHANGE_QLEVER_PORT"
    assert exchange.nrese_port_variable == "DMW_EXCHANGE_NRESE_PORT"
    assert exchange.volumes == ("qlever-data", "nrese-data")
    assert exchange.token == "fictional-exchange-token"  # noqa: S105 - the compose file's fictional token


@pytest.mark.parametrize("gate", ["containers"], indirect=True)
def test_a_compose_file_with_a_fixed_or_no_loopback_port_is_refused(gate: ModuleType) -> None:
    for ports in ("", '    ports: ["127.0.0.1:7019:7001"]\n'):
        with pytest.raises(gate.GateError, match="no configurable loopback port for qlever"):
            gate.port_variable(f"services:\n  qlever:\n    image: x\n{ports}", "qlever")


# Spec: gate-parallel brief: unique, readable run IDs name the run's container and project.
@pytest.mark.parametrize("gate", ["runs"], indirect=True)
def test_each_run_has_its_own_id_names_and_labels(gate: ModuleType) -> None:
    first, second = gate.GateRun.new(), gate.GateRun.new()

    assert re.fullmatch(r"dmw-gate-[0-9a-f]{8}", first.run_id)
    assert first.run_id != second.run_id
    assert first.mongo_container == f"{first.run_id}-mongo"
    assert first.exchange_project == f"{first.run_id}-exchange"
    assert first.labels == {
        "dmw.owner": "gate",
        "dmw.gate-run": first.run_id,
        "dmw.gate-started": str(first.started),
    }


# Spec: gate-parallel brief: cleanup removes only resources that carry its own run ID.
@pytest.mark.parametrize("gate", ["runs"], indirect=True)
def test_cleanup_lists_by_its_own_run_label_and_removes_containers_first(
    gate: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[tuple[str, ...]] = []
    listed = {"ps": ["c1"], "volume": ["v1", "v2"], "network": ["n1"]}

    def docker_lines(_docker: str, *argv: str) -> list[str]:
        calls.append(argv)
        return listed[argv[0]] if "--filter" in argv else []

    monkeypatch.setattr(gate, "docker_lines", docker_lines)
    assert gate.remove_run("docker", "dmw-gate-0000abcd") == []

    filters = [argv[argv.index("--filter") + 1] for argv in calls if "--filter" in argv]
    assert filters == ["label=dmw.gate-run=dmw-gate-0000abcd"] * 3
    assert [argv for argv in calls if "--filter" not in argv] == [
        ("rm", "--force", "--volumes", "c1"),
        ("volume", "rm", "v1", "v2"),
        ("network", "rm", "n1"),
    ]


# Spec: gate-parallel brief: gate-clean only sees dmw.gate-run resources and judges them by age.
@pytest.mark.parametrize("gate", ["runs"], indirect=True)
def test_leftover_runs_group_by_run_id_and_ignore_other_labels(
    gate: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    listings = {
        "ps": ["c1\tdmw-gate-00000001\t100", "c2\tsomeone-else\t100"],
        "volume": ["v1\tdmw-gate-00000001\t90", "v2\tdmw-gate-00000002\t5000"],
        "network": [],
    }

    def docker_lines(_docker: str, *argv: str) -> list[str]:
        assert argv[argv.index("--filter") + 1] == "label=dmw.gate-run"
        return listings[argv[0]]

    monkeypatch.setattr(gate, "docker_lines", docker_lines)
    runs = gate.leftover_runs("docker")

    assert [(run.run_id, run.started, run.resources) for run in runs] == [
        ("dmw-gate-00000001", 90, [("container", "c1"), ("volume", "v1")]),
        ("dmw-gate-00000002", 5000, [("volume", "v2")]),
    ]
    assert [run.is_older_than(3600, now=5000) for run in runs] == [True, False]
    assert not gate.LeftoverRun("dmw-gate-00000003").is_older_than(0, now=5000)


# Spec: gate-parallel brief: the gate picks free ports for the exchange stack.
@pytest.mark.parametrize("gate", ["containers"], indirect=True)
def test_free_ports_are_distinct_and_bindable(gate: ModuleType) -> None:
    ports = gate.free_ports(3)

    assert len(set(ports)) == 3
    for port in ports:
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", port))


@pytest.mark.parametrize("gate", ["containers"], indirect=True)
def test_the_override_labels_every_service_volume_and_the_network(gate: ModuleType) -> None:
    gate_run = sample_run()
    exchange = gate.Exchange("Q", "N", ("qlever-data", "nrese-data"), "fictional")
    override = gate.exchange_override(gate_run, exchange)

    labels = '{dmw.owner: "gate", dmw.gate-run: "dmw-gate-0000abcd", dmw.gate-started: "1"}'
    assert override.count(labels) == 5
    for name in ("qlever:", "nrese:", "qlever-data:", "nrese-data:", "default:"):
        assert f"  {name}" in override


# Spec: gate-parallel brief: two gates from the same checkout get their own snapshots.
@pytest.mark.parametrize("gate", ["snapshot"], indirect=True)
def test_a_second_gate_in_one_checkout_claims_the_next_snapshot_slot(
    gate: ModuleType, tmp_path: Path
) -> None:
    with gate.claimed_snapshot(tmp_path) as first, gate.claimed_snapshot(tmp_path) as second:
        assert (first.name, second.name) == ("gate", "gate-2")
    with gate.claimed_snapshot(tmp_path) as again:
        assert again.name == "gate"


@pytest.mark.parametrize("gate", ["snapshot"], indirect=True)
def test_a_new_snapshot_replaces_the_files_and_keeps_the_installed_packages(
    gate: ModuleType, tmp_path: Path
) -> None:
    snapshot, kept = tmp_path / "gate", tmp_path / "kept"
    (snapshot / "server" / ".venv").mkdir(parents=True)
    (snapshot / "server" / ".venv" / "installed").write_text("env", encoding="utf-8")
    (snapshot / "frontend" / "node_modules").mkdir(parents=True)
    (snapshot / "frontend" / "node_modules" / "left-pad").write_text("pkg", encoding="utf-8")
    (snapshot / "server" / "old_module.py").write_text("stale", encoding="utf-8")
    archive = FakeArchive({"server/new_module.py": "fresh", "justfile": "check:"})

    gate.refresh_snapshot(snapshot, kept, archive)

    assert (snapshot / "server" / "new_module.py").read_text(encoding="utf-8") == "fresh"
    assert not (snapshot / "server" / "old_module.py").exists()
    assert (snapshot / "server" / ".venv" / "installed").read_text(encoding="utf-8") == "env"
    assert (snapshot / "frontend" / "node_modules" / "left-pad").is_file()
    assert not kept.exists()


@pytest.mark.parametrize("gate", ["cli"], indirect=True)
def test_the_plan_names_every_stage_and_a_mongo_only_run_leaves_out_the_exchange(
    gate: ModuleType,
) -> None:
    gate_run = sample_run()
    pytest_command = ["uv", "run", "pytest"]

    def steps(*, only_mongo: bool, tests: list[str] | None) -> list[str]:
        arguments = argparse.Namespace(only_mongo=only_mongo, tests=tests)
        exclusions = dict(gate.OPT_IN_EXCLUSIONS)
        if only_mongo:
            exclusions[gate.EXCHANGE_TEST] = "host constraint: no NRESE image"
        result: list[str] = gate.plan(
            arguments,
            "abc1234",
            gate.ROOT / ".local" / "gate-2",
            gate_run,
            "mongo@sha256:x",
            "dmw-nrese:t",
            pytest_command,
            exclusions,
        )
        return result

    full = " | ".join(steps(only_mongo=False, tests=None))
    limited = " | ".join(steps(only_mongo=True, tests=["tests/a.py"]))

    assert "just check" in full
    assert "in .local/gate-2" in full
    assert "dmw-gate-0000abcd-mongo" in full
    assert "project dmw-gate-0000abcd-exchange" in full
    assert "remove exactly what carries dmw-gate-0000abcd" in full
    assert "exchange stack" in full
    assert "just check" not in limited
    assert "exchange stack as project" not in limited
    assert "disposable MongoDB" in limited
    for name, reason in gate.OPT_IN_EXCLUSIONS.items():
        assert f"exclude {name}: {reason}" in full
    assert f"exclude {gate.EXCHANGE_TEST}: host constraint: no NRESE image" in limited


# Spec: finding 1 requires cleanup after readiness failure and preserves both failures.
@pytest.mark.parametrize("gate", ["containers"], indirect=True)
def test_readiness_and_cleanup_errors_are_both_reported(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    removed: list[str] = []
    gate_run = sample_run()
    monkeypatch.setattr(gate, "tool", lambda name: name)

    def start_mongo(*_args: object) -> str:
        assert (tmp_path / ".gate-override.yml").is_file()
        return "127.0.0.1:1"

    def not_ready(*_args: object) -> None:
        message = "MongoDB was not ready"
        raise gate.GateError(message)

    def remove_run(_docker: str, run_id: str) -> list[str]:
        removed.append(run_id)
        return ["compose cleanup failed"]

    monkeypatch.setattr(gate, "start_mongo", start_mongo)
    monkeypatch.setattr(gate, "run", lambda *_args, **_kwargs: "")
    monkeypatch.setattr(gate, "wait_until", not_ready)
    monkeypatch.setattr(gate, "remove_run", remove_run)
    with pytest.raises(gate.GateError) as caught:
        gate.test_against_databases(
            argparse.Namespace(only_mongo=False),
            tmp_path,
            ["pytest"],
            gate.Exchange("Q", "N", (), "fictional"),
            "mongo",
            "nrese",
            gate_run,
        )
    assert "MongoDB was not ready" in str(caught.value)
    assert "compose cleanup failed" in str(caught.value)
    assert removed == [SAMPLE_RUN_ID]


# Spec: gate-speed brief: a MongoDB that stops while starting fails at once, not after the timeout.
@pytest.mark.parametrize("gate", ["containers"], indirect=True)
@pytest.mark.parametrize("running", [True, False])
def test_mongo_readiness_fails_at_once_when_the_container_stopped(
    gate: ModuleType, monkeypatch: pytest.MonkeyPatch, *, running: bool
) -> None:
    def docker(argv: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        if "inspect" in argv:
            return subprocess.CompletedProcess(argv, 0, "true\n" if running else "false\n", "")
        return subprocess.CompletedProcess(argv, 1, "", "MongoServerSelectionError")

    monkeypatch.setattr(gate.subprocess, "run", docker)
    if running:
        assert gate.mongo_ready("docker", "dmw-gate-0000abcd-mongo") is False
    else:
        with pytest.raises(gate.GateError, match="stopped while starting"):
            gate.mongo_ready("docker", "dmw-gate-0000abcd-mongo")


# Spec: docs-pass brief requires snapshot commands to sync their own environments,
# even when UV_NO_SYNC is inherited or supplied explicitly; host commands retain it.
@pytest.mark.filterwarnings("ignore:unclosed file:ResourceWarning")
@pytest.mark.filterwarnings("ignore::pytest.PytestUnraisableExceptionWarning")
@pytest.mark.parametrize("gate", ["common"], indirect=True)
@pytest.mark.parametrize("explicit_env", [False, True])
@pytest.mark.parametrize("in_snapshot", [False, True])
def test_snapshot_commands_allow_uv_sync(
    gate: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    explicit_env: bool,
    in_snapshot: bool,
) -> None:
    monkeypatch.setattr(gate, "ROOT", tmp_path)
    monkeypatch.setenv("UV_NO_SYNC", "1")
    cwd = tmp_path / ".local" / "gate" / "server" if in_snapshot else tmp_path
    cwd.mkdir(parents=True, exist_ok=True)
    environment = dict(os.environ) if explicit_env else None
    result = gate.run(
        [sys.executable, "-c", "import os; print(os.environ.get('UV_NO_SYNC', 'missing'))"],
        cwd,
        environment,
        quiet=True,
    )
    assert result.strip() == ("missing" if in_snapshot else "1")
    assert os.environ["UV_NO_SYNC"] == "1"
    if environment is not None:
        assert environment["UV_NO_SYNC"] == "1"


@pytest.mark.parametrize("gate", ["common"], indirect=True)
def test_every_snapshot_slot_counts_as_a_snapshot(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(gate, "ROOT", tmp_path)
    local = tmp_path / ".local"

    for inside in ("gate", "gate/server", "gate-2/server", "gate-13"):
        assert gate.in_snapshot(local / inside), inside
    for outside in ("", "gate-kept", "gate.lock", "gate-x", "wt/gate"):
        assert not gate.in_snapshot(local / outside), outside
    assert not gate.in_snapshot(tmp_path)


@pytest.mark.parametrize("gate", ["common"], indirect=True)
def test_a_fleet_jobs_snapshot_slots_in_the_host_cache_count_as_snapshots(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(gate, "ROOT", tmp_path / "checkout")
    monkeypatch.setattr(gate, "FLEET_SNAPSHOTS", tmp_path / "cache" / "gate-snapshots")

    assert gate.in_snapshot(tmp_path / "cache" / "gate-snapshots" / "gate-2" / "server")
    assert not gate.in_snapshot(tmp_path / "cache" / "gate-snapshots")
    assert not gate.in_snapshot(tmp_path / "cache" / "uv-cache")
