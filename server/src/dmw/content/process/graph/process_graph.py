"""The process graph of one content version and the change context of a change set
(process-governance.md PG-2). Pure: the same items, module, curators and IRI base give the
same bytes. Derived data, never stored as truth; the service caches it.

    process_graph(versions, module, libraries, curators, iris) → canonical N-Triples

Each version's own triples come from `item_triples.py` (cached per blob by the caller);
this adds what depends on the content version: the module every item is in, the curators
of its kind, the pinned closure of library items (PG-5) with their modules, and the
declared inputs and outputs that need pins resolved (`declaration_triples.py`). The
project's own module is a `dmwp:Library` if its bindings say so, else a `dmwp:Project`;
a module it pins is a `dmwp:Library`, and the project `dmwp:dependsOn` that version. The
change context names the item versions a change set touches, so shapes tell new problems
from old ones (PS-7).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from dmw.content.process.artifacts import ArtifactContent
from dmw.content.process.bindings import (
    ModuleKind,
    ProjectBindings,
    module_of,
    project_bindings_of,
)
from dmw.content.process.datatypes.type_model import stated_classes
from dmw.content.process.graph.declaration_triples import pinned_declaration_statements
from dmw.content.process.graph.item_triples import item_version_quads
from dmw.content.process.graph.vocabulary import DMWP
from dmw.kernel.rdf import Quad, canonical_n_triples
from dmw.kernel.rdf_vocabularies import RDF_TYPE

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping

    from dmw.content.domain.project_items import ProcessItemVersion
    from dmw.content.project.item_kinds import ProjectItemKind
    from dmw.kernel.ids import ProjectId, UserId
    from dmw.kernel.instance_iris import InstanceIris
    from dmw.kernel.rdf import Iri
    from dmw.kernel.refs import CollectionVersionRef, VersionRef

type VersionQuads = Callable[[ProcessItemVersion], tuple[Quad, ...]]


@dataclass(frozen=True, slots=True)
class LibraryGraphInput:
    """A library version in the project's pinned closure, with its process items."""

    project_id: ProjectId
    content_version: CollectionVersionRef
    versions: tuple[ProcessItemVersion, ...]
    curators: Mapping[ProjectItemKind, frozenset[UserId]] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ProcessGraphInput:
    content_version: CollectionVersionRef
    project_id: ProjectId
    versions: tuple[ProcessItemVersion, ...]
    """Every process item at the content version."""
    curators: Mapping[ProjectItemKind, frozenset[UserId]] = field(default_factory=dict)
    """The curators of each item kind in the project (module A); empty where unknown."""
    libraries: tuple[LibraryGraphInput, ...] = ()
    """The library versions the content version depends on, nearest first (PG-5)."""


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
    own_kind = _module_kind(graph_input.versions)
    module_class = "Library" if own_kind is ModuleKind.LIBRARY else "Project"
    quads: list[Quad] = list(_module_class(module, module_class, graph))
    quads.extend(_module_items(graph_input.versions, module, graph_input.curators, iris, graph))
    quads.extend(_module_items_of(quads_of, graph_input.versions))
    for library in graph_input.libraries:
        library_module = iris.project(library.project_id)
        quads.extend(_module_class(library_module, "Library", graph))
        quads.extend(_module_items(library.versions, library_module, library.curators, iris, graph))
        quads.extend(_module_items_of(quads_of, library.versions))
    quads.extend(
        Quad(module, DMWP.term("dependsOn"), iris.collection_version(pinned), graph)
        for pinned in _pinned_libraries(graph_input.versions)
    )
    closure = (
        *graph_input.versions,
        *(version for library in graph_input.libraries for version in library.versions),
    )
    quads.extend(
        Quad(subject, predicate, object_, graph)
        for subject, predicate, object_ in pinned_declaration_statements(closure, iris)
    )
    return canonical_n_triples(quads)


def _module_class(module: Iri, class_name: str, graph: Iri) -> Iterable[Quad]:
    for class_ in stated_classes(DMWP.term(class_name)):
        yield Quad(module, RDF_TYPE, class_, graph)


def _module_items(
    versions: tuple[ProcessItemVersion, ...],
    module: Iri,
    curators: Mapping[ProjectItemKind, frozenset[UserId]],
    iris: InstanceIris,
    graph: Iri,
) -> Iterable[Quad]:
    for version in versions:
        item = iris.item(version.reference.item_id)
        yield Quad(item, DMWP.term("inModule"), module, graph)
        for curator in sorted(curators.get(version.kind, ()), key=str):
            yield Quad(item, DMWP.term("curatedBy"), iris.user(curator), graph)


def _module_items_of(
    quads_of: VersionQuads, versions: tuple[ProcessItemVersion, ...]
) -> Iterable[Quad]:
    for version in versions:
        yield from quads_of(version)


def _own_bindings(versions: tuple[ProcessItemVersion, ...]) -> ProjectBindings | None:
    for version in versions:
        if isinstance(version.content, ArtifactContent):
            bindings = project_bindings_of(version.content)
            if bindings is not None:
                return bindings
    return None


def _module_kind(versions: tuple[ProcessItemVersion, ...]) -> ModuleKind:
    return module_of(_own_bindings(versions))


def _pinned_libraries(versions: tuple[ProcessItemVersion, ...]) -> tuple[CollectionVersionRef, ...]:
    bindings = _own_bindings(versions)
    return () if bindings is None else tuple(sorted(bindings.library_versions.values(), key=str))


def change_context(
    touched: Iterable[VersionRef], head: CollectionVersionRef, iris: InstanceIris
) -> bytes:
    """The touched item versions at a change set's head, as canonical N-Triples."""
    graph = graph_iri(iris, head)
    return canonical_n_triples(
        Quad(iris.item_version(reference), DMWP.term("touchedIn"), graph, graph)
        for reference in touched
    )
