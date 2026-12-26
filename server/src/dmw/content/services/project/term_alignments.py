"""Term alignment against the reference vocabularies a project binds (checks.md TA).

Reads the bound vocabularies and the project's trigger properties at a content version,
builds the model check's context graphs from them, and answers the review's read of each
new term's alignment (TA-6). The rules themselves are reviewed shapes; nothing here
decides whether an alignment is right.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache
from typing import TYPE_CHECKING, Final

from pydantic import ValidationError

from dmw.content.domain.collections import CollectionKind
from dmw.content.ontology.model_graph import ModuleGraph, held_modules, model_graph
from dmw.content.process.reference_vocabularies import (
    REFERENCE_VOCABULARIES_ROLE,
    TRIGGER_PROPERTY_ROLE,
    ReferenceVocabularies,
    vocabulary_turtle,
)
from dmw.content.process.term_properties import TermProperties
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.rdf.canonical_graphs import canonical_graph
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.version_catalog import searched_modules
from dmw.content.services.project.bound_artifacts import (
    UnreadableArtifact,
    bound_artifact,
    stored_artifact,
)
from dmw.content.services.project.ontology import read_model_graph
from dmw.content.services.project.upstream_pins import (
    changed_upstream_items,
    modified_upstream_items,
    pinned_repositories,
    require_shareable_items,
    upstream_modules,
)
from dmw.content.term_alignment.alignments import ReferenceVocabularyModel, term_alignments
from dmw.content.term_alignment.context_graphs import (
    BoundVocabulary,
    change_context_graph,
    new_terms,
    reference_vocabularies_graph,
)
from dmw.content.term_alignment.upstream_modules import (
    UpstreamModules,
    changed_pins,
    imported_terms,
    module_updates,
    moved_pins,
)
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.kernel.released_ontologies import released_ontologies

if TYPE_CHECKING:
    from collections.abc import Collection

    from dmw.content.ontology.model_graph import ModelGraph
    from dmw.content.rdf.terms import RdfTriple
    from dmw.content.services.change_sets.project_change_sets import ProjectChangeSetService
    from dmw.content.services.context import ContentContext
    from dmw.content.term_alignment.alignments import TermAlignment
    from dmw.content.term_alignment.upstream_licences import ChangedUpstreamItem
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
    head that adds terms to align, compared with `base`. Without it a head and its merged
    version ask the same where nothing else was merged meanwhile, so the version reads the
    head's report while it is kept (`CheckResultCache`). Synchronous."""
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
    if not added:
        return (reference,)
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
    upstream module brings in the change that adds or moves its pin (OMQ-8), those of a
    module `head` holds (`held_modules`: another module imports it, pinned or not, as SKOS,
    which has no Git source to pin), and those a module that is a DMW ontology this server
    ships brings (`shipped_release_modules`): they change with DMW's code, are reviewed there
    and released by Johannes, so a project that loads them is not asked again. Synchronous."""
    added = new_terms(base_model, head_model)
    owned = (
        _moved_pin_modules(context, base, head)
        | shipped_release_modules(head_model)
        | _held_module_ids(head_model, pinned_repositories(context, head))
    )
    brought = imported_terms(head_model, owned) if owned else frozenset()
    return tuple(iri for iri in added if iri not in brought)


def pin_brought_terms(
    context: ContentContext,
    base: CollectionVersionRef,
    head: CollectionVersionRef,
    head_model: ModelGraph,
) -> frozenset[str]:
    """The terms an upstream owner brings in the change from `base` to `head`: those of the
    modules whose pin the change adds or moves to another source file (OMQ-8), by the
    alignment rules' own `imported_terms`. Their shapes violations are their owner's: listed
    but never counted as introduced (package ontology-imports, the orchestrator's decision
    2(a) of 10 Dec). A shipped DMW ontology, which
    the alignment rules also leave out, is not among them: a change's new shape still blocks
    on its terms. Synchronous."""
    owned = _moved_pin_modules(context, base, head)
    return imported_terms(head_model, owned) if owned else frozenset()


def _held_module_ids(model: ModelGraph, repositories: dict[str, str]) -> frozenset[str]:
    """The item IDs of the modules `model` holds: reasoned on, never the project's own."""
    if not repositories:
        return frozenset()
    return held_modules(
        {str(module.reference.item_id): module.graph.triples for module in model.modules},
        repositories,
    )


def _moved_pin_modules(
    context: ContentContext, base: CollectionVersionRef, head: CollectionVersionRef
) -> frozenset[str]:
    return moved_pins(upstream_modules(context, base), upstream_modules(context, head))


def shipped_release_modules(head: ModelGraph) -> frozenset[str]:
    """The item IDs of the head's modules whose graph is exactly a DMW ontology this
    server ships, release or pre-release (`released_ontologies`), as a seed's
    `released_modules` loads it (J-15 a). Told by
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


def bound_vocabularies(
    context: ContentContext, version: CollectionVersionRef
) -> tuple[BoundVocabulary, ...]:
    """The vocabularies the project binds by role at `version`; none if it binds none. A
    bound artifact that cannot be read is a vocabulary with a problem, never none (TA-2).
    Synchronous."""
    bound = bound_artifact(context, version, REFERENCE_VOCABULARIES_ROLE)
    if bound is None:
        return ()
    if isinstance(bound, UnreadableArtifact):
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
        found = stored_artifact(modules, artifact)
        if isinstance(found, UnreadableArtifact):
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
    bound = bound_artifact(context, version, ROLE_TERM_PROPERTIES)
    if bound is None or isinstance(bound, UnreadableArtifact):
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
        return await self.module_updates_between(base, head)

    async def module_updates_between(
        self, base: CollectionVersionRef, head: CollectionVersionRef
    ) -> tuple[ModuleUpdate, ...]:
        """`module_updates` of `head` against `base`, two versions of one project's content."""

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
