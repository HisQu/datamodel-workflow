"""A shapes check's summary (FR-MODEL-2): only a violation fails the check, and each
non-blocking severity is named (#236). Fictional findings only."""

from __future__ import annotations

import pytest

from dmw.data.checks.shapes import shapes_summary
from dmw.kernel.checks import CheckFinding, FindingSeverity

VIOLATION, WARNING, INFO = FindingSeverity.VIOLATION, FindingSeverity.WARNING, FindingSeverity.INFO


def _findings(*severities: FindingSeverity) -> list[CheckFinding]:
    return [
        CheckFinding(f"Fictional finding {index}.", severity, None, None, ())
        for index, severity in enumerate(severities)
    ]


# Spec: #236 ("warning or info" left the reader to guess which one a passing check found).
@pytest.mark.parametrize(
    ("severities", "summary"),
    [
        ((), "The checked graphs conform to the shapes."),
        ((VIOLATION, VIOLATION), "2 violations of the shapes."),
        (
            (VIOLATION, WARNING, INFO),
            "1 violation of the shapes. Not blocking: 1 warning, 1 info finding.",
        ),
        ((WARNING, WARNING), "The checked graphs conform to the shapes. Not blocking: 2 warnings."),
        ((INFO,), "The checked graphs conform to the shapes. Not blocking: 1 info finding."),
    ],
    ids=["clean", "violations", "mixed", "warnings", "info"],
)
def test_the_summary_names_each_severity_it_found(
    severities: tuple[FindingSeverity, ...], summary: str
) -> None:
    assert shapes_summary(_findings(*severities)) == summary
