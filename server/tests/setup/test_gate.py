"""`just gate` is the one full run before a push: `just check` on a snapshot of HEAD, then the whole
server suite against a disposable MongoDB and the exchange stack. It must fail when a database or
exchange test is skipped, and it must read every value it needs from the files that declare it."""

from __future__ import annotations

import argparse
import importlib
import io
import os
import re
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
    return importlib.import_module(f"gate_runner.{request.param}")


def sample_run() -> object:
    """A fixed gate run for asserting names and labels (the `gate` fixture puts it on the path)."""
    return importlib.import_module("gate_runner.runs").GateRun(SAMPLE_RUN_ID, 1)


def phase_log() -> object:
    phases = importlib.import_module("gate_runner.phases")
    return phases.PhaseLog(SAMPLE_RUN_ID, "0000abc", phases.Scope.FULL)


class QuietWatch:
    """A container watch that starts no `docker events` and sees no death."""

    def __init__(self, _docker: str, _gate_run: object) -> None:
        self.death: str | None = None
        self.on_death = lambda _why: None

    def start(self) -> None:
        pass

    def observe_server(self, _root: Path) -> None:
        pass

    def stop(self) -> None:
        pass

    def summary(self) -> dict[str, object]:
        return {}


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


# Spec: BV-7(5) reads container ports from Compose, alongside its host-port variables.
@pytest.mark.parametrize("gate", ["containers"], indirect=True)
def test_the_gate_reads_port_variables_volumes_and_token_from_the_exchange_compose_file(
    gate: ModuleType,
) -> None:
    exchange = gate.Exchange.read((REPOSITORY / "compose.exchange.yml").read_text(encoding="utf-8"))

    assert exchange.qlever_port_variable == "DMW_EXCHANGE_QLEVER_PORT"
    assert exchange.nrese_port_variable == "DMW_EXCHANGE_NRESE_PORT"
    assert (exchange.qlever_port, exchange.nrese_port) == ("7001", "8080")
    assert exchange.volumes == ("qlever-data", "nrese-data")
    assert exchange.token == "fictional-exchange-token"  # noqa: S105 - the compose file's fictional token


@pytest.mark.parametrize("gate", ["containers"], indirect=True)
def test_a_compose_file_with_a_fixed_or_no_loopback_port_is_refused(gate: ModuleType) -> None:
    for ports in ("", '    ports: ["127.0.0.1:7019:7001"]\n'):
        with pytest.raises(gate.GateError, match="no configurable loopback port for qlever"):
            gate.port_variable(f"services:\n  qlever:\n    image: x\n{ports}", "qlever")


