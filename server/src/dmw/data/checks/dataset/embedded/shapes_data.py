"""What the embedded SHACL engines validate, and their results read back as rows.

The checked graph is a dataset's default graph, the context graphs (checks.md TA-2) are named
graphs beside it, so a SHACL-SPARQL query may name them but no shape targets them. pySHACL on
rdflib gets `_ContextDataset`; pySHACL on Oxigraph and rudof get an Oxigraph store
(`shacl/oxigraph_dataset.py`). Each is built once per checked graph and its context graphs.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from rdflib import RDF, SH, BNode, Dataset, Graph, URIRef
from rdflib.collection import Collection
from rdflib.namespace import NamespaceManager

from dmw.data.checks.dataset.embedded.shacl.oxigraph_dataset import checked_oxigraph_dataset
from dmw.data.checks.dataset.ports import ShaclResult, ShaclRow

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Sequence

    from rdflib.term import Node

    from dmw.data.checks.dataset.ports import TripleLine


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


class ShapesData:
    """The checked graph and its context graphs, as each SHACL engine takes them."""

    def __init__(self, checked: Graph, context: dict[str, Graph]) -> None:
        self.checked = checked
        self.context = context
        self._dataset: Graph | None = None
        self._oxigraph_dataset: Graph | None = None

    def dataset(self) -> Graph:
        """For pySHACL on rdflib: with the context graphs named, so a query may name a graph
        even in a run without any (rdflib answers `GRAPH` only on a dataset). Without context
        graphs, it resolves the checked graph's own prefixes, as the graph alone did."""
        if self._dataset is None:
            prefixes = None if self.context else tuple(self.checked.namespaces())
            self._dataset = _ContextDataset(self.checked, self.context, prefixes)
        return self._dataset

    def oxigraph_dataset(self) -> Graph:
        """For pySHACL on Oxigraph, resolving the prefixes `dataset` would."""
        if self._oxigraph_dataset is None:
            self._oxigraph_dataset = checked_oxigraph_dataset(
                self.checked, self.context, self._prefixes()
            )
        return self._oxigraph_dataset

    def _prefixes(self) -> dict[str, str]:
        source = (
            _ContextDataset(Graph(bind_namespaces="none"), {}) if self.context else self.checked
        )
        return {prefix: str(namespace) for prefix, namespace in source.namespaces()}


def shacl_rows(
    results: Iterable[Graph], line: Callable[[tuple[Node, Node, Node]], TripleLine]
) -> tuple[ShaclRow, ...]:
    """Every validation result of pySHACL-shaped results graphs, as a plain row, with its
    involved triple printed by `line`."""
    return tuple(
        _row(results_graph, result, line)
        for results_graph in results
        for result in results_graph.subjects(RDF.type, SH.ValidationResult)
    )


def _row(
    results: Graph, result: Node, line: Callable[[tuple[Node, Node, Node]], TripleLine]
) -> ShaclRow:
    focus = results.value(result, SH.focusNode)
    path = results.value(result, SH.resultPath)
    value = results.value(result, SH.value)
    component = results.value(result, SH.sourceConstraintComponent)
    severity = results.value(result, SH.resultSeverity)
    involved = None
    if focus is not None and isinstance(path, URIRef) and value is not None:
        involved = line((focus, path, value))
    return ShaclRow(
        ShaclResult(
            focus=focus.n3() if focus is not None else None,
            path_iri=path.n3() if isinstance(path, URIRef) else None,
            path_text=_path_text(results, path) if path is not None else None,
            value=value.n3() if value is not None else None,
            component=str(component) if component is not None else None,
            severity=str(severity) if isinstance(severity, URIRef) else None,
            messages=tuple(
                sorted(str(message) for message in results.objects(result, SH.resultMessage))
            ),
            involved_asserted=None,
            focus_is_held=False,
        ),
        involved,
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
