"""Term alignment against the reference vocabularies a project binds (checks.md TA).

Reads the bound vocabularies and the project's trigger properties at a content version,
builds the model check's context graphs from them, and answers the review's read of each
new term's alignment (TA-6). The rules themselves are reviewed shapes; nothing here
decides whether an alignment is right.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from functools import cache
from typing import TYPE_CHECKING, Final

from pydantic import ValidationError

from dmw.content.domain.collections import CollectionKind
from dmw.content.ontology.model_graph import ModuleGraph, model_graph
from dmw.content.process.artifacts import parse_artifact
from dmw.content.process.reference_vocabularies import (
    REFERENCE_VOCABULARIES_ROLE,
    TRIGGER_PROPERTY_ROLE,
    ReferenceVocabularies,
    vocabulary_turtle,
)
from dmw.content.process.term_properties import TermProperties
from dmw.content.project.item_files import display_name, read_item_file
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.rdf.canonical_graphs import canonical_graph
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.version_catalog import searched_modules
from dmw.content.services.project.ontology import read_model_graph
from dmw.content.term_alignment.alignments import ReferenceVocabularyModel, term_alignments
from dmw.content.term_alignment.context_graphs import (
    BoundVocabulary,
    change_context_graph,
    new_terms,
    reference_vocabularies_graph,
)
from dmw.content.term_alignment.upstream_items import PINNED_KINDS
from dmw.content.term_alignment.upstream_licences import (
    ChangedUpstreamItem,
    may_share_changed,
    modified_items,
    require_shareable,
)
from dmw.content.term_alignment.upstream_modules import (
    UPSTREAM_MODULES_ROLE,
    UpstreamModules,
    changed_pins,
    imported_terms,
    module_updates,
    moved_pins,
    require_one_pin_per_module,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.kernel.released_ontologies import released_ontologies

if TYPE_CHECKING:
    from collections.abc import Collection

    from dmw.content.ontology.model_graph import ModelGraph
    from dmw.content.process.artifacts import StoredArtifact
    from dmw.content.rdf.terms import RdfTriple
    from dmw.content.services.change_sets.project_change_sets import ProjectChangeSetService
    from dmw.content.services.context import ContentContext
    from dmw.content.services.process.version_catalog import SearchedModules
    from dmw.content.term_alignment.alignments import TermAlignment
    from dmw.content.term_alignment.upstream_modules import ModuleUpdate
    from dmw.kernel.checks import ContextGraph
    from dmw.kernel.ids import ChangeSetId
    from dmw.kernel.refs import GitObjectId

ROLE_TERM_PROPERTIES: Final = "term_properties"
_SHIPPED_TRIPLES: Final = 1_000_000
"""Bounds the parse of the ontologies this server ships, which it trusts."""


@dataclass(frozen=True, slots=True)
class ChangeSetAlignments:
    """The review's read: every term the change set adds, with its recorded alignment."""

    base: GitObjectId
    head: GitObjectId
    vocabularies: tuple[str, ...]
    problems: tuple[str, ...]
    """Bound vocabularies that could not be read; their concepts show as unknown."""
    alignments: tuple[TermAlignment, ...]


def model_context_graphs(
    context: ContentContext, version: CollectionVersionRef, base: GitObjectId | None
) -> tuple[ContextGraph, ...]:
    """The model check's context graphs (TA-2): the change context only for a change set's
    head, compared with `base`. Synchronous."""
    reference = reference_vocabularies_graph(bound_vocabularies(context, version))
    if base is None:
        return (reference,)
    base_version = CollectionVersionRef(collection_id=version.collection_id, commit=base)
    added = aligned_new_terms(
        context,
        base_version,
        version,
        base_model=read_model_graph(context, base_version),
        head_model=read_model_graph(context, version),
    )
    change = change_context_graph(added, project_trigger_properties(context, version))
    return (reference, change)


