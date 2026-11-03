"""A gate lane's run on a snapshot of its commit: its runs' own names and labels, the exchange
stack's override, the snapshot slots, the server lanes' plan, the static lane, and the leftovers a
gate on Windows names. It reads every value it needs from the files that declare it. Its server
tests against the databases: test_gate_databases.py."""

from __future__ import annotations

import contextlib
import importlib
import io
import os
import re
import tarfile
import time
from typing import TYPE_CHECKING

import pytest

from dmw.kernel.config import load_settings
from tests.setup.gate_support import REPOSITORY, gate_unit, phase_log, sample_run
from tests.setup.worktree_support import commit, git

if TYPE_CHECKING:
    from collections.abc import Iterator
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
def test_the_exchange_lanes_plan_names_its_stacks_and_the_focused_one_leaves_it_out(
    gate: ModuleType,
) -> None:
    gate_run = sample_run()
    pytest_command = ["uv", "run", "pytest"]

    def steps(*, focused: bool, build_nrese: bool = False) -> list[str]:
        # Named tests run on the focused lane, without the exchange stack (local_run.server_tests).
        unit = gate_unit("focused", tests=("tests/a.py",)) if focused else gate_unit("exchange")
        exclusions = dict(gate.OPT_IN_EXCLUSIONS)
        if focused:
            exclusions[gate.EXCHANGE_TEST] = "this lane starts no exchange stack"
        result: list[str] = gate.plan(
            unit,
            gate_run,
            "mongo@sha256:x",
            "mongodb/mongodb-community-search@sha256:y",
            "dmw-nrese:t",
            pytest_command,
            exclusions,
            with_exchange=not focused,
            build_nrese=build_nrese,
        )
        return result

    full = " | ".join(steps(focused=False))
    limited = " | ".join(steps(focused=True))
    # Spec: BV-7 step 3, a host without the pinned NRESE builds it in the gate, before the stack.
    cold = steps(focused=False, build_nrese=True)
    building = next(step for step in cold if step.startswith(f"just {gate.NRESE_BUILD_RECIPE}"))

    assert "dmw-gate-0000abcd-mongo" in full
    assert "mongot mongodb/mongodb-community-search@sha256:y as dmw-gate-0000abcd-mongot" in full
    assert "(mongod 1g with a 512 MB oplog, mongot 1g; 1 cpus each)" in full
    assert "(mongod 1g with a 512 MB oplog, mongot 1g; 1 cpus each)" in limited
    assert "project dmw-gate-0000abcd-exchange" in full
    assert "remove exactly what carries dmw-gate-0000abcd" in full
    assert "exchange stack as project" not in limited
    assert "disposable MongoDB" in limited
    for name, reason in gate.OPT_IN_EXCLUSIONS.items():
        assert f"exclude {name}: {reason}" in full
    assert f"exclude {gate.EXCHANGE_TEST}: this lane starts no exchange stack" in limited
    assert "dmw-nrese:t" in building
    assert cold.index(building) < next(i for i, step in enumerate(cold) if "exchange stack" in step)
    assert gate.NRESE_BUILD_RECIPE not in full


