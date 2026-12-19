"""The embedded RDF engine: the port's operations (`ports.py`) on rdflib, `reasonable`, pyoxigraph
and the SHACL engine `data.checks.shacl_engine` picks, in the server's own process. It holds no
check rule: those are `check_graphs.py`'s and its neighbours'.

- **Graphs** are kept as rdflib graphs, as lines, or both, each built from the other when first
  needed. A line is the triple printed as Oxigraph prints it, after rdflib's literal
  normalisation, so lines compare equal exactly when the triples do, and a query's answer names a
  term as the lines do.
- **One label space:** a blank node keeps its label from rdflib through lines to the SPARQL store
  (`pyoxigraph.parse` keeps labels; `Store.load` would not).
- **SPARQL** runs read-only in one in-memory Oxigraph store per run, each graph a named graph.
- **SHACL** sees the checked graph as a dataset's default graph and the context graphs named
  (`shacl/`), built once per checked graph.

Every pyoxigraph and `reasonable` object of a run is created here, on the run's engine thread, and
released there: the store by `close` when the run ends, the reasoner when `reason` returns. None is
held at module level or in a stored exception (`native_threads.py`).
"""

from __future__ import annotations

from importlib.metadata import version
from typing import TYPE_CHECKING, Final, final

import pyoxigraph
import reasonable
from rdflib import XSD, BNode, Graph, Literal, URIRef

from dmw.data.checks.dataset.embedded.property_chains import chain_rules
from dmw.data.checks.dataset.embedded.shacl.shape_routing import shapes_subgraph, without_shapes
from dmw.data.checks.dataset.embedded.shacl.validators import (
    library_versions,
    shacl_validator,
)
from dmw.data.checks.dataset.embedded.shapes_data import ShapesData, shacl_rows
from dmw.data.checks.dataset.ports import (
    AskAnswer,
    NotConstruct,
    NotParsed,
    ShapesRun,
    TripleCount,
)
from dmw.data.rdf_answers import SolutionTable

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from rdflib.term import Node

    from dmw.data.checks.dataset.embedded.shacl.validators import ShaclValidator
    from dmw.data.checks.dataset.ports import (
        GraphName,
        QueryAnswer,
        ShapeSelection,
        TripleLine,
    )
    from dmw.data.checks.outcomes import RunBudget
    from dmw.kernel.checks import DerivationRule, RdfGraphSource
    from dmw.kernel.config import ShaclEngineName

type _Triple = tuple[Node, Node, Node]
_N_TRIPLES: Final = pyoxigraph.RdfFormat.N_TRIPLES
_PROBE_SUBJECT: Final = "<urn:dmw:check-run:probe>"


@final
class EmbeddedEngine:
    """Thread-safe: an engine may run several checks at once; each run has its own store."""

    __slots__ = ("_validator",)

    def __init__(self, shacl_engine: ShaclEngineName) -> None:
        self._validator = shacl_validator(shacl_engine)

    @property
    def description(self) -> str:
        versions = (
            *library_versions(self._validator),
            *(f"{name} {version(name)}" for name in ("reasonable", "pyoxigraph", "rdflib")),
        )
        return f"SHACL engine {self._validator.engine}; {', '.join(versions)}"

    def open_run(self, budget: RunBudget) -> EmbeddedRun:  # noqa: ARG002 - each step is short
        return EmbeddedRun(self._validator)


