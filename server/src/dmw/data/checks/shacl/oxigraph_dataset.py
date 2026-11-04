"""The graph pySHACL validates when its SPARQL runs on Oxigraph (`pyshacl_oxigraph`).

pySHACL ships an Oxigraph-backed data graph; its SHACL-SPARQL queries then run in
Oxigraph, not in rdflib's Python evaluator. Three guards keep the findings what rdflib's
path gives, and one keeps their cost apart from the graph's size:

- **Only the checked graph is checked.** The checked triples go into the store's default
  graph, the context graphs (checks.md TA-2) into named graphs, and the default graph is
  never the union: pySHACL switches `default_union` on for datasets, which would make
  context nodes targets and let plain patterns see context triples. The switch is
  ignored here.
- **Prefixes as rdflib resolves them.** pySHACL writes a shape's `sh:prefixes` into the
  query text; any other prefix rdflib takes from the graph it queries, and Oxigraph would
  take from pySHACL's own bindings. So the store resolves exactly the prefixes the rdflib
  path would have: a shape that leans on the data's prefixes runs, or fails, alike.
- **Blank nodes keep their labels.** `Store.load` renames blank nodes; `pyoxigraph.parse`
  keeps them, so a finding's focus node and its involved triples name the blank nodes of
  the run's rdflib graphs.
- **A result reads none of the graph.** pySHACL asks the data graph's truth value for every
  result it writes (`datagraph or sg`); Python would answer with pySHACL's `len()`, which
  counts every triple of the store. The store answers whether it holds one instead.

Like every pyoxigraph object of a run, the store is created, used and released on the
run's engine thread (`check_graphs.py`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, override

import pyoxigraph
from pyshacl.graph_abstraction import OxigraphDataGraph

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping

    from rdflib import Graph


type _Term = pyoxigraph.NamedNode | pyoxigraph.BlankNode | pyoxigraph.Literal | pyoxigraph.Triple


class CheckedDefaultGraph(OxigraphDataGraph):
    """An Oxigraph data graph whose default graph is never the union of its graphs."""

    def __init__(self, store: pyoxigraph.Store, prefixes: Mapping[str, str]) -> None:
        super().__init__(store)
        self.rdflib_prefixes = dict(prefixes)

    def __bool__(self) -> bool:
        """Whether the store holds a triple in any graph, as `len()` answers, uncounted."""
        return bool(self.impl)

    @property  # type: ignore[explicit-override]  # mypy misses @override on properties
    def default_union(self) -> bool:
        return False

    @default_union.setter
    def default_union(self, value: bool) -> None:
        """Ignored: the context graphs are never part of the checked graph."""

    @override
    def query_oxigraph(
        self,
        query_object: str,
        initNs: Mapping[str, object] | None = None,
        initBindings: Mapping[str, _Term] | None = None,
        **kwargs: object,
    ) -> pyoxigraph.QueryBoolean | pyoxigraph.QuerySolutions | pyoxigraph.QueryTriples:
        """pySHACL's own, except for the prefixes: `initNs` if given, else the rdflib
        path's, as rdflib's `Graph.query` does."""
        prefixes = (
            {prefix: str(namespace) for prefix, namespace in initNs.items()}
            if initNs
            else self.rdflib_prefixes
        )
        substitutions: dict[pyoxigraph.Variable, _Term] | None = (
            {pyoxigraph.Variable(name): term for name, term in initBindings.items()}
            if initBindings is not None
            else None
        )
        return self.impl.query(
            query_object,
            prefixes=prefixes,
            use_default_graph_as_union=False,
            substitutions=substitutions,
            custom_functions=self.custom_functions,
            custom_aggregate_functions=self.custom_aggregate_functions,
        )


def checked_oxigraph_dataset(
    checked: Graph, context: Mapping[str, Graph], prefixes: Mapping[str, str]
) -> CheckedDefaultGraph:
    store = pyoxigraph.Store()
    store.extend(_quads(checked, pyoxigraph.DefaultGraph()))
    for iri, graph in context.items():
        store.extend(_quads(graph, pyoxigraph.NamedNode(iri)))
    return CheckedDefaultGraph(store, prefixes)


def _quads(
    graph: Graph, graph_name: pyoxigraph.NamedNode | pyoxigraph.DefaultGraph
) -> Iterator[pyoxigraph.Quad]:
    triples = graph.serialize(format="nt", encoding="utf-8")
    for quad in pyoxigraph.parse(triples, pyoxigraph.RdfFormat.N_TRIPLES, lenient=True):
        yield pyoxigraph.Quad(quad.subject, quad.predicate, quad.object, graph_name)
