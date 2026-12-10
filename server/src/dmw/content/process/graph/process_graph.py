"""The process graph of one content version and the change context of a change set
(process-governance.md PG-2). Pure: the same items, module, curators and IRI base give the
same bytes. Derived data, never stored as truth; the service caches it.

    process_graph(versions, module, libraries, curators, iris) → canonical N-Triples

Each version's own triples come from `item_triples.py` (cached per blob by the caller);
this adds what depends on the content version: the module every item is in, the curators
of its kind, the pinned closure of library items (PG-5) with their modules, the ontology
modules, shapes graphs, questions, examples and derivation rules beside them
(`resource_triples.py`, Q08), the
declared inputs and outputs that need pins resolved (`declaration_triples.py`), the two
step axes (`step_axis_triples.py`), the
versions the items pin that no tree holds, with what their pinners rely on, and the
built-in tools the server ships, each with its interface (V22). The
project's own module is a `dmwp:Library` if its bindings say so, else a `dmwp:Project`;
a module it pins is a `dmwp:Library`, and the project `dmwp:dependsOn` that version. The
change context names the item versions a change set touches, so shapes tell new problems
from old ones (PS-7).
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from enum import StrEnum
from typing import TYPE_CHECKING

from dmw.content.domain.project_items import ProcessItemVersion
from dmw.content.process.artifacts import ArtifactContent
from dmw.content.process.bindings import (
    ModuleKind,
    ProjectBindings,
    module_of,
    project_bindings_of,
)
from dmw.content.process.definition_references import ReferencePurpose, structured_references
from dmw.content.process.graph.declaration_triples import (
    pinned_declaration_statements,
    tool_statements,
)
from dmw.content.process.graph.item_classes import MODULE_CLASSES
from dmw.content.process.graph.item_triples import (
    builtin_tool_iri,
    item_version_quads,
    pinned_version_quads,
)
from dmw.content.process.graph.pin_triples import default_pin_statements
from dmw.content.process.graph.resource_triples import DescribedResource, resource_quads
from dmw.content.process.graph.step_axis_triples import step_axis_statements
from dmw.content.process.graph.vocabulary import DMWP
from dmw.kernel.rdf import Literal, Quad, canonical_n_triples
from dmw.kernel.rdf_vocabularies import OWL, PAV, RDF_TYPE, SCHEMA
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping

    from dmw.content.process.catalogue import CatalogueBuiltinTool
    from dmw.content.process.datatypes.type_model import TypeModel
    from dmw.content.process.definition_files import ProcessContent
    from dmw.content.project.item_kinds import ProjectItemKind
    from dmw.kernel.ids import ProjectId, UserId
    from dmw.kernel.instance_iris import InstanceIris
    from dmw.kernel.rdf import Iri
    from dmw.kernel.refs import CollectionVersionRef

type VersionQuads = Callable[[ProcessItemVersion], tuple[Quad, ...]]


@dataclass(frozen=True, slots=True)
class LibraryGraphInput:
    """A library version in the project's pinned closure, with its process items."""

    project_id: ProjectId
    content_version: CollectionVersionRef
    versions: tuple[ProcessItemVersion, ...]
    curators: Mapping[ProjectItemKind, frozenset[UserId]] = field(default_factory=dict)
    resources: tuple[DescribedResource, ...] = ()


