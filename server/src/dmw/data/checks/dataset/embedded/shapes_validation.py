"""A shapes check's RDF work in the embedded adapter: the shapes parsed, the recorded shapes
(DR-3) and the rest validated by the configured SHACL engine (`shacl/validators.py`), and the
engines' pySHACL-shaped results graphs read into the port's plain rows (`ShaclResult`).

A SHACL-SPARQL query naming `SERVICE` is refused before any engine runs (`data/sparql_guard.py`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from rdflib import RDF, SH, BNode, Graph, URIRef
from rdflib.collection import Collection

from dmw.data.checks.dataset.embedded.check_graphs import parse_turtle_graph
from dmw.data.checks.dataset.embedded.shacl.shape_routing import shapes_subgraph, without_shapes
from dmw.data.checks.dataset.ports import ShaclReport, ShaclResult
from dmw.data.checks.outcomes import CheckCannotRun
from dmw.data.sparql_guard import federation_problem
from dmw.kernel.checks import CannotRunReason, InferenceMode

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from rdflib.term import Node

    from dmw.data.checks.dataset.embedded.check_graphs import CheckGraphs
    from dmw.data.checks.dataset.embedded.shacl.validators import ShaclValidator
    from dmw.kernel.checks import RdfGraphSource


def validate_shapes(
    graphs: CheckGraphs,
    validator: ShaclValidator,
    shapes: RdfGraphSource,
    inference: InferenceMode,
    recorded_shapes: Sequence[str],
) -> ShaclReport:
    """Every result, and the validator's note on which engine ran what."""
    try:
        shapes_graph = parse_turtle_graph(shapes)
    except CheckCannotRun as failure:
        raise CheckCannotRun(CannotRunReason.INVALID_SHAPES, failure.message) from failure
    _refuse_federated_queries(shapes_graph)
    recorded = _recorded_shapes(recorded_shapes, shapes_graph)
    if not recorded:
        validation = validator.validate(shapes_graph, graphs, inference)
        return ShaclReport(results_of(validation.results, graphs), validation.note)
    on_recorded = validator.validate(
        shapes_subgraph(shapes_graph, recorded), graphs, InferenceMode.NONE
    )
    rest = validator.validate(without_shapes(shapes_graph, recorded), graphs, inference)
    notes = " ".join(note for note in (rest.note, on_recorded.note) if note)
    return ShaclReport(results_of((*rest.results, *on_recorded.results), graphs), notes)


def _recorded_shapes(recorded_shapes: Sequence[str], shapes: Graph) -> list[URIRef]:
    """The node shapes that judge the recorded graph (DR-3); `INVALID_SHAPES` for one the
    graph lacks, never a rule that silently checks nothing."""
    recorded = [URIRef(iri) for iri in recorded_shapes]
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


def results_of(results: Iterable[Graph], graphs: CheckGraphs) -> tuple[ShaclResult, ...]:
    """Every validation result of pySHACL-shaped results graphs, as a plain row."""
    return tuple(
        _result(results_graph, result, graphs)
        for results_graph in results
        for result in results_graph.subjects(RDF.type, SH.ValidationResult)
    )


def _result(results: Graph, result: Node, graphs: CheckGraphs) -> ShaclResult:
    focus = results.value(result, SH.focusNode)
    path = results.value(result, SH.resultPath)
    value = results.value(result, SH.value)
    component = results.value(result, SH.sourceConstraintComponent)
    severity = results.value(result, SH.resultSeverity)
    involved_asserted = None
    if focus is not None and isinstance(path, URIRef) and value is not None:
        involved_asserted = (focus, path, value) in graphs.asserted
    return ShaclResult(
        focus=focus.n3() if focus is not None else None,
        path_iri=path.n3() if isinstance(path, URIRef) else None,
        path_text=_path_text(results, path) if path is not None else None,
        value=value.n3() if value is not None else None,
        component=str(component) if component is not None else None,
        severity=str(severity) if isinstance(severity, URIRef) else None,
        messages=tuple(
            sorted(str(message) for message in results.objects(result, SH.resultMessage))
        ),
        involved_asserted=involved_asserted,
        focus_is_held=focus is not None and graphs.is_held_node(focus),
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
