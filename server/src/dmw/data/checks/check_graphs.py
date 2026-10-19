"""The graphs one check run works on, each built at most once and only when needed.

- **asserted:** every model and data graph, parsed with rdflib and merged (blank nodes of
  different sources stay apart).
- **closure:** the asserted graph with its OWL 2 RL closure, materialised by `reasonable`.
  Two kinds of bookkeeping triples are dropped, because they hold for everything and would
  trip shapes: `?x rdf:type owl:Thing`, and triples about the W3C vocabularies' own terms.
- **SPARQL store:** an in-memory Oxigraph store with the asserted graph and the closure as
  two named graphs. A query picks its default graph by inference mode, and a finding can
  tell whether a triple was asserted.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pyoxigraph
import reasonable
from rdflib import OWL, RDF, Graph, URIRef

from dmw.data.checks.outcomes import CheckCannotRun
from dmw.kernel.checks import CannotRunReason, InferenceMode

if TYPE_CHECKING:
    from collections.abc import Sequence

    from rdflib.term import Node

    from dmw.data.checks.outcomes import CheckLimits, RunBudget
    from dmw.kernel.checks import RdfGraphSource

type QueryGraph = pyoxigraph.NamedNode | pyoxigraph.BlankNode | pyoxigraph.DefaultGraph
"""A graph a query may read as part of its default graph."""

ASSERTED_GRAPH: Final = pyoxigraph.NamedNode("urn:dmw:check-run:asserted")
CLOSURE_GRAPH: Final = pyoxigraph.NamedNode("urn:dmw:check-run:closure")
_W3C_VOCABULARIES: Final = (
    str(RDF),
    "http://www.w3.org/2000/01/rdf-schema#",
    str(OWL),
    "http://www.w3.org/2001/XMLSchema#",
    "http://www.w3.org/ns/shacl#",
)


def parse_turtle_graph(source: RdfGraphSource, into: Graph | None = None) -> Graph:
    """`source` parsed into `into` (or a new graph); `CheckCannotRun` if it does not parse."""
    graph = into if into is not None else Graph(bind_namespaces="none")
    try:
        graph.parse(data=source.turtle, format="turtle")
    except (SyntaxError, ValueError) as error:
        raise CheckCannotRun(
            CannotRunReason.INVALID_INPUT, f"The graph {source.name} does not parse: {error}"
        ) from error
    return graph


class CheckGraphs:
    def __init__(
        self, sources: Sequence[RdfGraphSource], limits: CheckLimits, budget: RunBudget
    ) -> None:
        self._limits = limits
        self._budget = budget
        self.asserted = Graph(bind_namespaces="none")
        for source in sources:
            parse_turtle_graph(source, into=self.asserted)
            if len(self.asserted) > limits.maximum_input_triples:
                raise CheckCannotRun(
                    CannotRunReason.INPUT_TOO_LARGE,
                    f"The model and data hold more than {limits.maximum_input_triples} "
                    "triples (data.checks.maximum_input_triples).",
                )
        self._closure: Graph | None = None
        self._closure_failure: CheckCannotRun | None = None
        self._store: pyoxigraph.Store | None = None
        self._store_has_closure = False

    @property
    def closure_triple_count(self) -> int | None:
        return len(self._closure) if self._closure is not None else None

    def graph_for(self, inference: InferenceMode) -> Graph:
        return self.asserted if inference is InferenceMode.NONE else self.closure()

    def closure(self) -> Graph:
        """The OWL 2 RL closure, computed on first use. A closure that could not be built
        fails every later caller the same way."""
        if self._closure_failure is not None:
            raise self._closure_failure
        if self._closure is None:
            self._budget.require_time()
            try:
                self._closure = self._materialised_closure()
            except CheckCannotRun as failure:
                self._closure_failure = failure
                raise
        return self._closure

    def sparql_graphs(self, inference: InferenceMode) -> list[QueryGraph]:
        """The named graphs a query in this mode reads, loaded into the store if needed."""
        store = self.sparql_store()
        if inference is InferenceMode.NONE:
            return [ASSERTED_GRAPH]
        if not self._store_has_closure:
            store.load(
                self.closure().serialize(format="nt", encoding="utf-8"),
                pyoxigraph.RdfFormat.N_TRIPLES,
                to_graph=CLOSURE_GRAPH,
            )
            self._store_has_closure = True
        return [CLOSURE_GRAPH]

    def sparql_store(self) -> pyoxigraph.Store:
        if self._store is None:
            self._store = pyoxigraph.Store()
            self._store.load(
                self.asserted.serialize(format="nt", encoding="utf-8"),
                pyoxigraph.RdfFormat.N_TRIPLES,
                to_graph=ASSERTED_GRAPH,
            )
        return self._store

    def is_asserted(self, triple: pyoxigraph.Triple) -> bool:
        return (
            pyoxigraph.Quad(triple.subject, triple.predicate, triple.object, ASSERTED_GRAPH)
            in self.sparql_store()
        )

    def _materialised_closure(self) -> Graph:
        reasoner = reasonable.PyReasoner()
        reasoner.from_graph(self.asserted)
        triples = reasoner.reason()
        if len(triples) > self._limits.maximum_inferred_triples:
            raise CheckCannotRun(
                CannotRunReason.INFERENCE_TOO_LARGE,
                f"The OWL 2 RL closure holds more than {self._limits.maximum_inferred_triples} "
                "triples (data.checks.maximum_inferred_triples).",
            )
        closure = Graph(bind_namespaces="none")
        for triple in triples:
            if triple in self.asserted or not _is_bookkeeping(triple):
                closure.add(triple)
        return closure


def _is_bookkeeping(triple: tuple[Node, Node, Node]) -> bool:
    subject, predicate, object_ = triple
    if predicate == RDF.type and object_ == OWL.Thing:
        return True
    return isinstance(subject, URIRef) and str(subject).startswith(_W3C_VOCABULARIES)
