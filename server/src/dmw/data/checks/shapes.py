"""SHACL checks (FR-MODEL-2), on the configured SHACL engine (`shacl/validators.py`).

Only `sh:Violation` fails a check; warnings and infos are listed as findings of a passing
check. Every engine reports in pySHACL's form, so findings read the same whichever ran.
A SHACL-SPARQL query naming `SERVICE` is refused before any engine runs (`data/sparql_guard.py`).
"""

from __future__ import annotations

from collections import Counter
from typing import TYPE_CHECKING, Final

from rdflib import RDF, SH, Graph, URIRef

from dmw.data.checks.dataset.embedded.check_graphs import parse_turtle_graph
from dmw.data.checks.dataset.embedded.shacl.shape_routing import shapes_subgraph, without_shapes
from dmw.data.checks.outcomes import CheckCannotRun, finished_result, plural
from dmw.data.sparql_guard import federation_problem
from dmw.kernel.checks import (
    CannotRunReason,
    CheckFinding,
    CheckKind,
    FindingSeverity,
    InferenceMode,
    InvolvedTriple,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from rdflib.term import Node

    from dmw.data.checks.dataset.embedded.check_graphs import CheckGraphs
    from dmw.data.checks.dataset.embedded.shacl.validators import ShaclValidator
    from dmw.data.checks.outcomes import CheckLimits
    from dmw.kernel.checks import CheckResult, ShapesCheck

_SEVERITIES: Final = {
    SH.Violation: FindingSeverity.VIOLATION,
    SH.Warning: FindingSeverity.WARNING,
    SH.Info: FindingSeverity.INFO,
}
_SEVERITY_ORDER: Final = (FindingSeverity.VIOLATION, FindingSeverity.WARNING, FindingSeverity.INFO)


def run_shapes_check(
    check: ShapesCheck, graphs: CheckGraphs, limits: CheckLimits, validator: ShaclValidator
) -> CheckResult:
    findings, note = shapes_findings(check, graphs, validator)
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


def shapes_findings(
    check: ShapesCheck, graphs: CheckGraphs, validator: ShaclValidator
) -> tuple[list[CheckFinding], str]:
    """Every finding in a stable order, and the validator's note on which engine ran what."""
    try:
        shapes = parse_turtle_graph(check.shapes)
    except CheckCannotRun as failure:
        raise CheckCannotRun(CannotRunReason.INVALID_SHAPES, failure.message) from failure
    _refuse_federated_queries(shapes)
    recorded = _recorded_shapes(check, shapes)
    if not recorded:
        validation = validator.validate(shapes, graphs, check.inference)
        return findings_of(validation.results, graphs), validation.note
    on_recorded = validator.validate(shapes_subgraph(shapes, recorded), graphs, InferenceMode.NONE)
    rest = validator.validate(without_shapes(shapes, recorded), graphs, check.inference)
    notes = " ".join(note for note in (rest.note, on_recorded.note) if note)
    return findings_of((*rest.results, *on_recorded.results), graphs), notes


def _recorded_shapes(check: ShapesCheck, shapes: Graph) -> list[URIRef]:
    """The node shapes that judge the recorded graph (DR-3); `INVALID_SHAPES` for one the
    graph lacks, never a rule that silently checks nothing."""
    recorded = [URIRef(iri) for iri in check.recorded_shapes]
    missing = [str(shape) for shape in recorded if (shape, RDF.type, SH.NodeShape) not in shapes]
    if missing:
        raise CheckCannotRun(
            CannotRunReason.INVALID_SHAPES,
            f"The shapes name {', '.join(missing)} as judging the recorded graph, but declare "
            "no such node shape.",
        )
    return recorded


def _refuse_federated_queries(shapes: Graph) -> None:
    """SHACL-SPARQL runs in Oxigraph or rdflib, and both would follow `SERVICE`."""
    for predicate in (SH.select, SH.ask, SH.construct):
        for query in shapes.objects(None, predicate):
            problem = federation_problem(str(query), "A SHACL-SPARQL query")
            if problem is not None:
                raise CheckCannotRun(CannotRunReason.INVALID_SHAPES, problem)


def findings_of(results: Iterable[Graph], graphs: CheckGraphs) -> list[CheckFinding]:
    """The findings of pySHACL-shaped results graphs, in a stable order."""
    return sorted(
        (
            _finding(results_graph, result, graphs)
            for results_graph in results
            for result in results_graph.subjects(RDF.type, SH.ValidationResult)
            if not _of_held_node(results_graph, result, graphs)
        ),
        key=_finding_order,
    )


def _of_held_node(results: Graph, result: Node, graphs: CheckGraphs) -> bool:
    """A result about a node only the held vocabularies state something about: never the
    run's to judge (`CheckRequest.held`)."""
    focus = results.value(result, SH.focusNode)
    return focus is not None and graphs.is_held_node(focus)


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
