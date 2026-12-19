"""`python -m pytest -p tests.data.shacl_parity_plugin` (so `tests` imports): every shapes
check the suite runs is also run on every SHACL engine, and any difference in their
results fails the session (checks.md, SHACL engines). The checks themselves return what
the configured engine found, so the tests' own assertions are unchanged.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import dmw.data.checks.shapes as shapes_module
from dmw.data.checks.dataset.embedded.check_graphs import CheckGraphs
from tests.data.shacl_parity import differences, engine_outcomes

if TYPE_CHECKING:
    import pytest
    from _pytest.terminal import TerminalReporter

    from dmw.data.checks.dataset.ports import RdfDataset
    from dmw.kernel.checks import CheckFinding, ShapesCheck

_compared: list[str] = []
_mismatches: list[str] = []


def pytest_configure(config: pytest.Config) -> None:  # noqa: ARG001 - pytest's hook signature
    original = shapes_module.shapes_findings

    def compared(check: ShapesCheck, dataset: RdfDataset) -> tuple[list[CheckFinding], str]:
        found = original(check, dataset)
        if not isinstance(dataset, CheckGraphs):
            _mismatches.append(f"{check.check_id}: not on the embedded adapter, so not compared")
            return found
        try:
            outcomes = engine_outcomes(check, dataset)
        except Exception as error:  # noqa: BLE001 - a harness failure is a mismatch too
            _mismatches.append(f"{check.check_id}: the comparison failed: {error!r}")
            return found
        _compared.append(f"{check.check_id}: {len(found[0])} findings")
        _mismatches.extend(f"{check.check_id}: {line}" for line in differences(outcomes))
        return found

    shapes_module.shapes_findings = compared


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:  # noqa: ARG001
    if _mismatches:
        session.exitstatus = 1


def pytest_terminal_summary(terminalreporter: TerminalReporter) -> None:
    with_findings = sum(not line.endswith(": 0 findings") for line in _compared)
    terminalreporter.write_line(
        f"SHACL engine parity: {len(_compared)} shapes checks compared "
        f"({with_findings} with findings), {len(_mismatches)} differences."
    )
    for line in _mismatches:
        terminalreporter.write_line(f"  {line}")