def aligned_new_terms(
    context: ContentContext,
    base: CollectionVersionRef,
    head: CollectionVersionRef,
    *,
    base_model: ModelGraph,
    head_model: ModelGraph,
) -> tuple[str, ...]:
    """The terms `head` adds that record an alignment: new terms, less those a pinned
    upstream module brings in the change that adds or moves its pin (OMQ-8), and those a
    module that is a DMW ontology this server ships brings (`shipped_release_modules`): they
    change with DMW's code, are reviewed there and released by Johannes, so a project that
    loads them is not asked again. Synchronous."""
    added = new_terms(base_model, head_model)
    owned = moved_pins(
        upstream_modules(context, base), upstream_modules(context, head)
    ) | shipped_release_modules(head_model)
    if not owned:
        return added
    imported = imported_terms(head_model, owned)
    return tuple(iri for iri in added if iri not in imported)


def shipped_release_modules(head: ModelGraph) -> frozenset[str]:
    """The item IDs of the head's modules whose graph is exactly a DMW ontology this
    server ships, release or pre-release (`released_ontologies`), as a seed's
    `released_modules` loads it (J-15 a; built provisionally, awaiting acceptance). Told by
    content, never by name or version label. Synchronous."""
    shipped = _shipped_graphs()
    return frozenset(
        str(module.reference.item_id) for module in head.modules if module.graph.triples in shipped
    )


@cache
def _shipped_graphs() -> frozenset[frozenset[RdfTriple]]:
    """Each shipped ontology's canonical triples, as a module that loads it stores them."""
    syntax = OxigraphRdfSyntax()
    return frozenset(
        canonical_graph(
            syntax.parse_turtle(ontology.turtle, maximum_triples=_SHIPPED_TRIPLES).triples, syntax
        ).triples
        for ontology in released_ontologies()
    )


def upstream_modules(
    context: ContentContext, version: CollectionVersionRef
) -> UpstreamModules | None:
    """The pins the project binds to `upstream_modules`; `None` if it binds none, or if
    the artifact cannot be read, so that every new term gets the rules. Synchronous."""
    try:
        bound = bound_upstream_modules(context, version)
    except DmwError:
        return None
    return None if bound is None else bound[2]


def bound_upstream_modules(
    context: ContentContext, version: CollectionVersionRef
) -> tuple[VersionRef, StoredArtifact, UpstreamModules] | None:
    """The artifact the project binds to `upstream_modules`, with its pins; `None` if it
    binds none, `INVALID_VALUE` if it cannot be read or names a module twice (pins stored
    before admission refused that are ambiguous: no import plans on them and they exempt no
    term). Synchronous."""
    bound = _bound_artifact(context, version, UPSTREAM_MODULES_ROLE)
    if bound is None:
        return None
    if isinstance(bound, _Unreadable):
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            f"The artifact bound to the role {UPSTREAM_MODULES_ROLE} {bound.problem}.",
        )
    try:
        pins = UpstreamModules.model_validate(bound[1].content.content)
    except ValidationError as error:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "The upstream modules artifact does not follow its schema.",
            cause=error,
        ) from error
    require_one_pin_per_module(pins)
    return bound[0], bound[1], pins


def modified_upstream_items(
    context: ContentContext, version: CollectionVersionRef
) -> frozenset[str]:
    """The pinned items `version` holds changed in DMW since their import (`modified_items`);
    none when the project pins nothing or its pins can't be read. Synchronous."""
    pins = upstream_modules(context, version)
    return frozenset() if pins is None else _modified(context, version, pins)


def require_shareable_items(
    context: ContentContext,
    version: CollectionVersionRef,
    shared: Collection[ItemId] | None = None,
) -> None:
    """Refuse to publish `shared` of `version` (`None`: every item it holds) while one is a
    pinned item changed in DMW under a licence that forbids sharing derivatives
    (`require_shareable`; built provisionally 2026-12-09, awaiting acceptance). Pins that
    can't be read refuse too: nothing is published on a guess. Synchronous."""
    bound = bound_upstream_modules(context, version)
    if bound is None:
        return
    pins = bound[2]
    require_shareable(
        pins,
        _modified(context, version, pins),
        None if shared is None else {str(item) for item in shared},
    )


