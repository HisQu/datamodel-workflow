"""SHACL checks with pySHACL (FR-MODEL-2).

pySHACL's own inference is off (the closure comes from `check_graphs.py`), SHACL-AF is off
so no shape can add triples to the shared graph, and JavaScript is off. With all three
off, pySHACL validates the graph in place without copying or changing it. Only
`sh:Violation` fails a check; warnings and infos are listed as findings of a passing check.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pyshacl
from pyshacl.errors import ConstraintLoadError, ReportableRuntimeError, ShapeLoadError
from rdflib import RDF, SH, Graph, URIRef

from dmw.data.checks.check_graphs import parse_turtle_graph
from dmw.data.checks.outcomes import CheckCannotRun, finished_result, plural
from dmw.kernel.checks import (
    CannotRunReason,
    CheckFinding,
    CheckKind,
    FindingSeverity,
    InvolvedTriple,
)

if TYPE_CHECKING:
    from rdflib.term import Node

    from dmw.data.checks.check_graphs import CheckGraphs
    from dmw.data.checks.outcomes import CheckLimits
    from dmw.kernel.checks import CheckResult, ShapesCheck

_SEVERITIES: Final = {
    SH.Violation: FindingSeverity.VIOLATION,
    SH.Warning: FindingSeverity.WARNING,
    SH.Info: FindingSeverity.INFO,
}
_SEVERITY_ORDER: Final = (FindingSeverity.VIOLATION, FindingSeverity.WARNING, FindingSeverity.INFO)


def run_shapes_check(check: ShapesCheck, graphs: CheckGraphs, limits: CheckLimits) -> CheckResult:
    try:
        shapes = parse_turtle_graph(check.shapes)
    except CheckCannotRun as failure:
        raise CheckCannotRun(CannotRunReason.INVALID_SHAPES, failure.message) from failure
    data = graphs.shapes_graph_for(check.inference)
    try:
        _conforms, results_graph, _text = pyshacl.validate(
            data,
            shacl_graph=shapes,
            inference="none",
            advanced=False,
            js=False,
            meta_shacl=False,
            abort_on_first=False,
            allow_infos=True,
            allow_warnings=True,
            debug=False,
        )
    except (ShapeLoadError, ConstraintLoadError, ReportableRuntimeError) as error:
        raise CheckCannotRun(
            CannotRunReason.INVALID_SHAPES, f"The shapes cannot be used: {error}"
        ) from error
    if not isinstance(results_graph, Graph):
        raise CheckCannotRun(CannotRunReason.ENGINE_FAILED, "pySHACL returned no report graph.")
    findings = sorted(
        (
            _finding(results_graph, result, graphs)
            for result in results_graph.subjects(RDF.type, SH.ValidationResult)
        ),
        key=lambda finding: (
            _SEVERITY_ORDER.index(finding.severity),
            finding.focus or "",
            finding.message,
        ),
    )
    violations = sum(finding.severity is FindingSeverity.VIOLATION for finding in findings)
    others = len(findings) - violations
    summary = (
        f"{plural(violations, 'violation')} of the shapes."
        if violations
        else "The model conforms to the shapes."
    )
    if others:
        summary += f" {plural(others, 'non-blocking finding')} (warning or info)."
    return finished_result(
        check.check_id,
        CheckKind.SHAPES,
        summary=summary,
        findings=findings,
        maximum_listed=limits.maximum_findings_per_check,
    )


def _finding(results: Graph, result: Node, graphs: CheckGraphs) -> CheckFinding:
    focus = results.value(result, SH.focusNode)
    path = results.value(result, SH.resultPath)
    value = results.value(result, SH.value)
    component = results.value(result, SH.sourceConstraintComponent)
    messages = sorted(str(message) for message in results.objects(result, SH.resultMessage))
    rule = _local_name(component) if component is not None else None
    involved: tuple[InvolvedTriple, ...] = ()
    if focus is not None and isinstance(path, URIRef) and value is not None:
        triple = (focus, path, value)
        involved = (
            InvolvedTriple(
                n_triples=f"{focus.n3()} {path.n3()} {value.n3()} .",
                asserted=triple in graphs.asserted,
            ),
        )
    return CheckFinding(
        message="; ".join(messages) or f"{rule} not met",
        severity=_severity(results.value(result, SH.resultSeverity)),
        focus=focus.n3() if focus is not None else None,
        rule=f"sh:{rule}" if rule is not None else None,
        involved_triples=involved,
    )


def _severity(node: Node | None) -> FindingSeverity:
    """A result without a known severity counts as a violation: never silently milder."""
    if isinstance(node, URIRef):
        return _SEVERITIES.get(node, FindingSeverity.VIOLATION)
    return FindingSeverity.VIOLATION


def _local_name(node: Node) -> str:
    text = str(node)
    return text.rsplit("#", 1)[-1].rsplit("/", 1)[-1]
