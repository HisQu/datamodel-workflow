"""A content version's data model: its one pinned closure (AR-04; M-3, M-4, F73; built
provisionally, awaiting acceptance). Synchronous, for worker threads.

The one owner of which data model a content version has; every reader takes it from here,
never from the files shipped with the server:

- the process checks (`process_sources`);
- the type model (`version_types`), which step plans and the process graph type inputs by
  and a definition's declared defaults are read against (`definition_references`), and the
  data types agents read (`type_contracts`);
- DMW's vocabularies as agents search them (`dmw_vocabularies.py`);
- the ontology reads (`ontology.read_model_graph`), by a named view: agents and selectors
  read the version's own domain model (`ClosureView.DOMAIN`), the Data model page every
  module the version sees (`ClosureView.WHOLE`, D-08, K-12).

What it holds:

- **Modules**: the content version's ontology modules, then those of each library version
  it pins, nearest first (`SearchedModules`, PG-5), each with its exact version and the
  library it comes from (NFR-16).
- **Graph**: each module's `graph` header, the domain model or an extension of the DMW
  process ontology (ADR-0029 V-c). A reader names the graphs it reads.
- **Core**: the DMW process ontology the closure uses (`ontology_core.py`): the nearest
  `process` module that is a version of it, recognised by the ontology's IRI (M-3, F73);
  else the one `ModelCores` chooses, the shipped file. A `model` module that is a version
  of it is a draft under development, the model a project checks, never the core (J-15 a,
  built provisionally, awaiting acceptance). Two `process` modules with different versions
  of it are a stored-content error naming both, never resolved silently (M-4 b). The core
  module is the core only, never one of the closure's modules as well; only the whole view
  shows it, once.
- **Writer terms** (M-4): the core must declare every `dmwp:` term this server writes;
  `process_sources` refuses a core that does not.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final, final

from dmw.content.domain.collections import CollectionKind
from dmw.content.process.datatypes.type_model import core_types
from dmw.content.process.graph.ontology_core import (
    DMW_ONTOLOGIES_MENTION,
    PROCESS_ONTOLOGY_MENTION,
    is_process_ontology,
    is_terms_vocabulary,
    missing_writer_terms,
    pinned_core,
)
from dmw.content.project.item_contents import CheckedGraph
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.version_catalog import searched_modules
from dmw.kernel.checks import RdfGraphSource
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Iterator

    from dmw.content.process.datatypes.type_model import TypeModel
    from dmw.content.process.graph.cache import ProcessGraphCache
    from dmw.content.process.graph.ontology_core import OntologyCore
    from dmw.content.project.item_files import ItemFileCodec
    from dmw.content.rdf.canonical_graphs import CanonicalGraph
    from dmw.content.services.context import ContentContext, ModelCores
    from dmw.content.services.process.version_catalog import OntologyModuleVersion, SearchedModules
    from dmw.content.versioning.ports import VersionStore
    from dmw.kernel.refs import CollectionVersionRef, VersionRef

DOMAIN_GRAPHS: Final = frozenset({CheckedGraph.MODEL})
"""The domain model: what the Data model page, ontology reads and domain checks see."""
PROCESS_GRAPHS: Final = frozenset({CheckedGraph.PROCESS})
"""The extensions of the DMW process ontology: what process checks see beside the core."""


class ClosureView(StrEnum):
    """Which of the closure's modules a reader sees: the closure decides, readers name a
    view and never select graphs themselves (K-12)."""

    DOMAIN = "domain"
    """The version's own domain modules: what agents' ontology reads, selectors and term
    alignments read."""
    WHOLE = "whole"
    """Every module the version sees, of every graph: its own, then each pinned library's,
    nearest first, the core module once: what the Data model page shows (D-08, H-09)."""


class ModuleReach(StrEnum):
    OWN = "own"
    """The content version's own modules; no library is opened."""
    PINNED = "pinned"
    """Its own, then each pinned library version's, nearest first."""


