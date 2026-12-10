"""Ontology reads at one model version: term search, term cards, slices and term details.

What agents (through the MCP endpoint) and selectors (through module C) read instead of
whole modules, and what the ontology browser shows about one term. Each read names the
pinned closure's view it reads (`ClosureView`): agents and selectors the version's own
domain model, the Data model page every module the version sees. Every result names the
model version and the modules it read (NFR-16). Model versions are immutable, so the
parsed modules of the few most recent versions are kept in memory.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING, Final, final

from dmw.content.conflicts.item_usage import connected_item_usages
from dmw.content.domain.collections import CollectionKind
from dmw.content.ontology.model_graph import (
    ModuleGraph,
    missing_imports,
    model_graph,
    module_release,
)
from dmw.content.ontology.reads import ontology_slice
from dmw.content.ontology.schema_graph import schema_graph
from dmw.content.ontology.slice.render import slice_text
from dmw.content.ontology.slice.selection import select_ontology_slice, slice_index
from dmw.content.ontology.term_cards import TermRelations, term_card_values, term_relations
from dmw.content.ontology.term_details import term_details
from dmw.content.ontology.term_lookup import closure_entries, ranked_hits, resolve_iri
from dmw.content.rdf.terms import Iri
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.model_closure import ClosureView, model_closure, version_types
from dmw.kernel.bounded_cache import BoundedCache
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from pydantic import JsonValue

    from dmw.content.conflicts.item_usage import ItemUsage
    from dmw.content.ontology.model_graph import ModelGraph, OntologyTerm
    from dmw.content.ontology.reads import SliceContent, SliceWalk
    from dmw.content.ontology.schema_graph import SchemaGraph
    from dmw.content.ontology.slice.model import SelectedSlice, SliceRequest
    from dmw.content.ontology.slice.selection import SliceIndex
    from dmw.content.ontology.term_details import TermDetails
    from dmw.content.ontology.term_lookup import LexicalEntry, TermHit
    from dmw.content.process.selectors import OntologyTermKind
    from dmw.content.project.item_contents import CheckedGraph
    from dmw.content.services.context import ContentContext
    from dmw.content.services.process.project_libraries import LibraryVersion
    from dmw.kernel.ids import ItemId
    from dmw.kernel.refs import CollectionVersionRef, VersionRef

CACHED_MODEL_VERSIONS: Final = 4
MAXIMUM_SLICE_DEPTH: Final = 3


@dataclass(frozen=True, slots=True)
class TermSearchResult:
    content_version: CollectionVersionRef
    hits: tuple[TermHit[OntologyTerm], ...]
    """Best first, each with why it matched (`term_lookup`)."""


@dataclass(frozen=True, slots=True)
class ModuleOrigin:
    """Where a module of a view comes from."""

    graph: CheckedGraph
    library: LibraryVersion | None
    """The pinned library it comes from; `None` for the version's own."""
    core: bool
    """Whether it is the closure's core, the DMW process ontology every process check reads
    (its library is the DMW basis); a mere extension of it is not."""


@dataclass(frozen=True, slots=True)
class ViewedModel:
    """One view of a version's pinned closure, as one graph."""

    model: ModelGraph
    origins: Mapping[VersionRef, ModuleOrigin]


@dataclass(frozen=True, slots=True)
class OntologyModuleSummary:
    reference: VersionRef
    name: str
    origin: ModuleOrigin
    release: str | None
    """The release the module names for itself (`model_graph.module_release`)."""
    missing_imports: tuple[str, ...] = ()
    """Its `owl:imports` targets no module of the view holds (`model_graph.missing_imports`)."""


@dataclass(frozen=True, slots=True)
class OntologyTermListing:
    content_version: CollectionVersionRef
    modules: tuple[OntologyModuleSummary, ...]
    """The modules read, in listing order."""
    terms: tuple[OntologyTerm, ...]
    namespaces: Mapping[str, str]
    """Prefix → namespace, as the modules read declare them (`ModelGraph.prefixes`), a namespace
    with no term yet too: which addresses are the model's own (Johannes, 4 Nov: "we should not
    assume things that aren't there yet")."""

    @property
    def modules_read(self) -> tuple[VersionRef, ...]:
        return tuple(module.reference for module in self.modules)


@dataclass(frozen=True, slots=True)
class OntologyTermDetails:
    content_version: CollectionVersionRef
    details: TermDetails
    usage: tuple[ItemUsage, ...]
    """The items at the version that use the term, other than the modules declaring it."""


