"""One shapes check through every SHACL engine, and what differs between their findings
(checks.md, SHACL engines: the differential test).

Compared per validation result: severity, focus node, path, value, constraint component
and messages; then the findings DMW builds from them, with their involved triples. Any
difference, including one engine not running where another did, is reported.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from rdflib import RDF, SH, BNode, Graph
from rdflib.collection import Collection

from dmw.data.checks.dataset.embedded.check_graphs import CheckGraphs, parse_turtle_graph
from dmw.data.checks.dataset.embedded.shacl.validators import shacl_validator
from dmw.data.checks.outcomes import CheckCannotRun, CheckLimits, RunBudget
from dmw.data.checks.shapes import findings_of
from dmw.kernel.checks import RdfGraphSource, ShapesCheck
from dmw.kernel.config import ShaclEngineName

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from rdflib.term import Node

    from dmw.kernel.checks import CheckFinding, ContextGraph, InferenceMode

PARITY_LIMITS: Final = CheckLimits(
    maximum_input_triples=1_000_000,
    maximum_inferred_triples=5_000_000,
    maximum_run_seconds=3_600,
    maximum_query_solutions=100_000,
    maximum_findings_per_check=100_000,
    maximum_checks_per_run=1_000,
)

type ResultRow = tuple[str, str, str, str, str, str]


@dataclass(frozen=True, slots=True)
class EngineOutcome:
    rows: tuple[ResultRow, ...]
    findings: tuple[CheckFinding, ...]
    cannot_run: str | None
    note: str


def parity_graphs(
    sources: Sequence[RdfGraphSource], context: Sequence[ContextGraph] = ()
) -> CheckGraphs:
    budget = RunBudget(
        deadline=time.monotonic() + PARITY_LIMITS.maximum_run_seconds,
        clock=time.monotonic,
        maximum_run_seconds=PARITY_LIMITS.maximum_run_seconds,
    )
    return CheckGraphs(sources, PARITY_LIMITS, budget, context)


def engine_outcomes(
    check: ShapesCheck, graphs: CheckGraphs
) -> dict[ShaclEngineName, EngineOutcome]:
    return {engine: _outcome(check, graphs, engine) for engine in ShaclEngineName}


def differences(outcomes: Mapping[ShaclEngineName, EngineOutcome]) -> list[str]:
    """What each engine found that the reference (pySHACL on rdflib) did not, and back."""
    reference = outcomes[ShaclEngineName.PYSHACL_RDFLIB]
    found: list[str] = []
    for engine, outcome in outcomes.items():
        if outcome.cannot_run != reference.cannot_run:
            found.append(
                f"{engine}: cannot_run {outcome.cannot_run!r}, reference {reference.cannot_run!r}"
            )
        found.extend(f"{engine} only: {row}" for row in set(outcome.rows) - set(reference.rows))
        found.extend(f"{engine} lacks: {row}" for row in set(reference.rows) - set(outcome.rows))
        if outcome.rows == reference.rows and outcome.findings != reference.findings:
            found.append(f"{engine}: same results, different findings")
    return found


def finding_count(outcomes: Mapping[ShaclEngineName, EngineOutcome]) -> int:
    return len(outcomes[ShaclEngineName.PYSHACL_RDFLIB].findings)


def thinned(source: RdfGraphSource, every: int) -> RdfGraphSource:
    """`source` without every `every`-th triple in N-Triples order: a model with gaps, so
    the shapes find something."""
    graph = parse_turtle_graph(source)
    kept = Graph(bind_namespaces="none")
    ordered = sorted(graph, key=_stable_text)
    for index, triple in enumerate(ordered):
        if index % every != every - 1:
            kept.add(triple)
    return RdfGraphSource(
        name=f"{source.name} without every {every}th triple",
        turtle=kept.serialize(format="turtle", encoding="utf-8"),
    )


def _stable_text(triple: tuple[Node, Node, Node]) -> str:
    """The triple's N-Triples text with every blank node as `_:b`: labels change with each
    parse, so sorting by them would thin differently each run."""
    return " ".join("_:b" if isinstance(term, BNode) else term.n3() for term in triple)


def _outcome(check: ShapesCheck, graphs: CheckGraphs, engine: ShaclEngineName) -> EngineOutcome:
    try:
        shapes = parse_turtle_graph(check.shapes)
        validation = shacl_validator(engine).validate(shapes, graphs, check.inference)
    except CheckCannotRun as failure:
        return EngineOutcome((), (), f"{failure.reason}: {failure.message}", "")
    rows = sorted(
        _row(results, result)
        for results in validation.results
        for result in results.subjects(RDF.type, SH.ValidationResult)
    )
    findings = findings_of(validation.results, graphs)
    return EngineOutcome(tuple(rows), tuple(findings), None, validation.note)


def _row(results: Graph, result: Node) -> ResultRow:
    def term(predicate: Node) -> str:
        value = results.value(result, predicate)
        return value.n3() if value is not None else ""

    messages = sorted(str(message) for message in results.objects(result, SH.resultMessage))
    path = results.value(result, SH.resultPath)
    return (
        term(SH.resultSeverity),
        term(SH.focusNode),
        _path_text(results, path) if path is not None else "",
        term(SH.value),
        term(SH.sourceConstraintComponent),
        " | ".join(messages),
    )


def _path_text(results: Graph, path: Node) -> str:
    """A path by its structure: pySHACL copies a complex path into each report under a new
    blank node, so its label says nothing."""
    if not isinstance(path, BNode):
        return path.n3()
    if (path, RDF.first, None) in results:
        return f"({' '.join(_path_text(results, item) for item in Collection(results, path))})"
    return (
        "["
        + "; ".join(
            f"{predicate.n3()} {_path_text(results, object_)}"
            for predicate, object_ in sorted(results.predicate_objects(path))
        )
        + "]"
    )


def shapes_check(shapes: bytes, inference: InferenceMode, name: str = "shapes") -> ShapesCheck:
    return ShapesCheck(name, RdfGraphSource(name=name, turtle=shapes), inference)
