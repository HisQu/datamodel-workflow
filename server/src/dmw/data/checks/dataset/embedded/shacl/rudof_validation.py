"""rudof (Rust) on the shapes `shape_routing.py` gives it, with pySHACL's report shape.

rudof renumbers blank nodes in its report, so a finding could not name its focus node.
The checked graph's blank nodes therefore reach rudof as IRIs under a prefix unique to
the call, and the report maps them back. Routing keeps every constraint that could tell a
blank node from an IRI (`sh:nodeKind`, string constraints, SPARQL) away from rudof.

rudof's report adds its own default message beside the shape's `sh:message`; only the
shape's own message is kept, as pySHACL reports it. A result that carries none of the
shapes' messages is a departure the routing did not foresee: `RudofDeparture`, and the
caller runs pySHACL instead.

`pyrudof` is an optional dependency (`dmw[rudof]`); only this module imports it, and only
when the configured engine is rudof. Its objects live inside one call, on the engine thread.
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

import pyoxigraph
import pyrudof
from rdflib import RDF, SH, BNode, Graph, URIRef

from dmw.data.checks.dataset.embedded.shacl.shape_routing import (
    route_shapes,
    shapes_subgraph,
    without_shapes,
)
from dmw.data.checks.dataset.embedded.shacl.validators import (
    ShapesValidation,
    native_pyshacl_results,
    with_native_literals,
)
from dmw.kernel.config import ShaclEngineName

if TYPE_CHECKING:
    from rdflib.term import Node

    from dmw.data.checks.dataset.embedded.check_graphs import CheckGraphs
    from dmw.kernel.checks import InferenceMode

_BLANK_NODE_PREFIX: Final = "urn:dmw:check-run:{run}:blank-node:"
_logger: Final = logging.getLogger(__name__)


class RudofDeparture(Exception):  # noqa: N818 - an outcome: pySHACL runs instead
    """rudof failed, or its report does not have the form the routing promised."""


@final
@dataclass(frozen=True, slots=True)
class RudofValidator:
    """rudof for the shapes routed to it, pySHACL on Oxigraph for the rest."""

    engine: ShaclEngineName = ShaclEngineName.RUDOF
    libraries: tuple[str, ...] = ("pyrudof", "pyshacl")

    def validate(
        self, shapes: Graph, graphs: CheckGraphs, inference: InferenceMode
    ) -> ShapesValidation:
        routing = route_shapes(shapes)
        if not routing.rudof:
            return ShapesValidation(
                (native_pyshacl_results(shapes, graphs, inference),),
                note=_note(0, len(routing.pyshacl), routing.reasons()),
            )
        try:
            rudof_graph = rudof_results(
                graphs.graph_for(inference), shapes_subgraph(shapes, routing.rudof)
            )
        except RudofDeparture as departure:
            _logger.warning("rudof failed on a shapes check; pySHACL ran it: %s", departure)
            return ShapesValidation(
                (native_pyshacl_results(shapes, graphs, inference),),
                note=" rudof failed on its shapes, so pySHACL ran every shape.",
            )
        rest = native_pyshacl_results(without_shapes(shapes, routing.rudof), graphs, inference)
        return ShapesValidation(
            (with_native_literals(rudof_graph, graphs, inference), rest),
            note=_note(len(routing.rudof), len(routing.pyshacl), routing.reasons()),
        )


def _note(on_rudof: int, on_pyshacl: int, reasons: list[str]) -> str:
    note = f" rudof ran {on_rudof} of {on_rudof + on_pyshacl} shapes"
    if on_pyshacl:
        note += f"; pySHACL ran {on_pyshacl} ({', '.join(reasons)})"
    return note + "."


def rudof_results(checked: Graph, shapes: Graph) -> Graph:
    """The validation results as pySHACL writes them: one `sh:ValidationResult` per
    finding, with focus node, path, value, severity, component and message."""
    prefix = _BLANK_NODE_PREFIX.format(run=uuid.uuid4().hex)
    try:
        report = _rudof_report(checked, shapes, prefix)
    except pyrudof.RudofError as error:
        raise RudofDeparture(str(error)) from error
    declared = frozenset(shapes.objects(None, SH.message))
    return _with_checked_terms(report, prefix, declared)


def _rudof_report(checked: Graph, shapes: Graph, prefix: str) -> Graph:
    rudof = pyrudof.Rudof(pyrudof.RudofConfig())
    rudof.read_data(
        _named_blank_nodes(checked, prefix),
        format=pyrudof.RDFFormat.NTriples,
        reader_mode=pyrudof.ReaderMode.Strict,
    )
    rudof.read_shacl(
        shapes.serialize(format="turtle", encoding="utf-8").decode(),
        reader_mode=pyrudof.ReaderMode.Strict,
    )
    # The SPARQL mode follows rdfs:subClassOf for class targets, as SHACL asks; 0.3.29's
    # native mode does not.
    rudof.validate_shacl(pyrudof.ShaclValidationMode.Sparql)
    report = Graph(bind_namespaces="none")
    report.parse(
        data=rudof.serialize_shacl_validation_results(pyrudof.ResultShaclValidationFormat.NTriples),
        format="nt",
    )
    return report


def _named_blank_nodes(checked: Graph, prefix: str) -> str:
    """The graph as N-Triples, each blank node an IRI under `prefix`."""

    def named(term: pyoxigraph.NamedNode | pyoxigraph.BlankNode) -> pyoxigraph.NamedNode:
        if isinstance(term, pyoxigraph.BlankNode):
            return pyoxigraph.NamedNode(prefix + term.value)
        return term

    quads = pyoxigraph.parse(
        checked.serialize(format="nt", encoding="utf-8"), pyoxigraph.RdfFormat.N_TRIPLES
    )
    triples = (
        pyoxigraph.Triple(
            named(quad.subject),
            quad.predicate,
            quad.object if isinstance(quad.object, pyoxigraph.Literal) else named(quad.object),
        )
        for quad in quads
    )
    serialized = pyoxigraph.serialize(triples, format=pyoxigraph.RdfFormat.N_TRIPLES)
    return serialized.decode() if serialized is not None else ""


def _with_checked_terms(report: Graph, prefix: str, declared: frozenset[Node]) -> Graph:
    results = Graph(bind_namespaces="none")
    for result in report.subjects(RDF.type, SH.ValidationResult):
        if not any(m in declared for m in report.objects(result, SH.resultMessage)):
            message = "A rudof result carries none of the shapes' messages."
            raise RudofDeparture(message)
        for predicate, object_ in report.predicate_objects(result):
            if predicate == SH.resultMessage and object_ not in declared:
                continue
            if predicate == SH.sourceShape:
                continue
            results.add((result, predicate, _checked_term(object_, prefix)))
    return results


def _checked_term(term: Node, prefix: str) -> Node:
    if isinstance(term, URIRef) and str(term).startswith(prefix):
        return BNode(str(term).removeprefix(prefix))
    return term
