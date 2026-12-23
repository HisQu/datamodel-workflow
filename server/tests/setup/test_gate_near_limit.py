"""A test that passes with no margin is named in the gate's summary (gate-tool-1219 item 5, 19 Dec
2026): one api test ran 1008 to 1490 s against the shared 1500 s limit from 15 Dec on and decided
two merge gates green. The gate reads the JUnit times it writes; a warning decides nothing.
Fictional tests, hosts and jobs only."""

from __future__ import annotations

import importlib
import json
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from pathlib import Path

    import pytest

outcomes = importlib.import_module("gate_runner.outcomes")
phases = importlib.import_module("gate_runner.phases")
fleet_set = importlib.import_module("gate_runner.fleet_set")
fleet = importlib.import_module("gate_runner.fleet")
common = importlib.import_module("gate_runner.common")
time_limits = importlib.import_module("tests.time_limits")

LIMIT: Final = common.TEST_TIMEOUT_SECONDS
HOST: Final = "host-fictional"


def junit(
    folder: Path,
    *cases: tuple[str, float],
    own: dict[str, float] | None = None,
    ended: dict[str, str] | None = None,
) -> Path:
    """A JUnit report of `cases` (name, seconds): `own` gives a test the longer bound
    tests/time_limits.py records for it; `ended` a test's end other than a pass (failure, error,
    skipped)."""

    def case(name: str, seconds: float) -> str:
        properties = ""
        if own and name in own:
            recorded = f'name="{outcomes.TIME_LIMIT_PROPERTY}" value="{own[name]:g}"'
            properties = f"<properties><property {recorded}/></properties>"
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


# Spec: a test with a longer bound (tests/time_limits.py: a `library_install` test's 3000 s, or a
# `time_limit`) is measured against that bound over its whole time, setup included, as its hang
# guard is (#303, 20 Dec 2026: one such test "took 1530 s of its 1500 s limit (102%)" and passed).
def test_a_test_is_measured_against_the_bound_its_report_records(tmp_path: Path) -> None:
    report = junit(
        tmp_path,
        ("test_process_ontology_update", 1530.0),
        ("test_rg_like_upgrade", 2100.0),
        ("test_unmarked", 1530.0),
        own={"test_process_ontology_update": 3000.0, "test_rg_like_upgrade": 3000.0},
    )

    assert outcomes.near_limit(report, HOST) == [
        named("test_rg_like_upgrade", 2100, 3000.0, "70%"),
        named("test_unmarked", 1530, LIMIT, "102%"),
    ]


# Spec: one name for the recorded bound: the gate keeps a literal copy of its owner's.
def test_the_gate_reads_the_property_the_bounds_owner_writes() -> None:
    assert outcomes.TIME_LIMIT_PROPERTY == time_limits.BOUND_PROPERTY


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
