"""`just gate` is the one full run before a push, on a snapshot of HEAD: its runs' own names and
labels, the exchange stack's override, the snapshot slots, the plan and the static branch. It reads
every value it needs from the files that declare it. Its server tests against the databases:
test_gate_databases.py."""

from __future__ import annotations

import importlib
import io
import os
import re
import sys
import tarfile
import threading
from typing import TYPE_CHECKING

import pytest

from tests.setup.gate_support import (
    REPOSITORY,
    QuietWatch,
    gate_unit,
    phase_log,
    sample_run,
)
from tests.setup.worktree_support import commit, git

if TYPE_CHECKING:
    from pathlib import Path
    from types import ModuleType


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


# Spec: F2's full gate plan runs check-tray only when its unit names it and explains its skip.
@pytest.mark.parametrize("gate", ["local_run"], indirect=True)
@pytest.mark.parametrize("selected", [True, False])
def test_full_gate_plans_the_scoped_tray_stage(
    gate: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str], *, selected: bool
) -> None:
    stages = {"static-checks", "server-tests", "check-visible-ids", *(["check-tray"] * selected)}
    unit = gate_unit(stages=stages)
    body = lambda *_: None  # noqa: E731 - a dry run starts no body
    assert (
        gate.run_in_snapshot(
            unit, tmp_path, tmp_path, phase_log(), [], "full", body, node=False, dry_run=True
        )
        == 0
    )
    printed = capsys.readouterr().out
    assert ("just check-tray" if selected else "SKIP check-tray: no tray changes") in printed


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


