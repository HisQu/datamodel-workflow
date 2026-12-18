"""The merge admission of a project's document view (document-view.md DV-3): a change set
after which the item bound to `abox_view` is no document view, or names a term the merged data
model, with its pinned libraries, lacks in the role the view uses it, is refused, naming the
field and the term, so the change set is fixed in the same change (a renamed term with its view).

Only what the change brings blocks: a problem the target already has is not this change's, as
shapes violations are judged (reviews.md R-3). A term the model makes the super-property or
super-class of its own terms counts as declared (`_with_super_terms`). Judged on the tree the
merge makes from `target_head`, the head the merge moves from. Terms resolve by the terms
gate's rule (`shape_term_references.unresolved_terms`), the one checker the shapes use too. A
project that binds no view reads its documents generically: nothing to check.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.content.domain.collections import CollectionKind
from dmw.content.ontology.model_graph import RDFS_SUBCLASS_OF, RDFS_SUBPROPERTY_OF
from dmw.content.process.abox_view import ABOX_VIEW_ROLE, ABOX_VIEW_SCHEMA, AboxView, TermRole
from dmw.content.process.artifacts import artifact_content_as
from dmw.content.process.definition_context import DefinitionProblem
from dmw.content.process.definition_rules import invalid_definitions
from dmw.content.process.definition_values import RoleItemSelector
from dmw.content.process.selectors import OntologyTermKind
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.rdf.terms import Iri
from dmw.content.services.change_sets.change_set_heads import touched_items
from dmw.content.services.change_sets.document_view_updates import view_update
from dmw.content.services.change_sets.shape_term_references import (
    ShapeTermRole,
    unresolved_terms,
)
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.model_closure import ClosureView
from dmw.content.versioning.branch_operations import prospective_merge
from dmw.content.versioning.ports import CommitDescription
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import CollectionVersionRef, VersionRef

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.conflicts.model import TermChange
    from dmw.content.domain.change_sets import ChangeSetRecord
    from dmw.content.ontology.model_graph import ModelGraph
    from dmw.content.services.change_sets.document_view_updates import ViewUpdate
    from dmw.content.services.context import ContentContext
    from dmw.content.services.process.process_items import ProcessItemService
    from dmw.content.services.project.ontology import OntologyService
    from dmw.kernel.ids import CollectionId
    from dmw.kernel.refs import GitObjectId

_VIEW_INPUTS: Final = frozenset({ProjectItemKind.ARTIFACT, ProjectItemKind.ONTOLOGY_MODULE})
"""What a view's check reads: the bindings, the view and the pins (artifacts), the modules."""
_BINDING: Final = f"roles.{ABOX_VIEW_ROLE}"
_TERM_KEY_LENGTH: Final = 4
"""A term problem's key: the item, the place, the term and its role (`view_problems`)."""


@dataclass(frozen=True, slots=True)
class ViewBlock:
    """One view problem a merge would bring: its field, and the term with the role the view
    uses it in; both `None` where the bound item is no document view at all."""

    problem: DefinitionProblem
    term: str | None
    role: TermRole | None

    @classmethod
    def of(cls, key: tuple[str, ...], problem: DefinitionProblem) -> ViewBlock:
        """From a problem as `DocumentViewAdmission.problems` keys it."""
        if len(key) == _TERM_KEY_LENGTH:
            role: TermRole = "class" if key[3] == "class" else "property"
            return cls(problem=problem, term=key[2], role=role)
        return cls(problem=problem, term=None, role=None)