@dataclass(frozen=True, slots=True)
class ProcessGraphInput:
    content_version: CollectionVersionRef
    project_id: ProjectId
    versions: tuple[ProcessItemVersion, ...]
    """Every process item at the content version."""
    types: TypeModel
    """The data types of the content version's pinned closure, which say what a step input
    fills, so a placement's person inputs are the ones its step plans name."""
    curators: Mapping[ProjectItemKind, frozenset[UserId]] = field(default_factory=dict)
    """The curators of each item kind in the project (module A); empty where unknown."""
    libraries: tuple[LibraryGraphInput, ...] = ()
    """The library versions the content version depends on, nearest first (PG-5)."""
    builtin_tools: tuple[CatalogueBuiltinTool, ...] = ()
    """The built-in tools the server ships (P-3), from the step catalogue."""
    pinned_items: Mapping[VersionRef, ProcessContent | None] = field(default_factory=dict)
    """The `unheld_pins` as repositories hold them; `None` for a pin that does not resolve.
    Dependency facts only: these are not current items or their lifecycle states."""
    resources: tuple[DescribedResource, ...] = ()
    """The ontology modules, shapes graphs, questions, examples and derivation rules at the
    content version (Q08)."""

    @property
    def closure(self) -> tuple[ProcessItemVersion, ...]:
        """The items of the content version and of its libraries."""
        return (
            *self.versions,
            *(version for library in self.libraries for version in library.versions),
        )


class GraphUse(StrEnum):
    """Who reads the graph, which decides whether it states the resources (Q08)."""

    CHECKS = "checks"
    """The process checks: the process items alone. Shapes that target `dmwp:Item` or
    `dmwp:ItemVersion` by class, as the library's recorded process shapes and a project's own
    may, would otherwise judge ontology modules, shapes, questions, examples and rules too, and
    a project's results would change with no edit of its own (user space)."""
    READERS = "readers"
    """The process-graph route, its variants and a Workflow crate: everything the graph
    describes, the resources included."""


def for_use(graph_input: ProcessGraphInput, use: GraphUse) -> ProcessGraphInput:
    """The input as `use` reads it: without the resources for the checks."""
    if use is GraphUse.READERS:
        return graph_input
    return replace(
        graph_input,
        resources=(),
        libraries=tuple(replace(library, resources=()) for library in graph_input.libraries),
    )


def unheld_pins(graph_input: ProcessGraphInput) -> tuple[VersionRef, ...]:
    """Pins not yet resolved in the tree closure or its pinned dependency definitions, a
    declared default read with the input's `types`: what runs read (`RUN`). Where an item
    comes from is stated from the item itself (`item_triples.py`), so no version only lineage
    names is read through the libraries (C1-01 item 4)."""
    contents = (
        *(version.content for version in graph_input.closure),
        *(content for content in graph_input.pinned_items.values() if content is not None),
    )
    pins = {
        VersionRef.parse(text)
        for content in contents
        for _path, text in structured_references(
            content, {}, purpose=ReferencePurpose.RUN, types=graph_input.types
        )
    }
    held = {version.reference for version in graph_input.closure} | graph_input.pinned_items.keys()
    return tuple(sorted(pins - held, key=str))


def graph_iri(iris: InstanceIris, content_version: CollectionVersionRef) -> Iri:
    """The graph the quads are in: the content version they describe."""
    return iris.collection_version(content_version)


def process_graph(
    graph_input: ProcessGraphInput, iris: InstanceIris, version_quads: VersionQuads | None = None
) -> bytes:
    """The graph as canonical N-Triples, which is also Turtle."""
    return canonical_n_triples(process_graph_quads(graph_input, iris, version_quads))


