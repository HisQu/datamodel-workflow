"""PK-0: packaging and library changes require an installed-connector check in the gate (which
paths select it: test_gate_levels.py; its lane: test_gate_plan.py). A failed recipe must fail the
gate, and each lane's run starts only its own work."""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

import pytest

from tests.setup.gate_support import gate_unit

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from tests.setup.gate_support import Unit

# Like the other setup tests, load standalone scripts at runtime: they are not server packages.
packaged_install = importlib.import_module("gate_runner.packaged_install")
common = importlib.import_module("gate_runner.common")
phase_models = importlib.import_module("gate_runner.phases")
sample_run = importlib.import_module("gate_runner.runs").GateRun("dmw-gate-test", 1)


def test_a_failed_installed_tool_fails_the_gate_phase(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def failed(*_args: object, **_kwargs: object) -> None:
        message = "installed Python unavailable"
        raise common.GateError(message)

    monkeypatch.setattr(packaged_install, "run", failed)
    monkeypatch.setattr(packaged_install, "tool", lambda name: name)
    monkeypatch.setattr(packaged_install, "remove_run", lambda *_args: [])
    monkeypatch.setattr(packaged_install, "docker_lines", lambda *_args: [])
    phases = phase_models.PhaseLog("test", "head", phase_models.Scope.PACKAGED)
    with pytest.raises(common.GateError, match="installed Python unavailable"):
        packaged_install.check(tmp_path, phases, sample_run)
    assert phases.phases[-1].status is phase_models.PhaseStatus.FAILED


# Spec: BV-7(2): both just recipes' resources go by the run's labels, even on interrupt.
@pytest.mark.parametrize("stage", ["packaged", "visible"])
def test_interrupt_cleans_the_labelled_gate_resources_even_without_the_shell_trap(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, stage: str
) -> None:
    local_run = importlib.import_module("gate_runner.local_run")
    gate_run = local_run.GateRun.new()
    cleaned: list[str] = []
    image_commands: list[tuple[str, ...]] = []

    def interrupted(*_args: object, **_kwargs: object) -> None:
        raise KeyboardInterrupt

    def cleanup(_docker: str, run_id: str) -> list[str]:
        cleaned.append(run_id)
        return []

    def images(_docker: str, *argv: str) -> list[str]:
        image_commands.append(argv)
        return ["owned-image"] if argv[:2] == ("image", "ls") else []

    for module in (local_run, packaged_install):
        monkeypatch.setattr(module, "run", interrupted)
        monkeypatch.setattr(module, "tool", lambda name: name)
        monkeypatch.setattr(module, "remove_run", cleanup)
    monkeypatch.setattr(packaged_install, "docker_lines", images)
    phases = phase_models.PhaseLog("test", "head", phase_models.Scope.FULL)
    if stage == "packaged":
        with pytest.raises(KeyboardInterrupt):
            packaged_install.check(tmp_path, phases, gate_run)
    else:
        with pytest.raises(KeyboardInterrupt):
            local_run.visible_ids(tmp_path, "docker", gate_run, phases)
    assert cleaned == [gate_run.run_id]
    if stage == "packaged":
        assert f"label=dmw.gate-run={gate_run.run_id}" in image_commands[0]
        assert image_commands[-1] == ("image", "rm", "owned-image")


# Spec: S8 slice 2 (31 Oct 2026): each lane is a fleet job of its own, and a unit's run starts
# only its lane's work; PK-0: the builder's static gate starts no packaged runtime stack; the
# browser lane also runs the Run log's follow check (integrate-1113, merge condition c).
@pytest.mark.parametrize(
    ("lane", "started"),
    [
        ("static", ["static checks"]),
        ("packaged", ["packaged install"]),
        ("visible-ids", ["visible ids", "check-run-follow"]),
        ("tray", ["check-tray"]),
        ("server", ["server tests"]),
        ("focused", ["server tests"]),
        ("exchange", ["server tests"]),
    ],
)
def test_a_lanes_run_starts_only_its_own_work(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, lane: str, started: list[str]
) -> None:
    local_run = importlib.import_module("gate_runner.local_run")
    seen: list[str] = []
    monkeypatch.setattr(
        local_run, "run_in_snapshot", lambda *args, **_kw: args[6](tmp_path, args[3]) or 0
    )
    monkeypatch.setattr(local_run, "check_recipes", lambda _root: ["check-web"])
    monkeypatch.setattr(
        local_run, "run_static_checks", lambda *_a, **_kw: seen.append("static checks")
    )
    monkeypatch.setattr(
        local_run.packaged_install, "check", lambda *_a, **_kw: seen.append("packaged install")
    )
    monkeypatch.setattr(local_run, "visible_ids", lambda *_a: seen.append("visible ids"))
    monkeypatch.setattr(local_run, "tool", lambda name: name)
    monkeypatch.setattr(local_run, "run", lambda argv, *_a, **_kw: seen.append(argv[-1]))

    def server_tests(*_args: object, **_kwargs: object) -> int:
        seen.append("server tests")
        return 0

    monkeypatch.setattr(local_run, "server_tests", server_tests)
    tests = ("tests/a.py",) if lane == "focused" else ()

    assert local_run.gate(gate_unit(lane, tests=tests), tmp_path, tmp_path, sample_run) == 0
    assert seen == started


def server_lane(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, unit: Unit, failure: str | None = None
) -> tuple[list[str], list[str]]:
    """Run a server-test unit's lane with its databases faked: what it started, in order (an NRESE
    build, the databases), and the pytest command it gave them."""
    local_run = importlib.import_module("gate_runner.local_run")
    dispatched: list[str] = []
    pytest_argv: list[str] = []

    def run(argv: list[str], *_args: object, **_keywords: object) -> str:
        if local_run.NRESE_BUILD_RECIPE in argv:
            dispatched.append("nrese")
        return ""

    def databases(_checkout: Path, pytest: list[str], *_args: object, **_keywords: object) -> None:
        dispatched.append("databases")
        pytest_argv.extend(pytest)
        if failure:
            raise common.GateError(failure)

    monkeypatch.setattr(local_run, "tool", lambda name: name)
    monkeypatch.setattr(local_run, "nrese_built", lambda *_a: False)
    monkeypatch.setattr(local_run, "nrese_image_tag", lambda _commit: "nrese")
    monkeypatch.setattr(local_run, "tracked_at", lambda _commit, _name: True)
    monkeypatch.setattr(
        local_run, "git_show", lambda _r, _c, name: (common.ROOT / name).read_text(encoding="utf-8")
    )
    monkeypatch.setattr(local_run, "prepare_snapshot", lambda *_a: None)
    monkeypatch.setattr(local_run, "run", run)
    monkeypatch.setattr(local_run, "test_against_databases", databases)
    monkeypatch.setattr(local_run, "forbidden_outcomes", lambda *_a: [])
    monkeypatch.setattr(
        local_run,
        "install_node_packages",
        lambda _snapshot, _phase, packages: dispatched.append(f"web-packages {' '.join(packages)}"),
    )
    if failure:
        with pytest.raises(common.GateError, match=failure):
            local_run.gate(unit, tmp_path / "snapshot", tmp_path / "results", sample_run)
    else:
        assert local_run.gate(unit, tmp_path / "snapshot", tmp_path / "results", sample_run) == 0
    return dispatched, pytest_argv


# Spec: BV-7 step 3: a host without the pinned NRESE builds it in the exchange lane before the
# databases start; a lane without the exchange stack builds none; a failure fails the lane.
@pytest.mark.parametrize(
    ("lane", "failure", "expected"),
    [
        ("exchange", None, ["nrese", "databases"]),
        ("exchange", "databases", ["nrese", "databases"]),
        ("server", None, ["databases"]),
        ("focused", None, ["databases"]),
    ],
)
def test_the_exchange_lane_builds_a_missing_nrese_before_its_databases(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    lane: str,
    failure: str | None,
    expected: list[str],
) -> None:
    # A named test, as the gate's own units carry: a whole-suite unit would install web packages.
    unit = gate_unit(lane, tests=("tests/a.py",))

    dispatched, _pytest = server_lane(tmp_path, monkeypatch, unit, failure)

    assert dispatched == expected


# Spec: the gate-tool-truth brief (17 Nov 2026; server-rest of merge gate b7ee0d6c6 failed seven
# tests in a snapshot slot without the web app's packages): a server lane whose selection reaches
# a test that reads TypeScript installs the web app's packages before its databases start; any
# other server lane installs none.
@pytest.mark.parametrize(
    ("tests", "ignores", "expected"),
    [
        ((), ("tests/api", "tests/threads"), ["web-packages frontend", "databases"]),
        (("tests/setup/test_test_waits.py",), (), ["web-packages frontend", "databases"]),
        (("tests/api",), (), ["databases"]),
        ((), ("tests/setup",), ["databases"]),
    ],
)
def test_a_server_lane_that_reaches_typescript_reading_tests_installs_the_web_packages(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    tests: tuple[str, ...],
    ignores: tuple[str, ...],
    expected: list[str],
) -> None:
    unit = gate_unit("server", tests=tests, ignores=ignores)

    dispatched, _pytest = server_lane(tmp_path, monkeypatch, unit)

    assert dispatched == expected


# Spec: slice 3 (S8, 31 Oct 2026): a shard runs its own folders; the rest shard runs every test
# outside the other shards' folders, which it ignores; none runs the exchange test.
@pytest.mark.parametrize(
    ("tests", "ignores"),
    [(("tests/api",), ()), ((), ("tests/api", "tests/seeding", "tests/seed", "tests/threads"))],
)
def test_a_shard_runs_its_folders_or_everything_outside_the_others(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    tests: tuple[str, ...],
    ignores: tuple[str, ...],
) -> None:
    unit = gate_unit("server", tests=tests, shard="api" if tests else "rest", ignores=ignores)

    _dispatched, pytest_argv = server_lane(tmp_path, monkeypatch, unit)

    assert [part for part in pytest_argv if part.startswith("tests/")] == list(tests)
    ignored = [
        part.removeprefix("--ignore=") for part in pytest_argv if part.startswith("--ignore=")
    ]
    assert ignored[: len(ignores)] == list(ignores)
    assert common.EXCHANGE_TEST in ignored


# Spec: slice 3's measurement (31 Oct 2026): the ResearchSpace tool's tests skipped in the rest
# shard on a host whose snapshot slot held no environment for it. Every lane that runs server
# tests makes the tool's environment, as the server runs it; another lane doesn't.
@pytest.mark.parametrize(
    ("unit", "synced"),
    [
        (lambda: gate_unit("server", shard="rest"), True),
        (lambda: gate_unit("static"), True),
        (lambda: gate_unit("packaged"), False),
    ],
)
def test_a_lane_that_runs_server_tests_makes_the_tools_environment(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    unit: Callable[[], object],
    *,
    synced: bool,
) -> None:
    gate = importlib.import_module("gate_runner.local_run")
    commands: list[list[str]] = []

    def run(command: list[str], *_args: object, **_kwargs: object) -> str:
        commands.append(command)
        return ""

    monkeypatch.setattr(gate, "prepare_snapshot", lambda *_args: None)
    monkeypatch.setattr(gate, "install_node_packages", lambda *_args: None)
    monkeypatch.setattr(gate, "tool", lambda name: name)
    monkeypatch.setattr(gate, "run", run)

    gate.run_in_snapshot(
        unit(),
        tmp_path / "gate",
        tmp_path / "results",
        phase_models.PhaseLog("test", "head", phase_models.Scope.SHARD),
        [],
        "ran",
        lambda *_: None,
        node=False,
        dry_run=False,
    )

    tool_sync = ["uv", "sync", "--directory", "tools/researchspace-config", "--locked"]
    assert (tool_sync in commands) is synced