@final
class ModelClosure:
    """One content version's pinned closure. Short-lived, like the `SearchedModules` it
    reads through: each library is opened once, as a read reaches it."""

    __slots__ = ("_codec", "_core", "_cores", "_pinned", "_readings", "_searched")

    def __init__(
        self,
        searched: SearchedModules,
        cores: ModelCores,
        codec: ItemFileCodec,
        readings: ProcessGraphCache,
    ) -> None:
        self._searched = searched
        self._cores = cores
        self._codec = codec
        self._readings = readings
        self._core: OntologyCore | None = None
        self._pinned: _PinnedCore | _Unread | None = _UNREAD

    @property
    def version(self) -> CollectionVersionRef:
        return self._searched.own[0]

    @property
    def core(self) -> OntologyCore:
        if self._core is None:
            pinned = self._pinned_core()
            self._core = self._cores.core(self) if pinned is None else pinned.core
        return self._core

    @property
    def core_module(self) -> OntologyModuleVersion | None:
        """The module that is the core; `None` where the core is the shipped file."""
        pinned = self._pinned_core()
        return None if pinned is None else pinned.module

    @property
    def develops_terms_vocabulary(self) -> bool:
        """Whether one of the version's own domain modules is a version of DMW's terms
        vocabulary (`dmwt:`), developed in the project (J-15 a): then the model's checks read
        it, not the release the server ships (Sol r1)."""
        return any(
            DMW_ONTOLOGIES_MENTION in module.content and self._is_terms_vocabulary(module)
            for module in self.modules(DOMAIN_GRAPHS, ModuleReach.OWN)
        )

    def _is_terms_vocabulary(self, module: OntologyModuleVersion) -> bool:
        """By its triples, however its Turtle spells the ontology's node; cached by version."""

        def read() -> bool:
            return is_terms_vocabulary(self._codec.rdf.parse(module.content).graph.triples)

        return self._readings.terms_module(module.reference, read)

    def view_modules(self, view: ClosureView) -> Iterator[OntologyModuleVersion]:
        """The modules of `view`, own first."""
        if view is ClosureView.DOMAIN:
            return self.modules(DOMAIN_GRAPHS, ModuleReach.OWN)
        return self._whole()

    def _whole(self) -> Iterator[OntologyModuleVersion]:
        pinned = self._pinned_core()
        core_shown = False
        for module in self._searched.ontology_modules():
            if pinned is not None and module.reference in pinned.references:
                if core_shown:
                    continue
                core_shown = True  # the nearest: the core module
            yield module

    def modules(
        self, graphs: frozenset[CheckedGraph] | None = None, reach: ModuleReach = ModuleReach.PINNED
    ) -> Iterator[OntologyModuleVersion]:
        """The modules of `graphs` (every graph for `None`) within `reach`, own first; never
        a module that is the core."""
        pinned = self._pinned_core()
        core_modules = frozenset() if pinned is None else pinned.references
        found = (
            self._searched.own_ontology_modules()
            if reach is ModuleReach.OWN
            else self._searched.ontology_modules()
        )
        return (
            module
            for module in found
            if module.reference not in core_modules and (graphs is None or module.graph in graphs)
        )

    def process_sources(self) -> tuple[RdfGraphSource, ...]:
        """The process checks' model: the core, then the closure's process extensions, so
        process checks never see the domain model (PG-3). `STORED_CONTENT_INVALID` if the
        core lacks a term this server writes (M-4); a pinned library's core is the update the
        project waits for, named as such (O5, no dead end)."""
        missing = missing_writer_terms(self.core)
        if missing:
            details = {"core": self.core.reference, "missing_terms": ", ".join(sorted(missing))}
            if self.waits_for_library_update():
                raise DmwError(
                    ErrorCode.DEFINITION_INVALID,
                    "This project waits for its DMW library update; a curator merges it in "
                    "Reviews.",
                    details={"rule": "dmw_library_update", **details},
                )
            raise DmwError(
                ErrorCode.STORED_CONTENT_INVALID,
                "The project's DMW process ontology is older than this server: it lacks terms "
                "the server writes. Update the project's DMW basis.",
                details=details,
            )
        return (
            RdfGraphSource(name=self.core.reference, turtle=self.core.vocabulary.turtle),
            *(
                RdfGraphSource(name=str(module.reference), turtle=module.content)
                for module in self.modules(PROCESS_GRAPHS)
            ),
        )

    def core_is_older(self) -> bool:
        """Whether the core lacks a term this server writes, so this server cannot check the
        version's process graph (`process_sources`, M-4)."""
        return bool(missing_writer_terms(self.core))

    def waits_for_library_update(self) -> bool:
        """Whether the core is a pinned library's that is older than this server: this
        version waits for the library update that brings it."""
        module = self.core_module
        return module is not None and module.library is not None and self.core_is_older()

    def _pinned_core(self) -> _PinnedCore | None:
        """The nearest `process` module that is a version of the ontology, with the
        references of every module that is the same version; `None` if none is. Two are the
        same version only if their graphs are equal: one release label on two different
        graphs is two versions. `STORED_CONTENT_INVALID` for two versions, or a module that
        does not read as the ontology."""
        if isinstance(self._pinned, _Unread):
            found = []
            for module in self._searched.ontology_modules():
                if (
                    PROCESS_ONTOLOGY_MENTION not in module.content
                    or module.graph is not CheckedGraph.PROCESS
                ):
                    continue
                reading = self._reading(module)
                if reading is not None:
                    found.append((module, reading))
            if not found:
                self._pinned = None
                return None
            (nearest, (nearest_graph, core)), *others = found
            for other, (other_graph, other_core) in others:
                if other_graph != nearest_graph:
                    raise _two_versions((core, nearest), (other_core, other))
            self._pinned = _PinnedCore(
                core, nearest, frozenset(module.reference for module, _reading in found)
            )
        return self._pinned

    def _reading(self, module: OntologyModuleVersion) -> tuple[CanonicalGraph, OntologyCore] | None:
        """The module's graph and its reading as the ontology; `None` if it is not one.
        Cached by its exact version: every closure that pins the DMW library reads it."""

        def read() -> tuple[CanonicalGraph, OntologyCore] | None:
            graph = self._codec.rdf.parse(module.content).graph
            return (graph, _core_of(module)) if is_process_ontology(graph.triples) else None

        return self._readings.core_module(module.reference, read)


