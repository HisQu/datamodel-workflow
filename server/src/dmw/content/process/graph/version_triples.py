"""The quads of one process item version, collected in the version's own named graph
(process-governance.md PG-1): what `item_triples.py` and `binding_triples.py` write into."""

from __future__ import annotations

from typing import final

from dmw.kernel.rdf import Iri, Literal, Quad
from dmw.kernel.rdf_vocabularies import RDF_TYPE


@final
class VersionTriples:
    """Collects the quads of one version, all in one graph."""

    __slots__ = ("_graph", "quads")

    def __init__(self, graph: Iri) -> None:
        self._graph = graph
        self.quads: list[Quad] = []

    def add(self, subject: Iri, predicate: Iri, object_: Iri | Literal) -> None:
        self.quads.append(Quad(subject, predicate, object_, self._graph))

    def types(self, subject: Iri, *classes: Iri) -> None:
        for class_ in classes:
            self.add(subject, RDF_TYPE, class_)