def process_graph_quads(
    graph_input: ProcessGraphInput, iris: InstanceIris, version_quads: VersionQuads | None = None
) -> list[Quad]:
    """The graph's quads, in the content version's graph; duplicates are left in."""
    graph = graph_iri(iris, graph_input.content_version)
    quads_of = version_quads or (lambda version: item_version_quads(version, iris))
    module = iris.project(graph_input.project_id)
    quads: list[Quad] = [
        Quad(module, RDF_TYPE, MODULE_CLASSES[_module_kind(graph_input.versions)], graph),
        Quad(graph, RDF_TYPE, DMWP.term("ContentVersion"), graph),
    ]
    quads.extend(_module_items(graph_input.versions, module, graph_input.curators, iris, graph))
    quads.extend(_module_items_of(quads_of, graph_input.versions))
    quads.extend(_resources(graph_input.resources, module, iris, graph))
    for library in graph_input.libraries:
        library_module = iris.project(library.project_id)
        quads.append(Quad(library_module, RDF_TYPE, MODULE_CLASSES[ModuleKind.LIBRARY], graph))
        quads.extend(_module_items(library.versions, library_module, library.curators, iris, graph))
        quads.extend(_module_items_of(quads_of, library.versions))
        quads.extend(_resources(library.resources, library_module, iris, graph))
    for reference, content in graph_input.pinned_items.items():
        if content is not None:
            quads.extend(pinned_version_quads(ProcessItemVersion(reference, content), iris))
    for pinned in _pinned_libraries(graph_input.versions):
        pinned_version = iris.collection_version(pinned)
        quads.append(Quad(module, DMWP.term("dependsOn"), pinned_version, graph))
        quads.append(Quad(pinned_version, RDF_TYPE, DMWP.term("ContentVersion"), graph))
    builtin_tools = {tool.reference: tool.interface for tool in graph_input.builtin_tools}
    quads.extend(
        Quad(subject, predicate, object_, graph)
        for subject, predicate, object_ in pinned_declaration_statements(
            graph_input.closure, iris, builtin_tools, graph_input.pinned_items
        )
    )
    quads.extend(
        Quad(subject, predicate, object_, graph)
        for subject, predicate, object_ in step_axis_statements(
            graph_input.closure, iris, builtin_tools, graph_input.pinned_items, graph_input.types
        )
    )
    quads.extend(
        Quad(subject, predicate, object_, graph)
        for subject, predicate, object_ in default_pin_statements(
            graph_input.closure, iris, graph_input.types
        )
    )
    quads.extend(_builtin_tools(graph_input.builtin_tools, iris, graph))
    return quads


def _builtin_tools(
    tools: tuple[CatalogueBuiltinTool, ...], iris: InstanceIris, graph: Iri
) -> Iterable[Quad]:
    for tool in tools:
        subject = builtin_tool_iri(iris, tool.reference)
        yield Quad(subject, RDF_TYPE, DMWP.term("BuiltInTool"), graph)
        yield Quad(subject, SCHEMA["name"], Literal(str(tool.reference)), graph)
        yield Quad(subject, SCHEMA["description"], Literal(tool.description), graph)
        for statement in tool_statements(subject, tool.interface, {}):
            yield Quad(*statement, graph)


def _resources(
    resources: tuple[DescribedResource, ...], module: Iri, iris: InstanceIris, graph: Iri
) -> Iterable[Quad]:
    for resource in resources:
        yield from resource_quads(resource, module, iris, graph)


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
            yield Quad(item, DMWP.term("hasCurator"), iris.user(curator), graph)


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
    touched: Mapping[VersionRef, VersionRef | None],
    head: CollectionVersionRef,
    iris: InstanceIris,
) -> bytes:
    """The touched item versions at a change set's head, each with the version at the base it
    replaces (`pav:previousVersion`; `None` for an item the change set adds), as canonical
    N-Triples (VR-5)."""
    graph = graph_iri(iris, head)
    quads = [Quad(graph, RDF_TYPE, DMWP.term("ContentVersion"), graph)]
    for reference, previous in sorted(touched.items(), key=lambda pair: str(pair[0])):
        version = iris.item_version(reference)
        item = iris.item(reference.item_id)
        quads.append(Quad(version, DMWP.term("touchedIn"), graph, graph))
        quads.append(Quad(item, RDF_TYPE, OWL["Class"], graph))
        quads.append(Quad(version, RDF_TYPE, item, graph))
        quads.append(Quad(version, DMWP.term("versionOf"), item, graph))
        if previous is not None and previous != reference:
            quads.append(Quad(version, PAV["previousVersion"], iris.item_version(previous), graph))
    return canonical_n_triples(quads)
