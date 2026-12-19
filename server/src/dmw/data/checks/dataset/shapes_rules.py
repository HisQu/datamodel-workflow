"""A shapes check's rules, over the engine port: the shapes refused when they do not parse, name
`SERVICE` in a SHACL-SPARQL query, or lack a node shape they name as judging the recorded graph;
the recorded shapes (DR-3) on the asserted graph and the rest in the check's inference mode; and
each result told whether its triple is asserted and whether its focus is a node only the held
vocabularies state something about.
"""

from __future__ import annotations

import sys
from dataclasses import replace
from typing import TYPE_CHECKING, Final

from dmw.data.checks.dataset.ports import NotParsed, ShaclReport, ShapeSelection
from dmw.data.checks.dataset.triple_lines import literal_lexical
from dmw.data.checks.outcomes import CheckCannotRun
from dmw.data.rdf_answers import SolutionTable
from dmw.data.sparql_guard import federation_problem
from dmw.kernel.checks import CannotRunReason, InferenceMode

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.data.checks.dataset.check_graphs import CheckGraphs
    from dmw.data.checks.dataset.ports import (
        EngineRun,
        GraphName,
        ShaclResult,
        ShaclRow,
        ShapesRun,
    )
    from dmw.kernel.checks import RdfGraphSource

_SH: Final = "http://www.w3.org/ns/shacl#"
_SPARQL_PREDICATES: Final = ("select", "ask", "construct")


def validate_shapes(
    graphs: CheckGraphs,
    run: EngineRun,
    shapes: RdfGraphSource,
    inference: InferenceMode,
    recorded_shapes: Sequence[str],
) -> ShaclReport:
    """Every result, and the engine's note on which engine ran what."""
    shapes_graph = graphs.scratch_graph()
    try:
        try:
            run.load(shapes_graph, shapes)
        except NotParsed as failure:
            raise CheckCannotRun(
                CannotRunReason.INVALID_SHAPES,
                f"The graph {shapes.name} does not parse: {failure.syntax}",
            ) from None
        _refuse_federated_queries(run, shapes_graph)
        _require_recorded_shapes(run, shapes_graph, recorded_shapes)
        if not recorded_shapes:
            validation = _validate(graphs, run, shapes_graph, inference, ShapeSelection())
            return ShaclReport(_results(graphs, validation.rows), validation.note)
        recorded = tuple(recorded_shapes)
        on_recorded = _validate(
            graphs, run, shapes_graph, InferenceMode.NONE, ShapeSelection(only=recorded)
        )
        rest = _validate(graphs, run, shapes_graph, inference, ShapeSelection(without=recorded))
        notes = " ".join(note for note in (rest.note, on_recorded.note) if note)
        return ShaclReport(_results(graphs, (*rest.rows, *on_recorded.rows)), notes)
    finally:
        run.materialise(shapes_graph, ())


def _validate(
    graphs: CheckGraphs,
    run: EngineRun,
    shapes_graph: GraphName,
    inference: InferenceMode,
    selection: ShapeSelection,
) -> ShapesRun:
    return run.validate(shapes_graph, graphs.graph_for(inference), graphs.context, selection)


def _results(graphs: CheckGraphs, rows: Sequence[ShaclRow]) -> tuple[ShaclResult, ...]:
    asserted = graphs.asserted_lines() if rows else frozenset()
    return tuple(
        replace(
            row.result,
            involved_asserted=None if row.involved is None else row.involved in asserted,
            focus_is_held=row.result.focus is not None and graphs.is_held_node(row.result.focus),
        )
        for row in rows
    )


def _refuse_federated_queries(run: EngineRun, shapes_graph: GraphName) -> None:
    """SHACL-SPARQL runs in the engine, which would follow `SERVICE`. Queries are judged in the
    order `sh:select`, `sh:ask`, `sh:construct`."""
    answer = run.query(
        "SELECT ?kind ?query WHERE { VALUES ?kind { "
        + " ".join(f"<{_SH}{kind}>" for kind in _SPARQL_PREDICATES)
        + " } ?constraint ?kind ?query }",
        (shapes_graph,),
        (),
        sys.maxsize,
    )
    if not isinstance(answer, SolutionTable):
        raise CheckCannotRun(
            CannotRunReason.ENGINE_FAILED, "A SELECT query on the shapes gave no solutions."
        )
    order = {f"<{_SH}{kind}>": position for position, kind in enumerate(_SPARQL_PREDICATES)}
    for kind, term in sorted(answer.rows, key=lambda row: order.get(row[0] or "", len(order))):
        if term is None or kind is None:
            continue
        text = literal_lexical(term)
        problem = federation_problem(term if text is None else text, "A SHACL-SPARQL query")
        if problem is not None:
            raise CheckCannotRun(CannotRunReason.INVALID_SHAPES, problem)


def _require_recorded_shapes(
    run: EngineRun, shapes_graph: GraphName, recorded_shapes: Sequence[str]
) -> None:
    """The node shapes that judge the recorded graph (DR-3); `INVALID_SHAPES` for one the
    graph lacks, never a rule that silently checks nothing."""
    if not recorded_shapes:
        return
    answer = run.query(
        f"SELECT ?shape WHERE {{ ?shape a <{_SH}NodeShape> }}", (shapes_graph,), (), sys.maxsize
    )
    if not isinstance(answer, SolutionTable):
        raise CheckCannotRun(
            CannotRunReason.ENGINE_FAILED, "A SELECT query on the shapes gave no solutions."
        )
    declared = {row[0] for row in answer.rows}
    missing = [shape for shape in recorded_shapes if f"<{shape}>" not in declared]
    if missing:
        raise CheckCannotRun(
            CannotRunReason.INVALID_SHAPES,
            f"The shapes name {', '.join(missing)} as judging the recorded graph, but declare "
            "no such node shape.",
        )