@final
class DocumentViewAdmission:
    __slots__ = ("_context", "_items", "_ontology")

    def __init__(
        self, context: ContentContext, items: ProcessItemService, ontology: OntologyService
    ) -> None:
        self._context = context
        self._items = items
        self._ontology = ontology

    async def require_mergeable(
        self, record: ChangeSetRecord, head: GitObjectId, target_head: GitObjectId | None
    ) -> None:
        """Refuses with `DEFINITION_INVALID` a merge of `head` onto `target_head` that brings a
        view problem, each with its field (`path`) and term (`message`)."""
        brought = await self.brought(record, head, target_head)
        if brought:
            raise invalid_definitions([block.problem for block in brought])

    async def brought_now(
        self, record: ChangeSetRecord, head: GitObjectId
    ) -> tuple[ViewBlock, ...]:
        """What would refuse merging `head` onto `main` as it is now: what the review shows
        with the other merge blocks before anyone presses Merge (reviews.md R-3)."""
        store = self._context.open_store(record.collection_id)
        main = await in_worker_thread(lambda: store.read_reference(self._context.main_branch))
        return await self.brought(record, head, main)

    async def brought(
        self, record: ChangeSetRecord, head: GitObjectId, target_head: GitObjectId | None
    ) -> tuple[ViewBlock, ...]:
        """The view problems a merge of `head` onto `target_head` brings. A change set that
        touches no artifact and no ontology module is not read further."""
        found = await self._context.records.collections.find(record.collection_id)
        if target_head is None or found is None or found.kind is not CollectionKind.PROJECT_CONTENT:
            return ()
        store = self._context.open_store(record.collection_id)

        def merged() -> GitObjectId | None:
            common = store.merge_base(target_head, head) or record.base_commit
            if not any(item.kind in _VIEW_INPUTS for item in touched_items(store, common, head)):
                return None
            commit = prospective_merge(
                store,
                target_head=target_head,
                change_set_head=head,
                description=CommitDescription(
                    message=f"Prospective merge of change set '{record.title}'",
                    author=record.opened_by,
                ),
            )
            return None if isinstance(commit, tuple) else commit  # the merge refuses conflicts

        after = await in_worker_thread(merged)
        if after is None:
            return ()
        return await self.brought_between(record.collection_id, target_head, after)

    async def brought_between(
        self, collection: CollectionId, before: GitObjectId, after: GitObjectId
    ) -> tuple[ViewBlock, ...]:
        """The view problems `after` has that `before` lacks: what a merge that makes
        `after` from `before` would be refused for, as an import's dry run shows it (#289)."""
        before_problems = await self.problems(CollectionVersionRef(collection, before))
        after_problems = await self.problems(CollectionVersionRef(collection, after))
        return tuple(
            ViewBlock.of(key, problem)
            for key, problem in after_problems.items()
            if key not in before_problems
        )

    async def update_offer(
        self,
        record: ChangeSetRecord,
        head: GitObjectId,
        blocks: Sequence[ViewBlock],
        changes: Sequence[TermChange],
    ) -> ViewUpdate | None:
        """The update of the view bound at `head` that clears `blocks` in the same change set,
        given the change's term `changes` (`view_update`, #283); `None` where it cannot."""
        if not blocks:
            return None
        version = CollectionVersionRef(record.collection_id, head)
        try:
            reference = await self._items.item_reference(
                version, RoleItemSelector(role=ABOX_VIEW_ROLE)
            )
            artifact = await self._items.open_artifact(reference)
        except DmwError as error:
            if error.code is not ErrorCode.RESOURCE_NOT_FOUND:
                raise
            return None
        return view_update(reference, artifact, blocks, changes)

    async def problems(
        self, version: CollectionVersionRef
    ) -> dict[tuple[str, ...], DefinitionProblem]:
        """What is wrong with the document view the project binds at `version`, none unbound;
        each by what it is: the bound item, the field without list positions, the term and its
        role, so a reordered list keeps its problems and a moved term is a new one."""
        try:
            reference = await self._items.item_reference(
                version, RoleItemSelector(role=ABOX_VIEW_ROLE)
            )
            artifact = await self._items.open_artifact(reference)
        except DmwError as error:
            if error.code is not ErrorCode.RESOURCE_NOT_FOUND:
                raise
            if error.details.get("resource_kind") == "role":
                return {}
            # The missing or other item the role names, so another such target is a new problem.
            item_id, other = error.details.get("item_id"), error.details.get("reference")
            target = str(VersionRef.parse(str(other)).item_id) if other else str(item_id)
            message = "The bound item is no artifact of the project."
            return {(_BINDING, target): DefinitionProblem(_BINDING, message)}
        item = str(reference.item_id)
        if artifact.schema_name != ABOX_VIEW_SCHEMA:
            message = f"The artifact '{artifact.name}' is no document view ({ABOX_VIEW_SCHEMA})."
            return {(_BINDING, item): DefinitionProblem(_BINDING, message)}
        view = artifact_content_as(artifact, ABOX_VIEW_SCHEMA, AboxView)
        # The terms the view may name: the version's whole closure, its pinned libraries' modules
        # included, as the web app's term cards list them (DV-3).
        return view_problems(
            item, view, await self._ontology.model_graph(version, ClosureView.WHOLE)
        )


def view_problems(
    item: str, view: AboxView, model: ModelGraph
) -> dict[tuple[str, ...], DefinitionProblem]:
    """Each term `view` (item `item`) names that `model` lacks in the role the view uses it, keyed
    as `DocumentViewAdmission.problems` keys them. Pure, so a seed's view is judged as a merge
    judges it."""
    kinds = _with_super_terms({iri: term.kind for iri, term in model.terms.items()}, model)
    return {
        (item, named.place, named.iri, named.role): DefinitionProblem(
            f"{ABOX_VIEW_ROLE}.{named.field}",
            f"<{unresolved.iri}> is no {unresolved.role} of the data model.",
        )
        for named in view.named_terms()
        for unresolved in unresolved_terms(
            (Iri(named.iri),), ShapeTermRole(named.role), named.field, kinds
        )
    }


def _with_super_terms(
    kinds: dict[str, OntologyTermKind], model: ModelGraph
) -> dict[str, OntologyTermKind]:
    """`kinds` with each term the model names as the super-property of one of its properties,
    or the super-class of one of its classes, of that kind: RDFS relates only properties by
    `rdfs:subPropertyOf` and classes by `rdfs:subClassOf`, so the model declares them by its own
    axioms (such as an imported `prov:wasDerivedFrom` above a module's own property). A
    declaration wins."""
    supers = dict(kinds)
    for triple in model.triples:
        below = kinds.get(triple.subject.value) if isinstance(triple.subject, Iri) else None
        if below is None or not isinstance(triple.object, Iri):
            continue
        is_super_property = triple.predicate == RDFS_SUBPROPERTY_OF and below is not (
            OntologyTermKind.CLASS
        )
        is_super_class = triple.predicate == RDFS_SUBCLASS_OF and below is OntologyTermKind.CLASS
        if is_super_property or is_super_class:
            supers.setdefault(triple.object.value, below)
    return supers
