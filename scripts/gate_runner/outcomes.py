"""Required pytest coverage and JUnit outcomes, and each test's outcome for the gate's rerun."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final
from xml.etree import ElementTree

from .common import EXCHANGE_TEST, TEST_OUTCOMES, GateError

if TYPE_CHECKING:
    from pathlib import Path

    import pytest

# More failures than this are one cause, not flaky tests: the gate doesn't rerun them.
RERUN_LIMIT: Final = 20
PASSED: Final = "passed"
FAILED: Final = "failed"
# A grouped test's own node ID: under --dist=loadgroup xdist appends `@<group>` to it, which a
# rerun without xdist can't select.
OWN_NODE_ID: Final = "dmw_gate_nodeid"


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Pytest plugin: carry structural coverage requirements into its own JUnit report."""
    for item in items:
        if item.get_closest_marker("mongo_integration") or item.nodeid.startswith(EXCHANGE_TEST):
            item.user_properties.append(("dmw_gate_required", "true"))


def pytest_itemcollected(item: pytest.Item) -> None:
    """Pytest plugin: keep a grouped test's node ID before xdist's collection hook decorates it."""
    if item.get_closest_marker("xdist_group"):
        item.user_properties.append((OWN_NODE_ID, item.nodeid))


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
            own = dict(getattr(report, "user_properties", ())).get(OWN_NODE_ID, report.nodeid)
            outcomes[own] = outcome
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