class EmbeddedRun:
    def __init__(self, validator: ShaclValidator) -> None:
        self._validator = validator
        self._graphs: dict[GraphName, Graph] = {}
        self._lines: dict[GraphName, tuple[TripleLine, ...]] = {}
        self._triples: dict[TripleLine, _Triple] = {}
        self._store: pyoxigraph.Store | None = None
        self._in_store: set[GraphName] = set()
        self._shapes_data: dict[tuple[GraphName, tuple[GraphName, ...]], ShapesData] = {}

    def close(self) -> None:
        """Release the SPARQL store and the shapes views now, on this thread."""
        self._store = None
        self._in_store.clear()
        self._shapes_data.clear()

    def load(self, graph: GraphName, source: RdfGraphSource) -> int:
        rdflib_graph = self._graph(graph)
        try:
            rdflib_graph.parse(data=source.turtle, format="turtle")
        except (SyntaxError, ValueError) as error:
            raise NotParsed(str(error)) from error
        self._changed(graph, keep_graph=True)
        return len(rdflib_graph)

    def materialise(self, graph: GraphName, lines: Iterable[TripleLine]) -> None:
        self._changed(graph, keep_graph=False)
        self._lines[graph] = tuple(dict.fromkeys(lines))

    def add(self, graph: GraphName, lines: Iterable[TripleLine]) -> None:
        present = self._lines_of(graph)
        known = set(present)
        added = tuple(line for line in dict.fromkeys(lines) if line not in known)
        if not added:
            return
        store = self._store if graph in self._in_store else None
        self._changed(graph, keep_graph=False, keep_store=store is not None)
        self._lines[graph] = (*present, *added)
        if store is not None:
            self._store_lines(store, graph, added)

    def lines(self, graphs: Sequence[GraphName]) -> tuple[TripleLine, ...]:
        if len(graphs) == 1:
            return self._lines_of(graphs[0])
        return tuple(dict.fromkeys(line for graph in graphs for line in self._lines_of(graph)))

    def reason(self, graphs: Sequence[GraphName]) -> tuple[TripleLine, ...]:
        if len(graphs) == 1:
            reasoned = self._graph(graphs[0])
        else:
            reasoned = Graph(bind_namespaces="none")
            for graph in graphs:
                reasoned += self._graph(graph)
        reasoner = reasonable.PyReasoner()
        reasoner.from_graph(reasoned)
        return tuple(dict.fromkeys(self._line(triple) for triple in reasoner.reason()))

    def engine_rules(self, graph: GraphName) -> tuple[DerivationRule, ...]:
        return chain_rules(self._graph(graph))

    def construct(self, query: str, graphs: Sequence[GraphName]) -> tuple[TripleLine, ...]:
        try:
            answer = self._sparql(graphs).query(
                query, default_graph=[pyoxigraph.NamedNode(g) for g in graphs], named_graphs=[]
            )
        except SyntaxError as error:
            raise NotConstruct(str(error)) from error
        if not isinstance(answer, pyoxigraph.QueryTriples):
            raise NotConstruct(None)
        return tuple(dict.fromkeys(self._line(_rdflib_triple(triple)) for triple in answer))

    def query(
        self, query: str, default: Sequence[GraphName], named: Sequence[GraphName], maximum: int
    ) -> QueryAnswer:
        try:
            answer = self._sparql((*default, *named)).query(
                query,
                default_graph=[pyoxigraph.NamedNode(g) for g in default],
                named_graphs=[pyoxigraph.NamedNode(g) for g in named],
            )
        except SyntaxError as error:
            raise NotParsed(str(error)) from error
        if isinstance(answer, pyoxigraph.QueryBoolean):
            return AskAnswer(value=bool(answer))
        if isinstance(answer, pyoxigraph.QuerySolutions):
            variables = tuple(variable.value for variable in answer.variables)
            rows, truncated = _bounded(
                (tuple(_text(solution[variable]) for variable in variables) for solution in answer),
                maximum,
            )
            return SolutionTable(variables=variables, rows=tuple(rows), truncated=truncated)
        triples, truncated = _bounded((str(triple) for triple in answer), maximum)
        return TripleCount(count=len(triples), truncated=truncated)

    def validate(
        self,
        shapes: GraphName,
        data: GraphName,
        named: Sequence[GraphName],
        selection: ShapeSelection,
    ) -> ShapesRun:
        shapes_graph = self._graph(shapes)
        if selection.only is not None:
            shapes_graph = shapes_subgraph(shapes_graph, [URIRef(s) for s in selection.only])
        elif selection.without:
            shapes_graph = without_shapes(shapes_graph, [URIRef(s) for s in selection.without])
        key = (data, tuple(named))
        view = self._shapes_data.get(key)
        if view is None:
            view = ShapesData(self._graph(data), {name: self._graph(name) for name in named})
            self._shapes_data[key] = view
        validation = self._validator.validate(shapes_graph, view)
        return ShapesRun(shacl_rows(validation.results, self._line), validation.note)

    def turtle(self, graph: GraphName, prefixes_of: GraphName) -> bytes:
        written = Graph(bind_namespaces="none")
        written += self._graph(graph)
        for prefix, namespace in self._graph(prefixes_of).namespaces():
            written.bind(prefix, namespace, override=True)
        return written.serialize(format="turtle", encoding="utf-8")

    def n_triples(self, graph: GraphName) -> tuple[str, ...]:
        written = self._graph(graph).serialize(format="nt", encoding="utf-8")
        return tuple(line for line in written.decode("utf-8").splitlines() if line.strip())

    def term(self, text: str) -> str | None:
        try:
            (quad,) = pyoxigraph.parse(
                f"{_PROBE_SUBJECT} {_PROBE_SUBJECT} {text} .", pyoxigraph.RdfFormat.N_TRIPLES
            )
        except (SyntaxError, ValueError):
            return None
        return str(quad.object)

    def _graph(self, graph: GraphName) -> Graph:
        built = self._graphs.get(graph)
        if built is None:
            built = Graph(bind_namespaces="none")
            for line in self._lines.get(graph, ()):
                built.add(self._triples.get(line) or self._parsed(line))
            self._graphs[graph] = built
        return built

    def _lines_of(self, graph: GraphName) -> tuple[TripleLine, ...]:
        lines = self._lines.get(graph)
        if lines is None:
            triples = self._graphs.get(graph, ())
            lines = tuple(dict.fromkeys(self._line(triple) for triple in triples))
            self._lines[graph] = lines
        return lines

    def _line(self, triple: _Triple) -> TripleLine:
        line = " ".join(str(_oxigraph_term(term)) for term in triple)
        self._triples.setdefault(line, triple)
        return line

    def _parsed(self, line: TripleLine) -> _Triple:
        (quad,) = pyoxigraph.parse(f"{line} .", _N_TRIPLES)
        triple = _rdflib_triple(quad.triple)
        self._triples[line] = triple
        return triple

    def _changed(self, graph: GraphName, *, keep_graph: bool, keep_store: bool = False) -> None:
        """`graph`'s content changed: its other forms and what was built from it go; with
        `keep_store`, the caller brings the store's copy up to date itself."""
        if keep_graph:
            self._lines.pop(graph, None)
        else:
            self._graphs.pop(graph, None)
        if not keep_store and graph in self._in_store and self._store is not None:
            self._store.clear_graph(pyoxigraph.NamedNode(graph))
            self._in_store.discard(graph)
        for key in [key for key in self._shapes_data if graph == key[0] or graph in key[1]]:
            del self._shapes_data[key]

    def _sparql(self, graphs: Iterable[GraphName]) -> pyoxigraph.Store:
        if self._store is None:
            self._store = pyoxigraph.Store()
        for graph in graphs:
            if graph not in self._in_store:
                self._store_lines(self._store, graph, self._lines_of(graph))
                self._in_store.add(graph)
        return self._store

    @staticmethod
    def _store_lines(
        store: pyoxigraph.Store, graph: GraphName, lines: Iterable[TripleLine]
    ) -> None:
        name = pyoxigraph.NamedNode(graph)
        text = "".join(f"{line} .\n" for line in lines)
        store.extend(
            pyoxigraph.Quad(quad.subject, quad.predicate, quad.object, name)
            for quad in pyoxigraph.parse(text, _N_TRIPLES)
        )


