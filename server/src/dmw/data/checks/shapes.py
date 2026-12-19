"""SHACL checks (FR-MODEL-2), validated by the run dataset (`CheckGraphs.validate`).

Only `sh:Violation` fails a check; warnings and infos are listed as findings of a passing
check. Every adapter and SHACL engine reports the same plain rows (`ShaclResult`), so
findings read the same whichever ran.
"""

from __future__ import annotations

from collections import Counter
from typing import TYPE_CHECKING, Final

from dmw.data.checks.outcomes import finished_result, plural
from dmw.kernel.checks import (
    CheckFinding,
    CheckKind,
    FindingSeverity,
    InvolvedTriple,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from dmw.data.checks.dataset.check_graphs import CheckGraphs
    from dmw.data.checks.dataset.ports import ShaclResult
    from dmw.data.checks.outcomes import CheckLimits
    from dmw.kernel.checks import CheckResult, ShapesCheck

_SH: Final = "http://www.w3.org/ns/shacl#"
_SEVERITIES: Final = {
    f"{_SH}Violation": FindingSeverity.VIOLATION,
    f"{_SH}Warning": FindingSeverity.WARNING,
    f"{_SH}Info": FindingSeverity.INFO,
}
_SEVERITY_ORDER: Final = (FindingSeverity.VIOLATION, FindingSeverity.WARNING, FindingSeverity.INFO)


def run_shapes_check(check: ShapesCheck, dataset: CheckGraphs, limits: CheckLimits) -> CheckResult:
    findings, note = shapes_findings(check, dataset)
    return finished_result(
        check.check_id,
        CheckKind.SHAPES,
        summary=shapes_summary(findings) + note,
        findings=findings,
        maximum_listed=limits.maximum_findings_per_check,
    )


def shapes_summary(findings: Sequence[CheckFinding]) -> str:
    """The violations, which alone fail the check, then each non-blocking severity by name
    (#236: "warning or info" left the reader to guess which one a passing check found)."""
    count = Counter(finding.severity for finding in findings)
    violations = count[FindingSeverity.VIOLATION]
    summary = (
        f"{plural(violations, 'violation')} of the shapes."
        if violations
        else "The checked graphs conform to the shapes."
    )
    others = [
        plural(count[severity], noun)
        for severity, noun in (
            (FindingSeverity.WARNING, "warning"),
            (FindingSeverity.INFO, "info finding"),
        )
        if count[severity]
    ]
    return f"{summary} Not blocking: {', '.join(others)}." if others else summary


def shapes_findings(check: ShapesCheck, dataset: CheckGraphs) -> tuple[list[CheckFinding], str]:
    """Every finding in a stable order, and the note on which engine ran what."""
    validation = dataset.validate(check.shapes, check.inference, check.recorded_shapes)
    return findings_of(validation.results), validation.note


def findings_of(results: Iterable[ShaclResult]) -> list[CheckFinding]:
    """The findings of the validation results, in a stable order. A result about a node only
    the held vocabularies state something about is never the run's to judge
    (`CheckRequest.held`)."""
    return sorted(
        (_finding(result) for result in results if not result.focus_is_held),
        key=_finding_order,
    )


def _finding_order(finding: CheckFinding) -> tuple[int, str, str, str, str]:
    """Severity, focus and message, then rule and involved triples, so findings that differ
    only there still have one order whichever engine found them."""
    return (
        _SEVERITY_ORDER.index(finding.severity),
        finding.focus or "",
        finding.message,
        finding.rule or "",
        " ".join(triple.n_triples for triple in finding.involved_triples),
    )


def _finding(result: ShaclResult) -> CheckFinding:
    rule = _local_name(result.component) if result.component is not None else None
    involved: tuple[InvolvedTriple, ...] = ()
    if result.involved_asserted is not None:
        involved = (
            InvolvedTriple(
                n_triples=f"{result.focus} {result.path_iri} {result.value} .",
                asserted=result.involved_asserted,
            ),
        )
    return CheckFinding(
        message="; ".join(result.messages) or f"{rule} not met",
        severity=_severity(result.severity),
        focus=result.focus,
        rule=f"sh:{rule}" if rule is not None else None,
        involved_triples=involved,
    )


def _severity(iri: str | None) -> FindingSeverity:
    """A result without a known severity counts as a violation: never silently milder."""
    return (
        FindingSeverity.VIOLATION
        if iri is None
        else _SEVERITIES.get(iri, FindingSeverity.VIOLATION)
    )


def _local_name(text: str) -> str:
    return text.rsplit("#", 1)[-1].rsplit("/", 1)[-1]
