"""Required pytest coverage and JUnit outcomes."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final
from xml.etree import ElementTree

from .common import EXCHANGE_TEST, FAILED_TESTS, GateError

if TYPE_CHECKING:
    from pathlib import Path

    import pytest

# More failures than this are one cause, not flaky tests: the gate doesn't rerun them.
RERUN_LIMIT: Final = 20


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Pytest plugin: carry structural coverage requirements into its own JUnit report."""
    for item in items:
        if item.get_closest_marker("mongo_integration") or item.nodeid.startswith(EXCHANGE_TEST):
            item.user_properties.append(("dmw_gate_required", "true"))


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
    """Pytest plugin: list the tests that failed or errored, for the gate's one rerun. Under
    xdist the controller sees every worker's reports; the workers list nothing."""
    if hasattr(session.config, "workerinput"):
        return
    reporter = session.config.pluginmanager.get_plugin("terminalreporter")
    stats = reporter.stats if reporter is not None else {}
    failed = sorted({report.nodeid for key in ("failed", "error") for report in stats.get(key, [])})
    listing = session.config.invocation_params.dir / FAILED_TESTS
    listing.write_text("".join(f"{nodeid}\n" for nodeid in failed), encoding="utf-8")


def failed_tests(folder: Path) -> list[str] | None:
    """The node IDs the last run listed, or None when it ended before listing them."""
    try:
        return (folder / FAILED_TESTS).read_text(encoding="utf-8").splitlines()
    except OSError:
        return None


def rerun_verdict(failed: list[str], again: list[str] | None) -> str:
    """Each failed test as deterministic or passed on its rerun. It never makes a gate pass."""
    if again is None:
        return "The rerun ended before it listed its outcomes (a timeout or a crash)."
    lines = [
        f"  {'failed again' if nodeid in again else 'passed on rerun'}: {nodeid}"
        for nodeid in failed
    ]
    return "Rerun once without xdist against the same databases:\n" + "\n".join(lines)