def _oxigraph_term(term: Node) -> pyoxigraph.NamedNode | pyoxigraph.BlankNode | pyoxigraph.Literal:
    if isinstance(term, URIRef):
        return pyoxigraph.NamedNode(str(term))
    if isinstance(term, BNode):
        return pyoxigraph.BlankNode(str(term))
    if isinstance(term, Literal):
        if term.language is not None:
            return pyoxigraph.Literal(str(term), language=term.language)
        if term.datatype is not None:
            return pyoxigraph.Literal(str(term), datatype=pyoxigraph.NamedNode(str(term.datatype)))
        return pyoxigraph.Literal(str(term))
    message = f"No RDF term: {term!r}"
    raise TypeError(message)


def _rdflib_triple(triple: pyoxigraph.Triple) -> _Triple:
    return (
        _rdflib_term(triple.subject),
        _rdflib_term(triple.predicate),
        _rdflib_term(triple.object),
    )


def _rdflib_term(term: object) -> Node:
    if isinstance(term, pyoxigraph.NamedNode):
        return URIRef(term.value)
    if isinstance(term, pyoxigraph.BlankNode):
        return BNode(term.value)
    if isinstance(term, pyoxigraph.Literal):
        if term.language is not None:
            return Literal(term.value, lang=term.language)
        if term.datatype.value == str(XSD.string):
            return Literal(term.value)
        return Literal(term.value, datatype=URIRef(term.datatype.value))
    message = f"No RDF term: {term!r}"
    raise TypeError(message)


def _bounded[ValueT](values: Iterable[ValueT], maximum: int) -> tuple[list[ValueT], bool]:
    """At most `maximum` values, and whether more were left."""
    collected: list[ValueT] = []
    for value in values:
        if len(collected) >= maximum:
            return collected, True
        collected.append(value)
    return collected, False


def _text(term: object) -> str | None:
    return None if term is None else str(term)
