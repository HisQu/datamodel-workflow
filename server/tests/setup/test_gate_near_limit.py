"""A test that passes with no margin is named in the gate's summary (gate-tool-1219 item 5, 19 Dec
2026): one api test ran 1008 to 1490 s against the shared 1500 s limit from 15 Dec on and decided
two merge gates green. The gate reads the JUnit times it writes; a warning decides nothing.
Fictional tests, hosts and jobs only."""

from __future__ import annotations

import importlib
from types import SimpleNamespace
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from pathlib import Path

    import pytest

outcomes = importlib.import_module("gate_runner.outcomes")
phases = importlib.import_module("gate_runner.phases")
fleet_set = importlib.import_module("gate_runner.fleet_set")
fleet = importlib.import_module("gate_runner.fleet")
common = importlib.import_module("gate_runner.common")

LIMIT: Final = common.TEST_TIMEOUT_SECONDS


def junit(folder: Path, *cases: tuple[str, float, float | None]) -> Path:
    """A JUnit report of `cases`: each test's name, its seconds and its own `time_limit`."""

    def case(name: str, seconds: float, own: float | None) -> str:
        limit = (
            f'<properties><property name="{outcomes.TIME_LIMIT_PROPERTY}" value="{own}"/>'
            "</properties>"
            if own is not None
            else ""
        )
        named = f'classname="tests.api.test_f" name="{name}" time="{seconds}"'
        return f"<testcase {named}>{limit}</testcase>"

    report = folder / "report.xml"
    body = "".join(case(*each) for each in cases)
    report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>", encoding="utf-8")
    return report


# Spec: a test past two thirds of its limit (the run's, or its own longer `time_limit`) is named
# with its time, its limit and the host; one within it, or within its own longer limit, is not.
# The api test's 1490 s of 1500 s on 19 Dec is the witness; 1008 s, its fastest run, too.
def test_a_test_near_its_limit_is_named_with_its_time_limit_and_host(tmp_path: Path) -> None:
    report = junit(
        tmp_path,
        ("test_upgrade", 1490.0, None),
        ("test_fastest_run", 1008.0, None),
        ("test_quick", 900.0, None),
        ("test_own_limit", 1600.0, 3000.0),
        ("test_near_own_limit", 2500.0, 3000.0),
    )

    found = outcomes.near_limit(report, "host-fictional")

    prefix = f"{outcomes.NEAR_LIMIT_PREFIX}tests.api.test_f::"
    assert found == [
        f"{prefix}test_upgrade took 1490 s of its {LIMIT} s limit (99%) on host-fictional",
        f"{prefix}test_fastest_run took 1008 s of its {LIMIT} s limit (67%) on host-fictional",
        f"{prefix}test_near_own_limit took 2500 s of its 3000 s limit (83%) on host-fictional",
    ]
    assert outcomes.near_limit(tmp_path / "missing.xml", "host-fictional") == []


# Spec: the gate's pytest plugin carries a test's own `time_limit(seconds)` into the JUnit report,
# which is how the warning knows a longer limit.
def test_the_plugin_records_a_tests_own_limit() -> None:
    def item(limit: float | None) -> SimpleNamespace:
        markers = {"time_limit": SimpleNamespace(args=(limit,))} if limit else {}
        return SimpleNamespace(
            nodeid="tests/api/test_f.py::test_x",
            user_properties=[],
            get_closest_marker=markers.get,
        )

    marked, plain = item(3000.0), item(None)
    outcomes.pytest_collection_modifyitems([marked, plain])

    assert marked.user_properties == [(outcomes.TIME_LIMIT_PROPERTY, "3000.0")]
    assert plain.user_properties == []


# Spec: the job names each such test in its output, and the waiter repeats them above its last
# line, by lane; the lane still passes.
def test_the_waiter_repeats_each_lanes_warnings_above_its_verdict(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    log = phases.PhaseLog("dmw-gate-0000abcd", "0123456789", phases.Scope.SHARD)
    log.write(tmp_path, junit(tmp_path, ("test_upgrade", 1490.0, None)), None)
    printed = capsys.readouterr().out
    (warning,) = printed.splitlines()
    assert warning.startswith(outcomes.NEAR_LIMIT_PREFIX)
    (tmp_path / fleet.LOG_NAME).write_text(f"{printed}GATE PASSED at x: fine.\n", "utf-8")
    ended = {"job-api": {"state": "done", "note": "", "results": str(tmp_path)}}

    assert fleet_set.verdict("0123456789", {"job-api": "server-api"}, ended) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[-4:] == [
        "Warning, tests near their time limit (above 67%):",
        f"  server-api: {warning.removeprefix(outcomes.NEAR_LIMIT_PREFIX)}",
        "",
        "GATE PASSED at 012345678: lanes server-api passed.",
    ]