@dataclass(frozen=True, slots=True)
class TermCards:
    """Cards of the requested terms the model version declares (processes.md P-11)."""

    content_version: CollectionVersionRef
    modules_read: tuple[VersionRef, ...]
    cards: tuple[JsonValue, ...]
    unknown_iris: tuple[str, ...]
    """Requested IRIs the version declares no term for."""


@dataclass(frozen=True, slots=True)
class TermUsage:
    """How one term is used: properties, subclasses and the items that name it."""

    content_version: CollectionVersionRef
    relations: TermRelations
    usage: tuple[ItemUsage, ...]


@dataclass(frozen=True, slots=True)
class OntologySlice:
    content_version: CollectionVersionRef
    modules_read: tuple[VersionRef, ...]
    depth: int
    content: SliceContent


@dataclass(frozen=True, slots=True)
class EntrySlice:
    """The ontology slice for one entry (D-19), with the version it was read at."""

    content_version: CollectionVersionRef
    modules_read: tuple[VersionRef, ...]
    selected: SelectedSlice
    text: str
    """The slice as a prompt reads it (`render.slice_text`)."""


@final
class OntologyService:
    __slots__ = ("_context", "_models", "_schema_graphs", "_slice_indexes", "_term_entries")

    def __init__(self, context: ContentContext) -> None:
        self._context = context
        self._models: BoundedCache[tuple[CollectionVersionRef, ClosureView], ViewedModel] = (
            BoundedCache(CACHED_MODEL_VERSIONS)
        )
        self._schema_graphs: BoundedCache[CollectionVersionRef, SchemaGraph] = BoundedCache(
            CACHED_MODEL_VERSIONS
        )
        """What the slices and the walks read."""
        self._slice_indexes: BoundedCache[
            tuple[CollectionVersionRef, tuple[str, ...]], SliceIndex
        ] = BoundedCache(CACHED_MODEL_VERSIONS)
        self._term_entries: BoundedCache[
            tuple[CollectionVersionRef, ClosureView, tuple[str, ...]],
            tuple[LexicalEntry[OntologyTerm], ...],
        ] = BoundedCache(CACHED_MODEL_VERSIONS)

    async def search_terms(  # noqa: PLR0913 - the query, its filters and the closure's view
        self,
        content_version: CollectionVersionRef,
        query: str,
        *,
        term_kinds: frozenset[OntologyTermKind] | None,
        triggers: tuple[str, ...],
        limit: int,
        view: ClosureView = ClosureView.DOMAIN,
    ) -> TermSearchResult:
        """The one term lookup (`term_lookup`) over the view's terms, best first; the
        trigger properties (the project's `term_properties` role `trigger`) give its
        abbreviations and other trigger forms."""
        if not query.strip():
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "A term search needs a query.",
                details={"field": "query", "rule": "required"},
            )
        model = await self._model(content_version, None, view)
        page_size = self._context.checked_page_size(limit)

        def search() -> list[TermHit[OntologyTerm]]:
            entries = self._term_entries.get_or_build(
                (content_version, view, triggers), lambda: closure_entries(model, triggers)
            )
            wanted = (e for e in entries if term_kinds is None or e.term.kind in term_kinds)
            return ranked_hits(wanted, query, model.prefixes)[:page_size]

        hits = await in_worker_thread(search)
        return TermSearchResult(content_version=content_version, hits=tuple(hits))

    async def terms(
        self,
        content_version: CollectionVersionRef,
        *,
        term_kinds: frozenset[OntologyTermKind],
        modules: Sequence[ItemId] | None,
        view: ClosureView = ClosureView.DOMAIN,
    ) -> OntologyTermListing:
        """Every term of these kinds, by kind, then IRI: what the `ontology_terms` selector
        renders, and the Data model page with the whole view."""
        viewed = await self._viewed(content_version, view)
        model = _selected(viewed.model, modules)
        missing = missing_imports(viewed.model)
        return OntologyTermListing(
            content_version=content_version,
            modules=tuple(
                OntologyModuleSummary(
                    reference=module.reference,
                    name=module.name,
                    origin=viewed.origins[module.reference],
                    release=module_release(module),
                    missing_imports=missing.get(module.reference, ()),
                )
                for module in model.modules
            ),
            terms=tuple(term for term in model.terms.values() if term.kind in term_kinds),
            namespaces=MappingProxyType(model.prefixes),
        )

    async def slice(
        self,
        content_version: CollectionVersionRef,
        iris: Sequence[str],
        *,
        depth: int,
        modules: Sequence[ItemId] | None,
        walk: SliceWalk | None = None,
    ) -> OntologySlice:
        """The terms' triples, widened by `depth` steps of the walk (D-15); a CURIE is
        written out with the model's prefixes."""
        if not iris or not 0 <= depth <= MAXIMUM_SLICE_DEPTH:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                f"A slice needs at least one IRI and a depth from 0 to {MAXIMUM_SLICE_DEPTH}.",
                details={"field": "iris", "rule": "range"},
            )
        model = await self._model(content_version, modules)

        def read() -> SliceContent:
            graph = None if modules is not None else self._schema_graph(content_version, model)
            prefixes = model.prefixes
            resolved = [resolve_iri(iri, prefixes) for iri in iris]
            return ontology_slice(model, resolved, depth=depth, graph=graph, walk=walk)

        content = await in_worker_thread(read)
        return OntologySlice(
            content_version=content_version,
            modules_read=tuple(module.reference for module in model.modules),
            depth=depth,
            content=content,
        )

    async def select_slice(
        self,
        content_version: CollectionVersionRef,
        request: SliceRequest,
        triggers: tuple[str, ...],
    ) -> EntrySlice:
        """The ontology slice for one entry's evidence (D-19). The index is built on the
        first call for a version and its trigger properties (the project's `term_properties` role
        `trigger`), then reused."""
        model = await self._model(content_version, None)

        def select() -> tuple[SelectedSlice, SliceIndex]:
            index = self._slice_indexes.get_or_build(
                (content_version, triggers),
                lambda: slice_index(model, triggers, self._schema_graph(content_version, model)),
            )
            return select_ontology_slice(index, request), index

        selected, index = await in_worker_thread(select)
        return EntrySlice(
            content_version=content_version,
            modules_read=tuple(module.reference for module in model.modules),
            selected=selected,
            text=slice_text(selected, index.names, index.graph, version=str(content_version)),
        )

    async def retired_terms_in(
        self, content_version: CollectionVersionRef, turtle: str
    ) -> tuple[str, ...]:
        """The terms a Turtle text uses that the version marks `owl:deprecated` (an example
        that uses one is not eligible any more, vector-search.md V-7). Q-OS-5 d, accepted by
        Johannes, 2026-10-27."""
        model = await self._model(content_version, None)
        if not any(term.deprecated for term in model.terms.values()):
            return ()
        used = await self.terms_in(content_version, turtle)
        return tuple(iri for iri in used if model.terms[iri].deprecated)

    async def terms_in(self, content_version: CollectionVersionRef, turtle: str) -> tuple[str, ...]:
        """The version's declared terms a Turtle text names, sorted: what an example's model
        uses (D-19)."""
        model = await self._model(content_version, None)
        syntax = self._context.item_files.rdf.syntax
        limit = self._context.item_files.rdf.limits.maximum_item_triples
        parsed = await in_worker_thread(
            lambda: syntax.parse_turtle(turtle.encode(), maximum_triples=limit)
        )
        used = {
            term.value
            for triple in parsed.triples
            for term in (triple.subject, triple.predicate, triple.object)
            if isinstance(term, Iri)
        }
        return tuple(sorted(used & model.terms.keys()))

    def _schema_graph(
        self, content_version: CollectionVersionRef, model: ModelGraph
    ) -> SchemaGraph:
        """Synchronous: call it in a worker."""
        return self._schema_graphs.get_or_build(content_version, lambda: schema_graph(model))

    async def term_details(
        self,
        content_version: CollectionVersionRef,
        iri: str,
        view: ClosureView = ClosureView.DOMAIN,
    ) -> OntologyTermDetails:
        """One declared term read from every module of the view, and the items that use it
        (by the same reading as the conflict check's connected items, reviews.md R-5)."""
        model = await self._model(content_version, None, view)
        details = term_details(model, iri)
        if details is None:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "The content version declares no term with this IRI.",
                details={"resource_kind": "ontology_term", "iri": iri},
            )
        context = self._context

        def read_usage() -> list[ItemUsage]:
            store = context.open_store(content_version.collection_id)
            return connected_item_usages(
                store,
                content_version.commit,
                codec=context.item_files,
                types=version_types(context, content_version, store),
                changed_terms=frozenset({iri}),
                own_changes={},
            )

        declaring = set(details.declared_in)
        usage = tuple(
            item_usage
            for item_usage in await in_worker_thread(read_usage)
            if item_usage.item.reference not in declaring
        )
        return OntologyTermDetails(content_version=content_version, details=details, usage=usage)

    async def term_cards(
        self,
        content_version: CollectionVersionRef,
        iris: Sequence[str],
        *,
        annotation_properties: Sequence[str],
        modules: Sequence[ItemId] | None = None,
    ) -> TermCards:
        """Cards for these IRIs or CURIEs, in the given order, with the annotation properties
        named."""
        model = await self._model(content_version, modules)
        prefixes = model.prefixes
        requested = {iri: resolve_iri(iri, prefixes) for iri in dict.fromkeys(iris)}
        known = [
            model.terms[iri] for iri in dict.fromkeys(requested.values()) if iri in model.terms
        ]
        return TermCards(
            content_version=content_version,
            modules_read=tuple(module.reference for module in model.modules),
            cards=tuple(term_card_values(model, known, annotation_properties)),
            unknown_iris=tuple(text for text, iri in requested.items() if iri not in model.terms),
        )

    async def term_cards_of_terms(
        self,
        content_version: CollectionVersionRef,
        terms: Sequence[OntologyTerm],
        *,
        annotation_properties: Sequence[str],
        modules: Sequence[ItemId] | None,
    ) -> tuple[JsonValue, ...]:
        """Cards of terms already listed at this version (the `ontology_terms@2` value)."""
        model = await self._model(content_version, modules)
        return tuple(term_card_values(model, terms, annotation_properties))

    async def term_usage(self, content_version: CollectionVersionRef, iri: str) -> TermUsage:
        """Which properties take the term as domain or range, its subclasses, and the
        shapes, questions, examples, label lists and process items that name it (the
        conflict check's item usage scan, reviews.md R-5)."""
        details = await self.term_details(content_version, iri)
        model = await self._model(content_version, None)
        return TermUsage(
            content_version=content_version,
            relations=term_relations(model, iri),
            usage=details.usage,
        )

    async def model_graph(
        self, content_version: CollectionVersionRef, view: ClosureView = ClosureView.DOMAIN
    ) -> ModelGraph:
        """Every ontology module of the version in `view` as one graph: its own domain modules
        by default (the conflict check's input); `WHOLE` adds its pinned libraries'."""
        return await self._model(content_version, None, view)

    async def _model(
        self,
        content_version: CollectionVersionRef,
        modules: Sequence[ItemId] | None,
        view: ClosureView = ClosureView.DOMAIN,
    ) -> ModelGraph:
        """The view's model of the version; with `modules`, of those modules only."""
        return _selected((await self._viewed(content_version, view)).model, modules)

    async def _viewed(
        self, content_version: CollectionVersionRef, view: ClosureView
    ) -> ViewedModel:
        await self._context.collection(
            content_version.collection_id, CollectionKind.PROJECT_CONTENT
        )
        return await in_worker_thread(
            lambda: self._models.get_or_build(
                (content_version, view),
                lambda: read_viewed_model(self._context, content_version, view),
            )
        )