# Spec: BV-3(c) and S8 slice 2: the static lane runs every leaf with its worker budget; a full
# gate's leaves out the server-test leaf, which its server lane runs against the databases, and
# a builder's (DB_FREE_TESTS) keeps it, its only run of the database-free server tests.
@pytest.mark.parametrize("gate", ["local_run"], indirect=True)
@pytest.mark.parametrize(("workers", "with_tests"), [(None, True), (2, True), (None, False)])
def test_the_static_lane_runs_the_server_test_leaf_only_in_a_builders_gate(
    gate: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    workers: int | None,
    *,
    with_tests: bool,
) -> None:
    checks = importlib.import_module("gate_runner.static_checks")
    recipes = checks.check_recipes(REPOSITORY)
    assert "check-server-tests" in recipes
    monkeypatch.setattr(gate, "check_recipes", lambda _root: recipes)
    monkeypatch.setattr(gate, "default_workers", lambda: 1)
    monkeypatch.setattr(
        gate, "run_in_snapshot", lambda *args, **_kw: args[6](tmp_path, phase_log()) or 0
    )
    seen: dict[str, dict[str, str] | None] = {}
    monkeypatch.setattr(checks, "run", lambda cmd, _cwd, env, **_kw: seen.update({cmd[-1]: env}))
    monkeypatch.delenv("CHECK_WORKERS", raising=False)
    stages = ["static-checks", *(["db-free-tests"] * with_tests)]
    unit = gate_unit("static", stages, workers=workers)
    assert gate.gate(unit, tmp_path, tmp_path, sample_run()) == 0
    expected = recipes if with_tests else [r for r in recipes if r != "check-server-tests"]
    assert list(seen) == expected
    assert {environment["CHECK_WORKERS"] for environment in seen.values() if environment} == {
        str(workers or 1)
    }


