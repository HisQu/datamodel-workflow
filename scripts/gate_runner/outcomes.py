"""Required pytest coverage and JUnit outcomes, and each test's outcome for the gate's rerun."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final
from xml.etree import ElementTree

from .common import EXCHANGE_TESTS, TEST_OUTCOMES, TEST_TIMEOUT_SECONDS, GateError

if TYPE_CHECKING:
    from pathlib import Path

    import pytest

# More failures than this are one cause, not flaky tests: the gate doesn't rerun them.
RERUN_LIMIT: Final = 20
PASSED: Final = "passed"
FAILED: Final = "failed"
# A test past this share of its limit passes with no margin: one api test ran 1008 to 1490 s
# against 1500 s from 15 Dec 2026 on and decided two merge gates green. The same test varied by
# half again between runs, so one past two thirds of its limit can reach it on a slower run.
NEAR_LIMIT_SHARE: Final = 2 / 3
NEAR_LIMIT_PREFIX: Final = "NEAR LIMIT: "
# A test's bound where it is longer than the run's, which server/tests/time_limits.py (its owner:
# a test's `time_limit`, a library install's) writes into the JUnit report; a literal copy of its
# BOUND_PROPERTY, since the gate runs on bare Python (test_gate_near_limit.py compares them).
TIME_LIMIT_PROPERTY: Final = "dmw_gate_time_limit"


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Pytest plugin: carry structural coverage requirements into its own JUnit report."""
    for item in items:
        if item.get_closest_marker("mongo_integration") or item.nodeid.startswith(EXCHANGE_TESTS):
            item.user_properties.append(("dmw_gate_required", "true"))


def own_node_id(nodeid: str) -> str:
    """The node ID a rerun without xdist can select. Under --dist=loadgroup xdist appends
    `@<group>` to a grouped test's ID, groups a conftest adds late and a crashed worker's tests
    included; it follows the test's name and parameters, where a node ID has no other `@`."""
    head, separator, name = nodeid.rpartition("::")
    at = name.rfind("@")
    if separator and at > name.rfind("]"):
        return f"{head}::{name[:at]}"
    return nodeid


def forbidden_outcomes(report: Path) -> list[str]:
    """JUnit represents both skips and expected failures as skipped test cases."""
    try:
        root = ElementTree.parse(report).getroot()  # noqa: S314 - our own pytest report
    except (OSError, ElementTree.ParseError) as error:
        message = f"Missing or invalid pytest outcome report: {error}"
        raise GateError(message) from error
    return [
        f"{case.get('classname')}::{case.get('name')}: {skipped.get('type', 'skipped')}"
        for case in root.iter("testcase")
        if case.find("properties/property[@name='dmw_gate_required'][@value='true']") is not None
        for skipped in case.findall("skipped")
    ]


def near_limit(report: Path, host: str) -> list[str]:
    """Each test of the JUnit report that passed after more than NEAR_LIMIT_SHARE of its limit: its
    time, that limit and `host`. Its limit covers setup, call and teardown, as its JUnit time does:
    the bound the report records for it (TIME_LIMIT_PROPERTY), else the run's
    (TEST_TIMEOUT_SECONDS). A warning, never a verdict: a failed or skipped test, no report, or
    one that doesn't read, names none."""
    try:
        root = ElementTree.parse(report).getroot()  # noqa: S314 - our own pytest report
    except (OSError, ElementTree.ParseError):
        return []
    found: list[str] = []
    for case in root.iter("testcase"):
        if any(case.find(end) is not None for end in ("failure", "error", "skipped")):
            continue
        seconds = float(case.get("time", 0))
        own = case.find(f"properties/property[@name='{TIME_LIMIT_PROPERTY}']")
        limit = float(own.get("value", 0)) if own is not None else TEST_TIMEOUT_SECONDS
        if seconds > NEAR_LIMIT_SHARE * limit:
            found.append(
                f"{case.get('classname')}::{case.get('name')} took {seconds:.0f} s of its "
                f"{limit:.0f} s limit ({seconds / limit:.0%}) on {host}"
            )
    return found


def pytest_sessionfinish(session: pytest.Session) -> None:
    """Pytest plugin: each test's observed outcome by its own node ID (an error in any phase
    counts as failed), for the gate's one rerun. Under xdist only the controller writes: it
    sees every worker's reports."""
    if hasattr(session.config, "workerinput"):
        return
    reporter = session.config.pluginmanager.get_plugin("terminalreporter")
    stats = reporter.stats if reporter is not None else {}
    outcomes: dict[str, str] = {}
    # Later kinds win: a teardown error after a pass is a failure.
    for kind, outcome in (
        ("skipped", "skipped"),
        ("passed", PASSED),
        ("failed", FAILED),
        ("error", FAILED),
    ):
        for report in stats.get(kind, []):
            outcomes[own_node_id(report.nodeid)] = outcome
    listing = session.config.invocation_params.dir / TEST_OUTCOMES
    lines = (f"{outcome} {nodeid}\n" for nodeid, outcome in sorted(outcomes.items()))
    listing.write_text("".join(lines), encoding="utf-8")


def listed_outcomes(folder: Path) -> dict[str, str] | None:
    """Each listed test's outcome, or None when the run ended before listing them."""
    try:
        text = (folder / TEST_OUTCOMES).read_text(encoding="utf-8")
    except OSError:
        return None
    return {
        nodeid: outcome for outcome, nodeid in (line.split(" ", 1) for line in text.splitlines())
    }


def rerun_verdict(failed: list[str], again: dict[str, str] | None) -> str:
    """Each failed test by what its rerun showed: only an observed pass is "passed on rerun".
    It never makes a gate pass."""
    if again is None:
        return "The rerun ended before it listed its outcomes (a timeout or a crash)."

    def shown(outcome: str | None) -> str:
        if outcome == PASSED:
            return "passed on rerun"
        if outcome == FAILED:
            return "failed again"
        return f"not rerun ({outcome or 'no outcome'})"

    lines = [f"  {shown(again.get(nodeid))}: {nodeid}" for nodeid in failed]
    return "Rerun once without xdist against the same databases:\n" + "\n".join(lines)
