"""The process graph of one content version and the change context of a change set
(process-governance.md PG-2). Pure: the same items, module, curators and IRI base give the
same bytes. Derived data, never stored as truth; the service caches it.

    process_graph(versions, module, curators, iris) → canonical N-Triples

Each version's own triples come from `item_triples.py` (cached per blob by the caller);
this adds what depends on the content version: the module every item is in and the
curators of its kind. The change context names the item versions a change set touches,
so shapes tell new problems from old ones (PS-7).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from dmw.content.process.graph.item_triples import item_version_quads
from dmw.content.process.graph.vocabulary import DMWP
from dmw.kernel.rdf import Quad, canonical_n_triples
from dmw.kernel.rdf_vocabularies import RDF_TYPE

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping

    from dmw.content.model.project_items import ProcessItemVersion
    from dmw.content.project.item_kinds import ProjectItemKind
    from dmw.kernel.ids import ProjectId, UserId
    from dmw.kernel.instance_iris import InstanceIris
    from dmw.kernel.rdf import Iri
    from dmw.kernel.refs import CollectionVersionRef, VersionRef

type VersionQuads = Callable[[ProcessItemVersion], tuple[Quad, ...]]


@dataclass(frozen=True, slots=True)
class ProcessGraphInput:
    content_version: CollectionVersionRef
    project_id: ProjectId
    versions: tuple[ProcessItemVersion, ...]
    """Every process item at the content version."""
    curators: Mapping[ProjectItemKind, frozenset[UserId]] = field(default_factory=dict)
    """The curators of each item kind in the project (module A); empty where unknown."""


def graph_iri(iris: InstanceIris, content_version: CollectionVersionRef) -> Iri:
    """The graph the quads are in: the content version they describe."""
    return iris.collection_version(content_version)


def process_graph(
    graph_input: ProcessGraphInput, iris: InstanceIris, version_quads: VersionQuads | None = None
) -> bytes:
    """The graph as canonical N-Triples, which is also Turtle."""
    graph = graph_iri(iris, graph_input.content_version)
    quads_of = version_quads or (lambda version: item_version_quads(version, iris))
    module = iris.project(graph_input.project_id)
    quads: list[Quad] = [Quad(module, RDF_TYPE, DMWP.term("Project"), graph)]
    for version in graph_input.versions:
        quads.extend(quads_of(version))
        item = iris.item(version.reference.item_id)
        quads.append(Quad(item, DMWP.term("inModule"), module, graph))
        quads.extend(
            Quad(item, DMWP.term("curatedBy"), iris.user(curator), graph)
            for curator in sorted(graph_input.curators.get(version.kind, ()), key=str)
        )
    return canonical_n_triples(quads)


def change_context(
    touched: Iterable[VersionRef], head: CollectionVersionRef, iris: InstanceIris
) -> bytes:
    """The touched item versions at a change set's head, as canonical N-Triples."""
    graph = graph_iri(iris, head)
    return canonical_n_triples(
        Quad(iris.item_version(reference), DMWP.term("touchedIn"), graph, graph)
        for reference in touched
    )