# Spec: the orchestrator, 31 Oct 2026 (PK-2: six fleet rounds for six static findings): the
# static lane runs every leaf past a failure, fails naming each failed leaf, and ends with the
# table of each leaf's exit code, as `just check-leaves` does.
@pytest.mark.parametrize("gate", ["local_run"], indirect=True)
def test_the_static_lane_names_every_failing_leaf_in_one_round(
    gate: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    checks = importlib.import_module("gate_runner.static_checks")
    leaves = ["check-file-size", "check-web", "check-json-layout"]
    monkeypatch.setattr(gate, "check_recipes", lambda _root: leaves)
    monkeypatch.setattr(
        gate, "run_in_snapshot", lambda *args, **_kw: args[6](tmp_path, args[3]) or 0
    )
    ran: list[str] = []

    def run(command: list[str], *_args: object, **_kwargs: object) -> str:
        ran.append(command[-1])
        if command[-1] != "check-web":
            message = f"`just {command[-1]}` failed (exit 1)."
            raise checks.GateError(message)
        return ""

    monkeypatch.setattr(checks, "run", run)

    with pytest.raises(
        checks.GateError, match=r"^2 of 3 recipes failed: check-file-size, check-json-layout$"
    ):
        gate.gate(gate_unit("static", ["static-checks"]), tmp_path, tmp_path, sample_run())

    assert ran == leaves
    table = capsys.readouterr().out.split("leaf by leaf:\n", 1)[1]
    assert [line.endswith("FAILED") for line in table.strip().splitlines()[1:]] == [
        True,
        False,
        True,
    ]


# Spec: docs-pass brief and Sol r2 on slice 3: the snapshot syncs its own environments, each
# project its own .venv, even when the host sets UV_NO_SYNC or points uv at another environment
# (UV_PROJECT_ENVIRONMENT); the gate runs uv only in the snapshot, so it drops both for its run.
@pytest.mark.parametrize("gate", ["local_run"], indirect=True)
@pytest.mark.parametrize(
    ("variable", "value"),
    [("UV_NO_SYNC", "1"), ("UV_PROJECT_ENVIRONMENT", "/elsewhere/.venv")],
)
def test_the_gate_runs_without_the_hosts_uv_settings(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, variable: str, value: str
) -> None:
    seen: list[str | None] = []
    monkeypatch.setenv(variable, value)
    monkeypatch.setattr(gate, "ROOT", tmp_path)

    def gate_body(*_args: object, **_kwargs: object) -> int:
        seen.append(os.environ.get(variable))
        return 0

    monkeypatch.setattr(gate, "gate", gate_body)
    monkeypatch.setattr(gate, "windows_leftovers", lambda **_kwargs: None)

    assert gate.local_gate(gate_unit(), fleet_job=False) == 0
    assert seen == [None]


# Spec: the fleet owner, 3 Nov 2026 17:43, on dmw-gate-tray-922fccc6-90ae (os error 448), and the
# fleet-jobs guide (F140, Windows): on a Windows fleet host the gate's uv uses DMW's own Pythons and
# cache in the host's DMW folder, as the Linux lanes' toolchain does (install-toolchain.sh env),
# never the host user's own uv Pythons, whose junctions Windows won't let the fleet traverse. A
# Linux lane keeps its toolchain's, and a person's own gate keeps that person's uv.
@pytest.mark.parametrize("gate", ["local_run"], indirect=True)
def test_a_windows_fleet_gate_gives_uv_dmws_own_folders(gate: ModuleType, tmp_path: Path) -> None:
    cache = tmp_path / "dmw-gate"
    assert gate.uv_folders(fleet_job=True, platform="win32", cache=cache) == {
        "UV_PYTHON_INSTALL_DIR": str(cache / "python"),
        "UV_CACHE_DIR": str(cache / "uv-cache"),
        "UV_PYTHON_PREFERENCE": "only-managed",
        "UV_PYTHON_INSTALL_BIN": "0",
    }
    assert gate.uv_folders(fleet_job=False, platform="win32", cache=cache) == {}
    assert gate.uv_folders(fleet_job=True, platform="linux", cache=cache) == {}


# Spec: as above; they hold from before the gate's first uv call, for all the run starts.
@pytest.mark.parametrize("gate", ["local_run"], indirect=True)
def test_the_gate_run_starts_with_its_uv_folders(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(gate, "ROOT", tmp_path)
    monkeypatch.setenv("UV_CACHE_DIR", "the host user's own")
    monkeypatch.setattr(gate, "uv_folders", lambda **_kwargs: {"UV_CACHE_DIR": "dmw's own"})
    seen: list[str | None] = []

    def gate_body(*_args: object, **_kwargs: object) -> int:
        seen.append(os.environ.get("UV_CACHE_DIR"))
        return 0

    monkeypatch.setattr(gate, "gate", gate_body)
    monkeypatch.setattr(gate, "windows_leftovers", lambda **_kwargs: None)

    assert gate.local_gate(gate_unit(), fleet_job=False) == 0
    assert seen == ["dmw's own"]


# Spec: the orchestrator, 31 Oct 2026, from batch 19's merge gate (dmw-gate-server-seeding-
# 76f4c7a3-ab8b, stopped under F61): all a gate run starts inherits the run's labels, so what a
# test creates through product code carries the run's owner, ID and fleet job too; the gate's
# process has its earlier value back afterwards. The server, which most lanes start, refuses a
# DMW_ variable that names no setting (static lane of ab53a3709), so it still loads beside them.
@pytest.mark.parametrize("gate", ["local_run"], indirect=True)
def test_all_a_gate_run_starts_puts_the_runs_labels_on_what_it_creates(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    docker_labels = importlib.import_module("docker_labels")
    monkeypatch.setenv("FLEET_JOB", "fictional-job")
    monkeypatch.setenv(docker_labels.ENVIRONMENT_VARIABLE, "earlier=1")
    monkeypatch.setattr(gate, "ROOT", tmp_path)
    seen: list[tuple[object, dict[str, str]]] = []

    def gate_body(*args: object, **_kwargs: object) -> int:
        load_settings(local_configuration_file=None)
        seen.append((args[3], docker_labels.owned("a-test")))
        return 0

    monkeypatch.setattr(gate, "gate", gate_body)
    monkeypatch.setattr(gate, "windows_leftovers", lambda **_kwargs: None)

    assert gate.local_gate(gate_unit(), fleet_job=False) == 0
    [(gate_run, labels)] = seen
    assert labels == gate_run.labels  # type: ignore[attr-defined]
    assert labels["dmw.owner"] == "gate"
    assert labels["fleet.job"] == "fictional-job"
    assert os.environ[docker_labels.ENVIRONMENT_VARIABLE] == "earlier=1"


# Spec: the orchestrator, 31 Oct 2026: a Windows fleet step's own cleanup never runs when the
# fleet stops it, so a gate starting on Windows removes the runs left behind longer than
# `just gate-clean`'s age, by the same selection, each run and resource printed in its log
# before it goes; a younger run stays, and a dry run removes nothing.
@pytest.mark.parametrize("gate", ["local_run"], indirect=True)
@pytest.mark.parametrize("dry_run", [False, True])
def test_a_gate_on_windows_removes_old_leftovers_after_naming_them(
    gate: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    *,
    dry_run: bool,
) -> None:
    runs = importlib.import_module("gate_runner.runs")
    now = int(time.time())
    left = [
        runs.LeftoverRun("dmw-gate-00000001", now - 5 * 3600, [("container", "c1")]),
        runs.LeftoverRun("dmw-gate-00000002", now - 60, [("volume", "v2")]),
    ]
    removed: list[str] = []

    def remove_run(_docker: str, run_id: str) -> list[str]:
        removed.append(run_id)
        return []

    @contextlib.contextmanager
    def unlocked_slot(snapshots: Path) -> Iterator[Path]:
        # Not the real slot: its lock takes the platform's own path, Windows' msvcrt here.
        yield snapshots / "gate"

    monkeypatch.setattr(gate.sys, "platform", "win32")
    monkeypatch.setattr(gate, "claimed_snapshot", unlocked_slot)
    monkeypatch.setattr(gate.shutil, "which", lambda _name: "docker")
    monkeypatch.setattr(gate, "leftover_runs", lambda _docker: left)
    monkeypatch.setattr(gate, "remove_run", remove_run)
    monkeypatch.setattr(gate, "ROOT", tmp_path)
    monkeypatch.setattr(gate, "gate", lambda *_args, **_kwargs: 0)

    assert gate.local_gate(gate_unit(), fleet_job=False, dry_run=dry_run) == 0

    printed = capsys.readouterr().out
    assert "earlier gate run dmw-gate-00000001: container c1." in printed
    assert "dmw-gate-00000002" not in printed
    assert removed == ([] if dry_run else ["dmw-gate-00000001"])


# Spec: the product lead, 31 Oct 2026: what a check leaves to apply in the snapshot's
# .local/check-out goes into the gate's results, also when the gate fails, so a fleet job's
# results carry it back; Sol r1 on the patch: also when the phase log can't be written.
@pytest.mark.parametrize("gate", ["local_run"], indirect=True)
@pytest.mark.parametrize("log_written", [True, False])
def test_the_results_carry_what_the_checks_left_to_apply(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, log_written: bool
) -> None:
    snapshot, results = tmp_path / "gate", tmp_path / "results"
    monkeypatch.setattr(gate, "prepare_snapshot", lambda *_args: None)
    monkeypatch.setattr(gate, "run", lambda *_args, **_kwargs: "")
    phases = phase_log()
    if not log_written:

        def unreadable_report(*_args: object) -> None:
            message = "the JUnit report can't be read"
            raise PermissionError(message)

        monkeypatch.setattr(phases, "write", unreadable_report)

    def stale_checks(checkout: Path, _phases: object) -> None:
        (checkout / gate.CHECK_OUTPUTS).mkdir(parents=True)
        (checkout / gate.CHECK_OUTPUTS / "generated.patch").write_text("diff\n", encoding="utf-8")
        message = "check-generated failed"
        raise gate.GateError(message)

    with pytest.raises(gate.GateError, match="check-generated"):
        gate.run_in_snapshot(
            gate_unit("static"),
            snapshot,
            results,
            phases,
            [],
            "static",
            stale_checks,
            node=False,
            dry_run=False,
        )

    assert (results / gate.CHECK_OUTPUTS_RESULT / "generated.patch").read_text("utf-8") == "diff\n"
