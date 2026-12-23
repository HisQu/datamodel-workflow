"""One shapes check through every SHACL engine of the embedded adapter, and what differs
between their findings (checks.md, SHACL engines: the differential test).

Compared per validation result, as the port's plain rows (`ShaclResult`): severity, focus
node, path, value, constraint component and messages; then the findings DMW builds from
them, with their involved triples. Any difference, including one engine not running where
another did, is reported.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from rdflib import BNode, Graph

from dmw.data.checks.dataset.check_datasets import CheckDatasets
from dmw.data.checks.dataset.embedded.engine import EmbeddedEngine
from dmw.data.checks.dataset.ports import DatasetSpec
from dmw.data.checks.outcomes import CheckCannotRun, CheckLimits, RunBudget
from dmw.data.checks.shapes import findings_of
from dmw.kernel.checks import RdfGraphSource, ShapesCheck
from dmw.kernel.config import ShaclEngineName

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from rdflib.term import Node

    from dmw.data.checks.dataset.check_graphs import CheckGraphs
    from dmw.data.checks.dataset.ports import ShaclResult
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
    """The run's graphs on the reference engine (pySHACL on rdflib)."""
    spec = DatasetSpec(tuple(sources), tuple(context))
    return _datasets(ShaclEngineName.PYSHACL_RDFLIB).open(spec, PARITY_LIMITS, _budget())


def engine_outcomes(
    check: ShapesCheck, graphs: CheckGraphs
) -> dict[ShaclEngineName, EngineOutcome]:
    """`check` on the graphs of `graphs`' spec, opened again on each SHACL engine, through the
    rules a check run takes."""
    return {engine: _outcome(check, graphs.spec, engine) for engine in ShaclEngineName}


def _datasets(engine: ShaclEngineName) -> CheckDatasets:
    return CheckDatasets(EmbeddedEngine(engine))


def _budget() -> RunBudget:
    return RunBudget(
        deadline=time.monotonic() + PARITY_LIMITS.maximum_run_seconds,
        clock=time.monotonic,
        maximum_run_seconds=PARITY_LIMITS.maximum_run_seconds,
    )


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
    graph = Graph(bind_namespaces="none").parse(data=source.turtle, format="turtle")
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


def _outcome(check: ShapesCheck, spec: DatasetSpec, engine: ShaclEngineName) -> EngineOutcome:
    try:
        with _datasets(engine).open(spec, PARITY_LIMITS, _budget()) as graphs:
            report = graphs.validate(check.shapes, check.inference, check.recorded_shapes)
    except CheckCannotRun as failure:
        return EngineOutcome((), (), f"{failure.reason}: {failure.message}", "")
    return outcome_of(report.results, report.note)


def outcome_of(results: Sequence[ShaclResult], note: str) -> EngineOutcome:
    """What one engine that ran reports: its rows and the findings DMW builds from them."""
    rows = sorted(_row(result) for result in results)
    return EngineOutcome(tuple(rows), tuple(findings_of(results)), None, note)


def _row(result: ShaclResult) -> ResultRow:
    return (
        result.severity or "",
        result.focus or "",
        result.path_text or "",
        result.value or "",
        result.component or "",
        " | ".join(result.messages),
    )


def shapes_check(shapes: bytes, inference: InferenceMode, name: str = "shapes") -> ShapesCheck:
    return ShapesCheck(name, RdfGraphSource(name=name, turtle=shapes), inference)