# Spec: C3-06 (audit, 31 Oct 2026): the gate resolves its commit once; a commit landing after
# the unit was planned changes neither the snapshot's files, its tracked-file list, its recorded
# commit nor the configuration the gate reads.
@pytest.mark.parametrize("gate", ["local_run"], indirect=True)
def test_a_head_that_moves_after_planning_changes_nothing_the_gate_reads(
    gate: ModuleType, shared: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    planned = git(shared, "rev-parse", "HEAD").strip()
    commit(shared, "later.txt", "landed after planning\n")
    commit(shared, "notes.txt", "changed after planning\n")
    monkeypatch.setattr(gate, "ROOT", shared)
    snapshot = tmp_path / "gate"

    gate.prepare_snapshot(snapshot, planned)

    assert (snapshot / "notes.txt").read_text(encoding="utf-8") == "fictional\n"
    assert not (snapshot / "later.txt").exists()
    tracked = (snapshot / gate.TRACKED_FILES).read_bytes().split(b"\0")
    assert tracked == [b".gitignore", b"notes.txt", b""]
    assert (snapshot / ".gate-head").read_text(encoding="utf-8") == planned
    assert gate.git_show(shared, planned, "notes.txt") == "fictional\n"
    assert gate.tracked_at(planned, "notes.txt")
    assert not gate.tracked_at(planned, "later.txt")


@pytest.mark.parametrize("gate", ["local_run"], indirect=True)
def test_the_plan_names_every_stage_and_a_mongo_only_run_leaves_out_the_exchange(
    gate: ModuleType,
) -> None:
    gate_run = sample_run()
    pytest_command = ["uv", "run", "pytest"]

    def steps(*, only_mongo: bool, tests: list[str] | None, build_nrese: bool = False) -> list[str]:
        named = ["server-tests"]
        if not tests:
            named += ["static-checks", "check-visible-ids"]
        if not only_mongo:
            named.append("exchange")
        # Named tests alone run on the focused lane, the whole gate on this PC's.
        lane = "docker-pytest" if tests else "this-pc"
        unit = gate_unit(lane, named, tests=tuple(tests or ()))
        exclusions = dict(gate.OPT_IN_EXCLUSIONS)
        if only_mongo:
            exclusions[gate.EXCHANGE_TEST] = "--only-mongo leaves the exchange stack out"
        result: list[str] = gate.plan(
            unit,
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
    assert "(mongod 2g with a 512 MB oplog, mongot 2g; 2 cpus each)" in full
    assert "(mongod 1g with a 512 MB oplog, mongot 1g; 1 cpus each)" in limited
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


# Spec: PI-4: stopping server tests for static failure reports that failure, without rerun; a
# cleanup that then fails stays in the verdict (PI-4/5 Sol r1 S1).
@pytest.mark.parametrize("gate", ["static_checks"], indirect=True)
@pytest.mark.parametrize(
    ("cleanup_errors", "verdict"),
    [
        ([], r"^static checks failed: check-web$"),
        (
            ["cannot remove fictional-container"],
            r"^static checks failed: check-web\nthen: .*cleanup failed: cannot remove fictional",
        ),
    ],
)
def test_static_failure_is_the_gate_verdict_without_server_rerun(
    gate: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    cleanup_errors: list[str],
    verdict: str,
) -> None:
    containers = importlib.import_module("gate_runner.containers")
    phases, running, run = phase_log(), threading.Event(), containers.run
    reruns: list[bool] = []

    def fail_checks(*_args: object, **_kwargs: object) -> None:
        assert running.wait(5)
        message = "check-web"
        raise gate.GateError(message)

    def server_tests(*_args: object, **_kwargs: object) -> str:
        running.set()
        return str(run(*_args, **_kwargs))

    def rerun_failures(*_args: object) -> str:
        reruns.append(True)
        return "rerun"

    monkeypatch.setattr(gate, "check_recipes", lambda _: ["check-web"])
    monkeypatch.setattr(gate, "run_static_checks", fail_checks)
    monkeypatch.setattr(containers, "tool", lambda name: name)
    monkeypatch.setattr(containers, "ContainerWatch", QuietWatch)
    monkeypatch.setattr(containers, "start_databases", lambda *_a, **_kw: None)
    monkeypatch.setattr(containers, "remove_run", lambda *_a: cleanup_errors)
    monkeypatch.setattr(containers, "run", server_tests)
    monkeypatch.setattr(containers, "rerun_failures", rerun_failures)
    with (
        pytest.raises(gate.GateError, match=verdict),
        gate.static_checks_beside(tmp_path, phases),
    ):
        containers.test_against_databases(
            tmp_path,
            [sys.executable, "-c", "import time; time.sleep(1); raise SystemExit(1)"],
            containers.Exchange("Q", "N", "7001", "8080", (), "fictional"),
            "nrese",
            sample_run(),
            phases,
            rerun=["rerun"],
            with_exchange=False,
            profile=importlib.import_module("mongo_search").PROFILES["focused"],
        )
    assert reruns == []


# Spec: BV-3(c): the database-free lane runs the justfile's server-test leaf with its pytest
# worker budget.
@pytest.mark.parametrize("gate", ["local_run"], indirect=True)
@pytest.mark.parametrize("workers", [None, 2])
def test_static_only_keeps_server_tests_and_supplies_workers(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, workers: int | None
) -> None:
    checks = importlib.import_module("gate_runner.static_checks")
    recipes = checks.check_recipes(REPOSITORY)
    assert "check-server-tests" in recipes
    monkeypatch.setattr(checks, "check_recipes", lambda _root: recipes)
    monkeypatch.setattr(gate, "default_workers", lambda: 1)
    monkeypatch.setattr(
        gate, "run_in_snapshot", lambda *args, **_kw: args[6](tmp_path, phase_log()) or 0
    )
    seen: dict[str, dict[str, str] | None] = {}
    monkeypatch.setattr(checks, "run", lambda cmd, _cwd, env, **_kw: seen.update({cmd[-1]: env}))
    monkeypatch.delenv("CHECK_WORKERS", raising=False)
    unit = gate_unit("linux", workers=workers)
    assert gate.gate(unit, tmp_path, tmp_path, sample_run()) == 0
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

    def gate_body(*_args: object, **_kwargs: object) -> int:
        seen.append(os.environ.get("UV_NO_SYNC"))
        return 0

    monkeypatch.setattr(gate, "gate", gate_body)

    assert gate.local_gate(gate_unit(), fleet_job=False) == 0
    assert seen == [None]


# Spec: the product lead, 31 Oct 2026: what a check leaves to apply in the snapshot's
# .local/check-out goes into the gate's results, also when the gate fails, so a fleet job's
# results carry it back.
@pytest.mark.parametrize("gate", ["local_run"], indirect=True)
def test_the_results_carry_what_the_checks_left_to_apply(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    snapshot, results = tmp_path / "gate", tmp_path / "results"
    monkeypatch.setattr(gate, "prepare_snapshot", lambda *_args: None)
    monkeypatch.setattr(gate, "run", lambda *_args, **_kwargs: "")

    def stale_checks(checkout: Path, _phases: object) -> None:
        (checkout / gate.CHECK_OUTPUTS).mkdir(parents=True)
        (checkout / gate.CHECK_OUTPUTS / "generated.patch").write_text("diff\n", encoding="utf-8")
        message = "check-generated failed"
        raise gate.GateError(message)

    with pytest.raises(gate.GateError, match="check-generated"):
        gate.run_in_snapshot(
            gate_unit("linux"),
            snapshot,
            results,
            phase_log(),
            [],
            "static",
            stale_checks,
            node=False,
            dry_run=False,
        )

    assert (results / gate.CHECK_OUTPUTS_RESULT / "generated.patch").read_text("utf-8") == "diff\n"