def _modified(
    context: ContentContext, version: CollectionVersionRef, pins: UpstreamModules
) -> frozenset[str]:
    """`modified_items` of the items `version` holds, by their stored files."""
    stored = _stored_items(context, version, pins)
    return modified_items(pins, {module: found[0] for module, found in stored.items()})


def _stored_items(
    context: ContentContext, version: CollectionVersionRef, pins: UpstreamModules
) -> dict[str, tuple[str, bytes]]:
    """Each pinned item `version` holds, by item ID: its stored file's SHA-256 and bytes."""
    items = searched_modules(context, version)
    stored: dict[str, tuple[str, bytes]] = {}
    for pin in pins.modules:
        found = pinned_item_file(items, pin.module)
        if found is not None:
            stored[pin.module] = (hashlib.sha256(found[1]).hexdigest(), found[1])
    return stored


def pinned_item_file(items: SearchedModules, module: str) -> tuple[VersionRef, bytes] | None:
    """The item a pin names (`module`) as `items` hold it, with its stored file; `None` if
    they hold none."""
    reference = items.own_item(PINNED_KINDS, ItemId.parse(module))
    stored = None if reference is None else items.read_blob(reference.version)
    return None if reference is None or stored is None else (reference, stored)


def changed_upstream_items(
    context: ContentContext, base: CollectionVersionRef, head: CollectionVersionRef
) -> tuple[ChangedUpstreamItem, ...]:
    """The pinned items `head` holds changed since their import (`modified_items`) whose
    stored file `base` holds otherwise: what a change set changes away from upstream, in pin
    order. Synchronous."""
    pins = upstream_modules(context, head)
    if pins is None:
        return ()
    at_head = _stored_items(context, head, pins)
    base_pins = upstream_modules(context, base)
    at_base = {} if base_pins is None else _stored_items(context, base, base_pins)
    modified = modified_items(pins, {module: found[0] for module, found in at_head.items()})
    return tuple(
        ChangedUpstreamItem(
            pin=pin,
            name=display_name(
                read_item_file(at_head[pin.module][1]).content.item_kind,
                at_head[pin.module][1],
                None,
            ),
            shareable=may_share_changed(pin),
        )
        for pin in pins.modules
        if pin.module in modified
        and at_head[pin.module][0] != (at_base.get(pin.module) or ("", b""))[0]
    )


def bound_vocabularies(
    context: ContentContext, version: CollectionVersionRef
) -> tuple[BoundVocabulary, ...]:
    """The vocabularies the project binds by role at `version`; none if it binds none. A
    bound artifact that cannot be read is a vocabulary with a problem, never none (TA-2).
    Synchronous."""
    bound = _bound_artifact(context, version, REFERENCE_VOCABULARIES_ROLE)
    if bound is None:
        return ()
    if isinstance(bound, _Unreadable):
        return (
            BoundVocabulary(
                name=REFERENCE_VOCABULARIES_ROLE,
                reference=None,
                turtle=None,
                trigger_properties=(),
                problem=f"the artifact bound to the role {bound.problem}",
            ),
        )
    descriptor_reference, descriptor = bound
    try:
        described = ReferenceVocabularies.model_validate(descriptor.content.content)
    except ValidationError:
        return (
            BoundVocabulary(
                name=descriptor.content.name,
                reference=descriptor_reference,
                turtle=None,
                trigger_properties=(),
                problem="the reference vocabularies artifact does not follow its schema",
            ),
        )
    project_triggers: tuple[str, ...] | None = None
    vocabularies: list[BoundVocabulary] = []
    modules = searched_modules(context, version)
    for described_vocabulary in described.vocabularies:
        triggers = described_vocabulary.trigger_properties
        if triggers is None:
            if project_triggers is None:
                project_triggers = project_trigger_properties(context, version)
            triggers = project_triggers
        artifact = modules.stored_item(
            (ProjectItemKind.ARTIFACT,), ItemId.parse(described_vocabulary.artifact)
        )
        found = _artifact(modules, artifact)
        if isinstance(found, _Unreadable):
            vocabularies.append(
                BoundVocabulary(
                    name=described_vocabulary.name,
                    reference=None,
                    turtle=None,
                    trigger_properties=tuple(triggers),
                    problem=f"the artifact it names {found.problem}",
                )
            )
            continue
        turtle = vocabulary_turtle(found[1].content)
        vocabularies.append(
            BoundVocabulary(
                name=described_vocabulary.name,
                reference=found[0],
                turtle=turtle,
                trigger_properties=tuple(triggers),
                problem=None if turtle is not None else "the artifact holds no fenced turtle block",
            )
        )
    return tuple(vocabularies)


