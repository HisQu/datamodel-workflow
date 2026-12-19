"""A test that passes with no margin is named in the gate's summary (gate-tool-1219 item 5, 19 Dec
2026): one api test ran 1008 to 1490 s against the shared 1500 s limit from 15 Dec on and decided
two merge gates green. The gate reads the JUnit times it writes; a warning decides nothing.
Fictional tests, hosts and jobs only."""

from __future__ import annotations

import importlib
import json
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
HOST: Final = "host-fictional"


def junit(
    folder: Path,
    *cases: tuple[str, float],
    own: dict[str, tuple[float, float]] | None = None,
    ended: dict[str, str] | None = None,
) -> Path:
    """A JUnit report of `cases` (name, seconds): `own` gives a marked test its `time_limit` and
    its setup's seconds; `ended` a test's end other than a pass (failure, error, skipped)."""

    def case(name: str, seconds: float) -> str:
        properties = ""
        if own and name in own:
            limit, setup = own[name]
            properties = (
                f'<properties><property name="{outcomes.TIME_LIMIT_PROPERTY}" value="{limit}"/>'
                f'<property name="{outcomes.SETUP_PROPERTY}" value="{setup}"/></properties>'
            )
        end = f"<{ended[name]}/>" if ended and name in ended else ""
        named = f'classname="tests.api.test_f" name="{name}" time="{seconds}"'
        return f"<testcase {named}>{properties}{end}</testcase>"

    report = folder / "report.xml"
    body = "".join(case(*each) for each in cases)
    report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>", encoding="utf-8")
    return report


def named(test: str, seconds: int, limit: float, share: str) -> str:
    return (
        f"tests.api.test_f::{test} took {seconds} s of its {limit:.0f} s limit ({share}) on {HOST}"
    )


# Spec: a test that passed after more than two thirds of the run's limit is named with its time,
# its limit and the host; one within it is not. The api test's 1490 s of 1500 s on 19 Dec is the
# witness; 1008 s, its fastest run, too. A test that failed or was skipped is no warning: its
# failure says more.
def test_a_test_that_passed_near_its_limit_is_named_with_its_time_limit_and_host(
    tmp_path: Path,
) -> None:
    report = junit(
        tmp_path,
        ("test_upgrade", 1490.0),
        ("test_fastest_run", 1008.0),
        ("test_quick", 900.0),
        ("test_failed_late", 1490.0),
        ("test_skipped_late", 1490.0),
        ended={"test_failed_late": "failure", "test_skipped_late": "skipped"},
    )

    assert outcomes.near_limit(report, HOST) == [
        named("test_upgrade", 1490, LIMIT, "99%"),
        named("test_fastest_run", 1008, LIMIT, "67%"),
    ]
    assert outcomes.near_limit(tmp_path / "missing.xml", HOST) == []


# Spec: a marked test runs under two timers (tests/conftest.py): the run's for its setup, then
# one restarted for its call at its own `time_limit` or the run's, whichever is longer. It is
# named by the timer it came nearest; its JUnit time, setup and call together, is never compared
# with either alone (gate-tool-1219's review: a 1200 s setup and a 900 s call read as 70 % of 3000).
def test_a_marked_test_is_measured_against_each_timer_it_ran_under(tmp_path: Path) -> None:
    report = junit(
        tmp_path,
        ("test_split", 2100.0),
        ("test_long_setup", 1300.0),
        ("test_long_call", 2700.0),
        own={
            "test_split": (3000.0, 900.0),
            "test_long_setup": (3000.0, 1100.0),
            "test_long_call": (3000.0, 100.0),
        },
    )

    assert outcomes.near_limit(report, HOST) == [
        named("test_long_setup", 1100, LIMIT, "73%"),
        named("test_long_call", 2600, 3000.0, "87%"),
    ]


# Spec: the gate's pytest plugin carries a test's own `time_limit(seconds)` and its setup's
# seconds into the JUnit report, and leaves the report to pytest (it returns nothing).
def test_the_plugin_records_a_tests_own_limit_and_its_setup() -> None:
    def item(limit: float | None) -> SimpleNamespace:
        markers = {"time_limit": SimpleNamespace(args=(limit,))} if limit else {}
        return SimpleNamespace(
            nodeid="tests/api/test_f.py::test_x", user_properties=[], get_closest_marker=markers.get
        )

    marked, plain = item(3000.0), item(None)
    outcomes.pytest_collection_modifyitems([marked, plain])
    for when, seconds in (("setup", 12.5), ("call", 99.0)):
        for each in (marked, plain):
            call = SimpleNamespace(when=when, duration=seconds)
            assert outcomes.pytest_runtest_makereport(each, call) is None

    assert marked.user_properties == [
        (outcomes.TIME_LIMIT_PROPERTY, "3000.0"),
        (outcomes.SETUP_PROPERTY, "12.500"),
    ]
    assert plain.user_properties == []


# Spec: the job records each such test in its phase log and its output; the waiter repeats them
# from the phase log above its last line, by lane, and the lane still passes. Output that only
# looks like a warning is no warning.
def test_the_waiter_repeats_each_lanes_recorded_warnings_above_its_verdict(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(phases.platform, "node", lambda: HOST)
    log = phases.PhaseLog("dmw-gate-0000abcd", "0123456789", phases.Scope.SHARD)
    log.write(tmp_path, junit(tmp_path, ("test_upgrade", 1490.0)), None)
    warning = named("test_upgrade", 1490, LIMIT, "99%")
    assert capsys.readouterr().out == f"{outcomes.NEAR_LIMIT_PREFIX}{warning}\n"
    recorded = json.loads((tmp_path / phases.PHASES_FILE).read_text(encoding="utf-8"))
    assert recorded[phases.NEAR_LIMIT_FIELD] == [warning]
    printed = f"{outcomes.NEAR_LIMIT_PREFIX}a test's own output\nGATE PASSED at x: fine.\n"
    (tmp_path / fleet.LOG_NAME).write_text(printed, "utf-8")
    ended = {"job-api": {"state": "done", "note": "", "results": str(tmp_path)}}

    assert fleet_set.verdict("0123456789", {"job-api": "server-api"}, ended) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[-4:] == [
        "Warning, tests near their time limit (above 67%):",
        f"  server-api: {warning}",
        "",
        "GATE PASSED at 012345678: lanes server-api passed.",
    ]
