"""The graphs one check run works on, each built at most once and only when needed.

- **asserted:** every model and data graph, parsed with rdflib and merged (blank nodes of
  different sources stay apart).
- **closure:** the asserted graph with its OWL 2 RL closure, materialised by `reasonable`,
  and with what its property chains and the run's derivation rules add, reasoned on again
  until nothing is new (`property_chains.py`, `derivation.py`, DR-1). Two kinds of
  bookkeeping triples are dropped, because they hold for everything and would trip shapes:
  `?x rdf:type owl:Thing`, and triples about the W3C vocabularies' own terms.
- **held vocabularies** (`CheckRequest.held`, package held-imports): parsed apart from the
  asserted graph and reasoned on with it, so the closure holds their axioms and what follows
  from them; the closure the checks read leaves out what they hold or entail alone, with the
  run's derivation rules (an asserted triple stays), and the consistency checks read the
  whole of it. A shape's finding about a node only they state is dropped (`is_held_node`), so
  no target reaches them. Checks may read them as a context graph, `HELD_GRAPH_IRI`. A run
  gets them, with their own closure, from `held_graphs.HeldVocabularyCache`.
- **SPARQL store:** an in-memory Oxigraph store with the asserted graph and the closure as
  two named graphs. A query picks its default graph by inference mode, and a finding can
  tell whether a triple was asserted.
- **context graphs** (checks.md TA-2): named graphs checks may read with `GRAPH <iri>` but
  never check. They are parsed apart from the asserted graph, so the closure leaves them
  out; shapes see them through a dataset whose default graph is the checked graph, and
  queries through the store, as named graphs.
- **Oxigraph shapes graph** (`pyshacl_oxigraph`): the checked graph and the context graphs
  in an Oxigraph store pySHACL validates (`shacl/oxigraph_dataset.py`); built once per
  inference mode, released with the SPARQL store.

Every pyoxigraph and `reasonable` object of a run is created here, on the run's engine
thread, and released there: the store by `close` when the run ends, the reasoner when
`_owl_2_rl_triples` returns. None is held at module level or in a stored exception, so no
reference cycle can carry one to the garbage collector on another thread
(`native_threads.py`).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, Self

import pyoxigraph
import reasonable
from rdflib import OWL, RDF, BNode, Dataset, Graph, URIRef
from rdflib.namespace import NamespaceManager

from dmw.data.checks.dataset.embedded.derivation import (
    MAXIMUM_DERIVATION_ROUNDS,
    no_fixpoint,
    rule_triples,
)
from dmw.data.checks.dataset.embedded.property_chains import chain_rules
from dmw.data.checks.dataset.embedded.shacl.oxigraph_dataset import checked_oxigraph_dataset
from dmw.data.checks.outcomes import CheckCannotRun
from dmw.kernel.checks import HELD_GRAPH_IRI, CannotRunReason, InferenceMode

if TYPE_CHECKING:
    from collections.abc import Sequence
    from types import TracebackType

    from rdflib.term import Node

    from dmw.data.checks.outcomes import CheckLimits, RunBudget
    from dmw.kernel.checks import ContextGraph, DerivationRule, RdfGraphSource

type QueryGraph = pyoxigraph.NamedNode | pyoxigraph.BlankNode | pyoxigraph.DefaultGraph
"""A graph a query may read as part of its default graph."""

ASSERTED_GRAPH_IRI: Final = "urn:dmw:check-run:asserted"
CLOSURE_GRAPH_IRI: Final = "urn:dmw:check-run:closure"
REASONED_GRAPH_IRI: Final = "urn:dmw:check-run:reasoned"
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


class _ContextDataset(Dataset):
    """The checked graph as the default graph, the context graphs named.

    pySHACL sets `default_union` on a dataset so that it validates the union of its graphs;
    here it stays off, so shapes target, and plain patterns match, the checked graph only.
    With `prefixes`, it resolves those alone, as the checked graph would by itself.
    """

    def __init__(
        self,
        checked: Graph,
        context: dict[str, Graph],
        prefixes: Sequence[tuple[str, URIRef]] | None = None,
    ) -> None:
        super().__init__(default_union=False)
        if prefixes is not None:
            self.namespace_manager = NamespaceManager(self, bind_namespaces="none")
            for prefix, namespace in prefixes:
                self.bind(prefix, namespace, override=True, replace=True)
        default = self.graph(self.default_graph.identifier)
        for triple in checked:
            default.add(triple)
        for iri, graph in context.items():
            named = self.graph(URIRef(iri))
            for triple in graph:
                named.add(triple)

    @property  # type: ignore[explicit-override]  # mypy misses @override on properties
    def default_union(self) -> bool:
        return False

    @default_union.setter
    def default_union(self, value: bool) -> None:
        """Ignored: the context graphs are never part of the checked graph."""

    @property  # type: ignore[explicit-override]  # as default_union
    def default_context(self) -> Graph:
        """rdflib 7.6's own `triples` reads this deprecated name when `default_union` is off,
        and warns; it is the default graph."""
        default: Graph = self.default_graph
        return default

    @default_context.setter
    def default_context(self, value: Graph) -> None:
        self.default_graph = value


@dataclass(frozen=True, slots=True)
class HeldVocabularies:
    """Held vocabularies as one parsed graph and what they hold and entail alone. A run
    reasons on this very graph, so the blank nodes of both are the same nodes."""

    graph: Graph
    closure: frozenset[tuple[Node, Node, Node]]
    subjects: frozenset[Node]
    """The nodes they state something about."""


class CheckGraphs:
    """Use as a context manager: leaving it releases the run's native objects."""

    def __init__(  # noqa: PLR0913 - the graphs and what the run reasons on with them
        self,
        sources: Sequence[RdfGraphSource],
        limits: CheckLimits,
        budget: RunBudget,
        context_graphs: Sequence[ContextGraph] = (),
        derivation_rules: Sequence[DerivationRule] = (),
        *,
        held: HeldVocabularies | None = None,
    ) -> None:
        self._limits = limits
        self._budget = budget
        self._derivation_rules = tuple(derivation_rules)
        self._held = held
        held_count = 0 if held is None else len(held.graph)
        self.asserted = Graph(bind_namespaces="none")
        for source in sources:
            parse_turtle_graph(source, into=self.asserted)
            _require_within_input_limit(len(self.asserted) + held_count, limits)
        self.context: dict[str, Graph] = {} if held is None else {HELD_GRAPH_IRI: held.graph}
        triple_count = len(self.asserted) + held_count
        for context_graph in context_graphs:
            if context_graph.iri == HELD_GRAPH_IRI:
                raise CheckCannotRun(
                    CannotRunReason.INVALID_INPUT,
                    f"The context graph name {HELD_GRAPH_IRI} is the held vocabularies'.",
                )
            if context_graph.problem is not None:
                raise CheckCannotRun(
                    CannotRunReason.INVALID_INPUT,
                    f"The context graph {context_graph.iri} cannot be built: "
                    f"{context_graph.problem}",
                )
            graph = self.context.setdefault(context_graph.iri, Graph(bind_namespaces="none"))
            for source in context_graph.sources:
                before = len(graph)
                parse_turtle_graph(source, into=graph)
                triple_count += len(graph) - before
                _require_within_input_limit(triple_count, limits)
        self._shapes_graphs: dict[InferenceMode, Graph] = {}
        self._oxigraph_shapes_graphs: dict[InferenceMode, Graph] = {}
        self._reasoned: Graph | None = None
        self._closure: Graph | None = None
        # The reason and message only: a stored exception would keep its traceback's
        # frames, and with them this object, in a reference cycle.
        self._closure_failure: tuple[CannotRunReason, str] | None = None
        self._store: pyoxigraph.Store | None = None
        self._store_has_closure = False
        self._store_has_reasoned = False

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exception_type: type[BaseException] | None,
        exception: BaseException | None,
        exception_traceback: TracebackType | None,
    ) -> None:
        self.close()

    def close(self) -> None:
        """Release the SPARQL store and the Oxigraph shapes graphs now, on this thread."""
        self._store = None
        self._store_has_closure = False
        self._store_has_reasoned = False
        self._shapes_graphs.clear()
        self._oxigraph_shapes_graphs.clear()

    @property
    def closure_triple_count(self) -> int | None:
        return len(self._reasoned) if self._reasoned is not None else None

    def graph_for(self, inference: InferenceMode) -> Graph:
        return self.asserted if inference is InferenceMode.NONE else self.closure()

    def shapes_graph_for(self, inference: InferenceMode) -> Graph:
        """The graph shapes validate: the checked graph as a dataset's default graph, with the
        context graphs beside it as named graphs, so a query may name a graph even in a run
        without any (rdflib answers `GRAPH` only on a dataset). Without context graphs, it
        resolves the checked graph's own prefixes, as the graph alone did. Built once per
        inference mode."""
        checked = self.graph_for(inference)
        graph = self._shapes_graphs.get(inference)
        if graph is None:
            graph = _ContextDataset(
                checked, self.context, None if self.context else tuple(checked.namespaces())
            )
            self._shapes_graphs[inference] = graph
        return graph

    def oxigraph_shapes_graph_for(self, inference: InferenceMode) -> Graph:
        """The checked graph as an Oxigraph store's default graph, the context graphs named,
        for pySHACL's Oxigraph backend. Built once per inference mode."""
        graph = self._oxigraph_shapes_graphs.get(inference)
        if graph is None:
            graph = checked_oxigraph_dataset(
                self.graph_for(inference), self.context, self._shapes_graph_prefixes(inference)
            )
            self._oxigraph_shapes_graphs[inference] = graph
        return graph

    def _shapes_graph_prefixes(self, inference: InferenceMode) -> dict[str, str]:
        """The prefixes rdflib resolves in the graph `shapes_graph_for` gives: the checked
        graph's own, or a context dataset's (an empty one has the same)."""
        source = (
            _ContextDataset(Graph(bind_namespaces="none"), {})
            if self.context
            else self.graph_for(inference)
        )
        return {prefix: str(namespace) for prefix, namespace in source.namespaces()}

    def is_held_node(self, node: Node) -> bool:
        """Whether only the held vocabularies state something about `node`: no shape of the
        run judges it, whatever target reached it."""
        return (
            self._held is not None
            and node in self._held.subjects
            and next(self.asserted.triples((node, None, None)), None) is None
        )

    def context_graph_nodes(self) -> list[pyoxigraph.NamedNode | pyoxigraph.BlankNode]:
        """The context graphs a query may name (they are in the store)."""
        return [pyoxigraph.NamedNode(iri) for iri in self.context]

    def reasoned(self) -> Graph:
        """The OWL 2 RL closure of the checked graphs with the held vocabularies, computed on
        first use. A closure that could not be built fails every later caller the same way."""
        if self._closure_failure is not None:
            raise CheckCannotRun(*self._closure_failure)
        if self._reasoned is None:
            self._budget.require_time()
            try:
                self._reasoned = self._materialised_closure()
            except CheckCannotRun as failure:
                self._closure_failure = (failure.reason, failure.message)
                raise
        return self._reasoned

    def closure(self) -> Graph:
        """The closure the checks read: `reasoned`, less what the held vocabularies hold or
        entail alone; an asserted triple stays. Without held vocabularies, all of it."""
        if self._closure is None:
            reasoned = self.reasoned()
            if self._held is None:
                self._closure = reasoned
            else:
                theirs = self._held.closure
                checked = Graph(bind_namespaces="none")
                for triple in reasoned:
                    if triple not in theirs or triple in self.asserted:
                        checked.add(triple)
                self._closure = checked
        return self._closure

    def closure_turtle(self) -> bytes:
        """The closure as Turtle with the asserted graph's prefixes: the asserted triples and
        what reasoning adds, as ordinary triples."""
        closure = self.closure()
        for prefix, namespace in self.asserted.namespaces():
            closure.bind(prefix, namespace, override=True)
        return closure.serialize(format="turtle", encoding="utf-8")

    def derived_n_triples(self, data: Sequence[RdfGraphSource]) -> bytes:
        """The derived graph of `data` (DR-2): the closure's triples that are not asserted,
        about an IRI that `data` describes or only a rule names, never about a term the data
        model describes; as sorted N-Triples, so equal inputs give equal bytes. A triple with
        a blank node is left out: its label changes with every parse, and outside this run
        nothing names it (extraction data has none, K-9; the data model's restrictions do)."""
        described = Graph(bind_namespaces="none")
        for source in data:
            parse_turtle_graph(source, into=described)
        modelled = set(self.asserted.subjects()) - set(described.subjects())
        derived = Graph(bind_namespaces="none")
        for triple in self.closure():
            subject, _, object_ = triple
            if (
                isinstance(subject, URIRef)
                and not isinstance(object_, BNode)
                and subject not in modelled
                and triple not in self.asserted
            ):
                derived.add(triple)
        lines = derived.serialize(format="nt", encoding="utf-8").splitlines(keepends=True)
        return b"".join(sorted(line for line in lines if line.strip()))

    def sparql_graphs(self, inference: InferenceMode) -> list[QueryGraph]:
        """The named graphs a query in this mode reads, loaded into the store if needed."""
        store = self.sparql_store()
        if inference is InferenceMode.NONE:
            return [pyoxigraph.NamedNode(ASSERTED_GRAPH_IRI)]
        closure_graph = pyoxigraph.NamedNode(CLOSURE_GRAPH_IRI)
        if not self._store_has_closure:
            store.load(
                self.closure().serialize(format="nt", encoding="utf-8"),
                pyoxigraph.RdfFormat.N_TRIPLES,
                to_graph=closure_graph,
            )
            self._store_has_closure = True
        return [closure_graph]

    def reasoning_graphs(self) -> list[QueryGraph]:
        """The named graph the consistency checks read: the whole closure, the held
        vocabularies' axioms included, so a contradiction with them is found."""
        if self._held is None:
            return self.sparql_graphs(InferenceMode.OWL_2_RL)
        store = self.sparql_store()
        reasoned_graph = pyoxigraph.NamedNode(REASONED_GRAPH_IRI)
        if not self._store_has_reasoned:
            store.load(
                self.reasoned().serialize(format="nt", encoding="utf-8"),
                pyoxigraph.RdfFormat.N_TRIPLES,
                to_graph=reasoned_graph,
            )
            self._store_has_reasoned = True
        return [reasoned_graph]

    def sparql_store(self) -> pyoxigraph.Store:
        if self._store is None:
            self._store = pyoxigraph.Store()
            self._store.load(
                self.asserted.serialize(format="nt", encoding="utf-8"),
                pyoxigraph.RdfFormat.N_TRIPLES,
                to_graph=pyoxigraph.NamedNode(ASSERTED_GRAPH_IRI),
            )
            for iri, graph in self.context.items():
                self._store.load(
                    graph.serialize(format="nt", encoding="utf-8"),
                    pyoxigraph.RdfFormat.N_TRIPLES,
                    to_graph=pyoxigraph.NamedNode(iri),
                )
        return self._store

    def is_asserted(self, triple: str) -> bool:
        """`triple`: one N-Triples triple without its final ` .`, its blank nodes labelled as
        the store's answers label them."""
        (parsed,) = pyoxigraph.parse(f"{triple} .", pyoxigraph.RdfFormat.N_TRIPLES)
        asserted_graph = pyoxigraph.NamedNode(ASSERTED_GRAPH_IRI)
        return (
            pyoxigraph.Quad(parsed.subject, parsed.predicate, parsed.object, asserted_graph)
            in self.sparql_store()
        )

    def _materialised_closure(self) -> Graph:
        """The OWL 2 RL closure, with what its property chains and the derivation rules add
        and their consequences (DR-1). Within a round the chains run until they settle,
        so a recursive chain over a long path takes one round, not one per step. The held
        vocabularies are reasoned on with the checked graphs."""
        reasoned = self.asserted if self._held is None else self.asserted + self._held.graph
        for _ in range(MAXIMUM_DERIVATION_ROUNDS):
            closure = self._owl_2_rl_closure(reasoned)
            added = Graph(bind_namespaces="none")
            if chains := chain_rules(closure):
                added = rule_triples(
                    closure, chains, self._budget, settle=self._require_within_inferred_limit
                )
            if self._derivation_rules:
                base = closure + added if len(added) else closure
                added += rule_triples(base, self._derivation_rules, self._budget)
            added -= closure
            if not added:
                return closure
            self._require_within_inferred_limit(len(closure) + len(added))
            self._budget.require_time()
            reasoned = closure + added
        raise no_fixpoint(MAXIMUM_DERIVATION_ROUNDS)

    def _require_within_inferred_limit(self, triple_count: int) -> None:
        if triple_count > self._limits.maximum_inferred_triples:
            raise CheckCannotRun(
                CannotRunReason.INFERENCE_TOO_LARGE,
                f"The OWL 2 RL closure holds more than {self._limits.maximum_inferred_triples} "
                "triples (data.checks.maximum_inferred_triples).",
            )

    def _owl_2_rl_closure(self, graph: Graph) -> Graph:
        triples = _owl_2_rl_triples(graph)
        self._require_within_inferred_limit(len(triples))
        closure = Graph(bind_namespaces="none")
        for triple in triples:
            if triple in graph or not _is_bookkeeping(triple):
                closure.add(triple)
        return closure


def _require_within_input_limit(triple_count: int, limits: CheckLimits) -> None:
    if triple_count > limits.maximum_input_triples:
        raise CheckCannotRun(
            CannotRunReason.INPUT_TOO_LARGE,
            f"The data model, instance data and context graphs hold more than "
            f"{limits.maximum_input_triples} triples (data.checks.maximum_input_triples).",
        )


def _owl_2_rl_triples(asserted: Graph) -> list[tuple[Node, Node, Node]]:
    """The closure's triples as rdflib terms; the reasoner is freed when this returns."""
    reasoner = reasonable.PyReasoner()
    reasoner.from_graph(asserted)
    return reasoner.reason()


def _is_bookkeeping(triple: tuple[Node, Node, Node]) -> bool:
    subject, predicate, object_ = triple
    if predicate == RDF.type and object_ == OWL.Thing:
        return True
    return isinstance(subject, URIRef) and str(subject).startswith(_W3C_VOCABULARIES)