def project_trigger_properties(
    context: ContentContext, version: CollectionVersionRef
) -> tuple[str, ...]:
    """The properties the project's term properties list under `trigger`. Synchronous."""
    bound = _bound_artifact(context, version, ROLE_TERM_PROPERTIES)
    if bound is None or isinstance(bound, _Unreadable):
        return ()
    try:
        properties = TermProperties.model_validate(bound[1].content.content)
    except ValidationError:
        return ()
    return properties.roles.get(TRIGGER_PROPERTY_ROLE, ())


class TermAlignmentService:
    __slots__ = ("_change_sets", "_context")

    def __init__(self, context: ContentContext, change_sets: ProjectChangeSetService) -> None:
        self._context = context
        self._change_sets = change_sets

    async def trigger_properties(self, version: CollectionVersionRef) -> tuple[str, ...]:
        """The properties the project's term properties list under `trigger` at a version."""
        await self._context.collection(version.collection_id, CollectionKind.PROJECT_CONTENT)
        return await in_worker_thread(lambda: project_trigger_properties(self._context, version))

    async def upstream_pins(self, version: CollectionVersionRef) -> UpstreamModules | None:
        """Where the project's pinned modules come from at a version (TA-2); `None` if it
        pins none or the pins cannot be read."""
        await self._context.collection(version.collection_id, CollectionKind.PROJECT_CONTENT)
        return await in_worker_thread(lambda: upstream_modules(self._context, version))

    async def modified_upstream(self, version: CollectionVersionRef) -> frozenset[str]:
        """The pinned items, by item ID, changed in DMW since their import at a version
        (`modified_upstream_items`)."""
        await self._context.collection(version.collection_id, CollectionKind.PROJECT_CONTENT)
        return await in_worker_thread(lambda: modified_upstream_items(self._context, version))

    async def require_shareable(
        self, version: CollectionVersionRef, shared: Collection[ItemId] | None = None
    ) -> None:
        """Refuse to make `shared` of a version public (`None`: all its items) while one is a
        pinned item changed in DMW under a licence that forbids sharing derivatives
        (`require_shareable_items`)."""
        await self._context.collection(version.collection_id, CollectionKind.PROJECT_CONTENT)
        await in_worker_thread(lambda: require_shareable_items(self._context, version, shared))

    async def upstream_changes(self, change_set_id: ChangeSetId) -> tuple[ChangedUpstreamItem, ...]:
        """The pinned items the change set changes away from their upstream file
        (`changed_upstream_items`), for its review."""
        compared = await self._change_sets.compared_versions(change_set_id)
        await self._context.collection(compared.collection_id, CollectionKind.PROJECT_CONTENT)
        head = CollectionVersionRef(collection_id=compared.collection_id, commit=compared.head)
        base = CollectionVersionRef(collection_id=compared.collection_id, commit=compared.base)
        return await in_worker_thread(lambda: changed_upstream_items(self._context, base, head))

    async def module_updates(self, change_set_id: ChangeSetId) -> tuple[ModuleUpdate, ...]:
        """The upstream modules the change set moves to another file (an import or a repin),
        with commits and releases before and after; empty for any other change set."""
        compared = await self._change_sets.compared_versions(change_set_id)
        await self._context.collection(compared.collection_id, CollectionKind.PROJECT_CONTENT)
        head = CollectionVersionRef(collection_id=compared.collection_id, commit=compared.head)
        base = CollectionVersionRef(collection_id=compared.collection_id, commit=compared.base)

        def read() -> tuple[ModuleUpdate, ...]:
            base_pins = upstream_modules(self._context, base)
            head_pins = upstream_modules(self._context, head)
            if not changed_pins(base_pins, head_pins):
                return ()
            return module_updates(
                base_pins,
                head_pins,
                read_model_graph(self._context, base),
                read_model_graph(self._context, head),
            )

        return await in_worker_thread(read)

    async def change_set_alignments(self, change_set_id: ChangeSetId) -> ChangeSetAlignments:
        compared = await self._change_sets.compared_versions(change_set_id)
        await self._context.collection(compared.collection_id, CollectionKind.PROJECT_CONTENT)
        head = CollectionVersionRef(collection_id=compared.collection_id, commit=compared.head)
        base = CollectionVersionRef(collection_id=compared.collection_id, commit=compared.base)

        def read() -> ChangeSetAlignments:
            head_model = read_model_graph(self._context, head)
            added = aligned_new_terms(
                self._context,
                base,
                head,
                base_model=read_model_graph(self._context, base),
                head_model=head_model,
            )
            vocabularies = bound_vocabularies(self._context, head)
            problems = [
                f"{vocabulary.name}: {vocabulary.problem}"
                for vocabulary in vocabularies
                if vocabulary.problem is not None
            ]
            references: list[ReferenceVocabularyModel] = []
            for vocabulary in vocabularies:
                if vocabulary.reference is None or vocabulary.turtle is None:
                    continue
                try:
                    model = self._parsed(vocabulary.name, vocabulary.reference, vocabulary.turtle)
                except DmwError as error:
                    problems.append(f"{vocabulary.name}: {error.message}")
                    continue
                references.append(ReferenceVocabularyModel(name=vocabulary.name, model=model))
            return ChangeSetAlignments(
                base=compared.base,
                head=compared.head,
                vocabularies=tuple(vocabulary.name for vocabulary in vocabularies),
                problems=tuple(problems),
                alignments=term_alignments(
                    head_model,
                    added,
                    references,
                    project_trigger_properties(self._context, head),
                ),
            )

        return await in_worker_thread(read)

    def _parsed(self, name: str, reference: VersionRef, turtle: str) -> ModelGraph:
        rdf = self._context.item_files.rdf
        parsed = rdf.syntax.parse_turtle(
            turtle.encode(), maximum_triples=rdf.limits.maximum_item_triples
        )
        return model_graph(
            (
                ModuleGraph(
                    reference=reference,
                    name=name,
                    prefixes=parsed.prefixes,
                    graph=canonical_graph(parsed.triples, rdf.syntax),
                ),
            )
        )


@dataclass(frozen=True, slots=True)
class _Unreadable:
    """Why a named artifact could not be read, as the end of a sentence."""

    problem: str


def _bound_artifact(
    context: ContentContext, version: CollectionVersionRef, role: str
) -> tuple[VersionRef, StoredArtifact] | _Unreadable | None:
    """The artifact bound to `role`; `None` only if the project binds nothing to it."""
    modules = searched_modules(context, version)
    bound = modules.role_item(role, (ProjectItemKind.ARTIFACT,))
    return None if bound is None else _artifact(modules, bound.reference)


def _artifact(
    modules: SearchedModules, reference: VersionRef | None
) -> tuple[VersionRef, StoredArtifact] | _Unreadable:
    """The artifact at `reference`, where the catalogue found it; `None`: it found none."""
    content = None if reference is None else modules.read_blob(reference.version)
    if reference is None or content is None:
        return _Unreadable("does not exist")
    try:
        return reference, parse_artifact(content)
    except DmwError:
        return _Unreadable("is not a readable artifact")