@dataclass(frozen=True, slots=True)
class _PinnedCore:
    core: OntologyCore
    module: OntologyModuleVersion
    """The nearest module that is the core."""
    references: frozenset[VersionRef]
    """Every module of the closure that is the same version."""


class _Unread:
    """A closure's pinned core before it is looked for."""


_UNREAD: Final = _Unread()


def _core_of(module: OntologyModuleVersion) -> OntologyCore:
    try:
        return pinned_core(str(module.reference), module.content)
    except DmwError as error:
        raise DmwError(
            ErrorCode.STORED_CONTENT_INVALID,
            "An ontology module declares the DMW process ontology but does not read as it.",
            details={"module": _path(module), "reason": error.message},
        ) from error


def _two_versions(
    first: tuple[OntologyCore, OntologyModuleVersion],
    second: tuple[OntologyCore, OntologyModuleVersion],
) -> DmwError:
    (first_core, first_module), (second_core, second_module) = first, second
    same_label = first_core.vocabulary.version == second_core.vocabulary.version
    return DmwError(
        ErrorCode.STORED_CONTENT_INVALID,
        f"The project's data model holds two versions of the DMW process ontology: "
        f"{first_core.vocabulary.version} in {_path(first_module)} and "
        f"{second_core.vocabulary.version} in {_path(second_module)}"
        f"{', which differ though both name that release' if same_label else ''}. "
        "Keep one of them.",
        details={
            "first_module": _path(first_module),
            "first_version": first_core.vocabulary.version,
            "second_module": _path(second_module),
            "second_version": second_core.vocabulary.version,
        },
    )


def _path(module: OntologyModuleVersion) -> str:
    """Where in the closure a module is: the project's own, or a pinned library's."""
    library = module.library
    if library is None:
        return f"the project's module {module.reference}"
    return f"library {library.project_id} at {library.version}, module {module.reference}"


def model_closure(
    context: ContentContext, version: CollectionVersionRef, store: VersionStore | None = None
) -> ModelClosure:
    """The content version's pinned closure; `store` is its repository if the caller has it
    open."""
    return ModelClosure(
        searched_modules(context, version, store),
        context.model_cores,
        context.item_files,
        context.process_graphs,
    )


@final
class ModelClosureService:
    """The closure for callers outside a worker thread, such as the MCP tools."""

    __slots__ = ("_context",)

    def __init__(self, context: ContentContext) -> None:
        self._context = context

    async def core(self, version: CollectionVersionRef) -> OntologyCore:
        """The DMW process ontology the content version's pinned closure uses."""
        await self._context.collection(version.collection_id, CollectionKind.PROJECT_CONTENT)
        return await in_worker_thread(lambda: model_closure(self._context, version).core)


def version_types(
    context: ContentContext, version: CollectionVersionRef, store: VersionStore | None = None
) -> TypeModel:
    """The data types of the version's pinned closure (ADR-0032 D1), from the cache if it
    holds them: what the step plans and the process graph type inputs by, and a definition's
    declared defaults are read against. `store` is its repository if the caller has it
    open."""
    closure = model_closure(context, version, store)
    return context.process_graphs.type_model(
        version, lambda: closure_types(closure, context.item_files)
    )


def closure_types(closure: ModelClosure, codec: ItemFileCodec) -> TypeModel:
    """The data types of the closure's core and of all its modules, domain and process
    extensions alike."""
    return core_types(closure.core.vocabulary.turtle).extended(
        triple
        for module in closure.modules()
        for triple in codec.rdf.parse(module.content).graph.triples
    )