# Spec: BV-7(2): capture fleet ownership once; standalone runs have no fleet label.
@pytest.mark.parametrize("fleet_job", [None, "", "fictional-job"])
@pytest.mark.parametrize("gate", ["runs"], indirect=True)
def test_each_run_has_its_own_id_names_and_labels(
    gate: ModuleType, monkeypatch: pytest.MonkeyPatch, fleet_job: str | None
) -> None:
    monkeypatch.delenv("FLEET_JOB", raising=False)
    if fleet_job is not None:
        monkeypatch.setenv("FLEET_JOB", fleet_job)
    first, second = gate.GateRun.new(), gate.GateRun.new()
    monkeypatch.setenv("FLEET_JOB", "later-job")

    assert re.fullmatch(r"dmw-gate-[0-9a-f]{8}", first.run_id)
    assert first.run_id != second.run_id
    assert first.search_stack.mongo == f"{first.run_id}-mongo"
    assert first.exchange_project == f"{first.run_id}-exchange"
    assert first.labels == {
        "dmw.owner": "gate",
        "dmw.gate-run": first.run_id,
        "dmw.gate-started": str(first.started),
        **({"fleet.job": fleet_job} if fleet_job else {}),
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


# Spec: BV-7(2,4,5): label all resources, cap logs, replace host ports with Docker allocation.
@pytest.mark.parametrize("gate", ["containers"], indirect=True)
def test_the_override_labels_every_service_volume_and_the_network(
    gate: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FLEET_JOB", "fictional-job")
    gate_run = importlib.import_module("gate_runner.runs").GateRun.new()
    exchange = gate.Exchange.read((REPOSITORY / "compose.exchange.yml").read_text(encoding="utf-8"))
    override = gate.exchange_override(gate_run, exchange)

    labels = (
        f'{{dmw.owner: "gate", dmw.gate-run: "{gate_run.run_id}", '
        f'dmw.gate-started: "{gate_run.started}", fleet.job: "fictional-job"}}'
    )
    assert override.count(labels) == 5
    for name in ("qlever:", "nrese:", "qlever-data:", "nrese-data:", "default:"):
        assert f"  {name}" in override
    for service, port in (("qlever", "7001"), ("nrese", "8080")):
        block = re.search(rf"^  {service}:\n((?:    .*\n)+)", override, re.MULTILINE)
        assert block is not None
        assert "logging: {driver: local}" in block[1]
        assert f'ports: !override ["127.0.0.1::{port}"]' in block[1]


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
    (snapshot / "frontend" / "node_modules" / ".vitest-cache").mkdir()
    (snapshot / "server" / "old_module.py").write_text("stale", encoding="utf-8")
    archive = FakeArchive({"server/new_module.py": "fresh", "justfile": "check:"})

    gate.refresh_snapshot(snapshot, kept, archive)

    assert (snapshot / "server" / "new_module.py").read_text(encoding="utf-8") == "fresh"
    assert not (snapshot / "server" / "old_module.py").exists()
    assert (snapshot / "server" / ".venv" / "installed").read_text(encoding="utf-8") == "env"
    assert (snapshot / "frontend" / "node_modules" / "left-pad").is_file()
    assert not (snapshot / "frontend" / "node_modules" / ".vitest-cache").exists()
    assert not kept.exists()


@pytest.mark.parametrize("gate", ["local_run"], indirect=True)
def test_the_plan_names_every_stage_and_a_mongo_only_run_leaves_out_the_exchange(
    gate: ModuleType,
) -> None:
    gate_run = sample_run()
    pytest_command = ["uv", "run", "pytest"]

    def steps(*, only_mongo: bool, tests: list[str] | None, build_nrese: bool = False) -> list[str]:
        arguments = argparse.Namespace(only_mongo=only_mongo, tests=tests)
        exclusions = dict(gate.OPT_IN_EXCLUSIONS)
        if only_mongo:
            exclusions[gate.EXCHANGE_TEST] = "--only-mongo leaves the exchange stack out"
        result: list[str] = gate.plan(
            arguments,
            gate_run,
            "mongo@sha256:x",
            "mongodb/mongodb-community-search@sha256:y",
            "dmw-nrese:t",
            pytest_command,
            exclusions,
            with_exchange=not only_mongo,
            build_nrese=build_nrese,
        )
        return result

    full = " | ".join(steps(only_mongo=False, tests=None))
    limited = " | ".join(steps(only_mongo=True, tests=["tests/a.py"]))
    # Spec: BV-7 step 3, a host without the pinned NRESE builds it in the gate, before the stack.
    cold = steps(only_mongo=False, tests=None, build_nrese=True)
    building = next(step for step in cold if step.startswith(f"just {gate.NRESE_BUILD_RECIPE}"))

    assert f"just {gate.CHECK_RECIPE}" in full
    # Spec: BV-4 puts visible-ids before static checks and the database stack.
    assert full.index(gate.VISIBLE_IDS_RECIPE) < full.index(gate.CHECK_RECIPE)
    assert full.index(gate.CHECK_RECIPE) < full.index("disposable MongoDB mongo@sha256:x")
    assert "dmw-gate-0000abcd-mongo" in full
    assert "mongot mongodb/mongodb-community-search@sha256:y as dmw-gate-0000abcd-mongot" in full
    assert "project dmw-gate-0000abcd-exchange" in full
    assert "remove exactly what carries dmw-gate-0000abcd" in full
    assert "exchange stack" in full
    assert f"just {gate.CHECK_RECIPE}" not in limited
    assert gate.VISIBLE_IDS_RECIPE not in limited
    assert "exchange stack as project" not in limited
    assert "disposable MongoDB" in limited
    for name, reason in gate.OPT_IN_EXCLUSIONS.items():
        assert f"exclude {name}: {reason}" in full
    assert f"exclude {gate.EXCHANGE_TEST}: --only-mongo leaves the exchange stack out" in limited
    assert "dmw-nrese:t" in building
    assert cold.index(building) < next(i for i, step in enumerate(cold) if "exchange stack" in step)
    assert gate.NRESE_BUILD_RECIPE not in full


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


# Spec: BV-3(c): the full gate omits the server-test leaf already running beside it.
@pytest.mark.parametrize("gate", ["static_checks"], indirect=True)
def test_full_gate_static_branch_omits_server_tests(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(gate, "check_recipes", lambda _root: ["check-server-tests", "check-web"])
    seen: list[list[str]] = []
    monkeypatch.setattr(gate, "tool", lambda name: name)
    monkeypatch.setattr(gate, "run", lambda cmd, *_args, **_kw: seen.append(cmd))
    with gate.static_checks_beside(tmp_path, phase_log()):
        pass
    assert seen == [["just", "check-web"]]


# Spec: BV-3(c): static-only runs the justfile's server-test leaf with its pytest worker budget.
@pytest.mark.parametrize("gate", ["local_run"], indirect=True)
@pytest.mark.parametrize("workers", [None, 2])
def test_static_only_keeps_server_tests_and_supplies_workers(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, workers: int | None
) -> None:
    checks = importlib.import_module("gate_runner.static_checks")
    recipes = checks.check_recipes(REPOSITORY)
    assert "check-server-tests" in recipes
    monkeypatch.setattr(checks, "check_recipes", lambda _root: recipes)
    monkeypatch.setattr(gate, "head", lambda **_kw: "0000abc")
    monkeypatch.setattr(gate, "default_workers", lambda: 1)
    monkeypatch.setattr(
        gate, "run_in_snapshot", lambda *args, **_kw: args[6](tmp_path, phase_log()) or 0
    )
    seen: dict[str, dict[str, str] | None] = {}
    monkeypatch.setattr(checks, "run", lambda cmd, _cwd, env, **_kw: seen.update({cmd[-1]: env}))
    monkeypatch.delenv("CHECK_WORKERS", raising=False)
    arguments = importlib.import_module("gate_runner.cli").parser().parse_args(["--static-only"])
    arguments.workers = workers
    assert gate.gate(arguments, tmp_path, tmp_path, sample_run()) == 0
    environment = seen["check-server-tests"]
    assert environment is not None
    assert environment["CHECK_WORKERS"] == str(workers or 1)


# Spec: docs-pass brief: the snapshot syncs its own environments even when the host sets
# UV_NO_SYNC; the gate runs uv only in the snapshot, so it drops the flag for its whole run.
@pytest.mark.parametrize("gate", ["local_run"], indirect=True)
def test_the_gate_runs_without_the_hosts_no_sync_flag(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[str | None] = []
    monkeypatch.setenv("UV_NO_SYNC", "1")
    monkeypatch.setattr(gate, "ROOT", tmp_path)

    def gate_body(*_args: object) -> int:
        seen.append(os.environ.get("UV_NO_SYNC"))
        return 0

    monkeypatch.setattr(gate, "gate", gate_body)

    assert gate.local_gate(argparse.Namespace(fleet_job=False, gta_from_fleet_input=False)) == 0
    assert seen == [None]