def _selected(whole: ModelGraph, modules: Sequence[ItemId] | None) -> ModelGraph:
    if modules is None:
        return whole
    wanted = set(modules)
    selected = [module for module in whole.modules if module.reference.item_id in wanted]
    missing = wanted - {module.reference.item_id for module in selected}
    if missing:
        raise DmwError(
            ErrorCode.RESOURCE_NOT_FOUND,
            "The content version has no ontology module with this ID.",
            details={"resource_kind": "item", "item_id": str(min(missing, key=str))},
        )
    return model_graph(selected)


def read_model_graph(context: ContentContext, content_version: CollectionVersionRef) -> ModelGraph:
    """The version's own domain modules as one graph, from its pinned closure: what agents'
    ontology reads search and the term alignments compare. Synchronous: run it in a worker."""
    return read_viewed_model(context, content_version, ClosureView.DOMAIN).model


def read_viewed_model(
    context: ContentContext, content_version: CollectionVersionRef, view: ClosureView
) -> ViewedModel:
    """One view of the version's pinned closure as one graph. Synchronous: run it in a
    worker."""
    store = context.open_store(content_version.collection_id)
    if store.commit_summary(content_version.commit) is None:
        raise DmwError(
            ErrorCode.RESOURCE_NOT_FOUND,
            "The project content has no version with this commit.",
            details={
                "resource_kind": "collection_version",
                "version": str(content_version),
            },
        )
    modules: list[ModuleGraph] = []
    origins: dict[VersionRef, ModuleOrigin] = {}
    closure = model_closure(context, content_version, store)
    core = closure.core_module
    for module in closure.view_modules(view):
        stored = context.item_files.rdf.parse(module.content)
        modules.append(
            ModuleGraph(
                reference=module.reference,
                name=stored.header.name,
                prefixes=stored.prefixes,
                graph=stored.graph,
            )
        )
        origins[module.reference] = ModuleOrigin(
            graph=module.graph,
            library=module.library,
            core=core is not None and module.reference == core.reference,
        )
    return ViewedModel(model=model_graph(modules), origins=origins)
