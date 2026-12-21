"""Run the conflict check on one change-set head and store it (reviews.md R-5), or on any
head without storing it (`outcome`).

Gathers the five inputs (term changes between the base and head models, connected items'
usages, check regressions, the rules, the limit), calls the pure functions, and stores the
run. The base is checked once per change set, and only when the change set touches what
the model consists of.
"""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING, Final, final

from dmw.content.conflicts.derived_sources import derived_source_findings
from dmw.content.conflicts.duplicates import possible_duplicates
from dmw.content.conflicts.findings import check_regressions, conflict_outcome
from dmw.content.conflicts.item_usage import connected_item_usages, finding_item_of
from dmw.content.conflicts.model import ConflictCheckId, ConflictCheckRun
from dmw.content.conflicts.term_changes import module_term_changes, term_changes
from dmw.content.ontology.model_graph import own_model
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.project.project_repository import read_item_version
from dmw.content.rdf.canonical_graphs import CanonicalGraph
from dmw.content.services.change_sets.check_runs import base_check_run
from dmw.content.services.change_sets.head_checks import store_while_open
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.model_closure import version_types
from dmw.content.services.project.upstream_pins import pinned_repositories
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import CollectionVersionRef, VersionRef

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.conflicts.findings import CheckRegression
    from dmw.content.conflicts.model import ConflictOutcome, FindingItem
    from dmw.content.domain.project_items import CheckRun
    from dmw.content.ontology.model_graph import ModelGraph
    from dmw.content.project.item_kinds import ItemLocation
    from dmw.content.services.context import ContentContext
    from dmw.content.services.project.ontology import OntologyService
    from dmw.kernel.ids import ChangeSetId, CollectionId, ItemId
    from dmw.kernel.refs import GitObjectId

MODEL_ITEM_KINDS: Final = frozenset(
    {
        ProjectItemKind.ONTOLOGY_MODULE,
        ProjectItemKind.SHAPES,
        ProjectItemKind.FEW_SHOT_EXAMPLE,
        ProjectItemKind.DERIVATION_RULE,
    }
)
"""Kinds whose change can make a check regress, so the base is checked too."""
_EMPTY_GRAPH: Final = CanonicalGraph(frozenset())


@final
class ConflictChecker:
    __slots__ = ("_context", "_ontology")

    def __init__(self, context: ContentContext, ontology: OntologyService) -> None:
        self._context = context
        self._ontology = ontology

    async def check(  # noqa: PLR0913 - what one run is about, by keyword
        self,
        *,
        change_set_id: ChangeSetId,
        collection_id: CollectionId,
        base: GitObjectId,
        head: GitObjectId,
        touched: Sequence[ItemLocation],
        head_check_run: CheckRun | None,
    ) -> ConflictCheckRun:
        regressions, base_checked = await self._regressions(
            change_set_id, collection_id, base, touched, head_check_run
        )
        outcome = await self.outcome(
            collection_id=collection_id,
            base=base,
            head=head,
            touched=touched,
            regressions=regressions,
        )
        run = ConflictCheckRun(
            conflict_check_id=ConflictCheckId.generate(),
            change_set_id=change_set_id,
            version=CollectionVersionRef(collection_id=collection_id, commit=head),
            base_commit=base,
            ran_at=self._context.now(),
            rules=self._context.conflict_rules,
            outcome=outcome,
            base_checked=base_checked,
        )
        insert = partial(self._context.records.conflict_checks.insert, run)
        await store_while_open(self._context, change_set_id, insert)
        return run

    async def outcome(
        self,
        *,
        collection_id: CollectionId,
        base: GitObjectId,
        head: GitObjectId,
        touched: Sequence[ItemLocation],
        regressions: Sequence[CheckRegression] = (),
    ) -> ConflictOutcome:
        """The findings of `head` against `base`, stored nowhere: a change set's run stores
        them (`check`), an import's dry run only shows them (#289)."""
        base_graph = await self._ontology.model_graph(
            CollectionVersionRef(collection_id=collection_id, commit=base)
        )
        head_graph = await self._ontology.model_graph(
            CollectionVersionRef(collection_id=collection_id, commit=head)
        )
        context = self._context
        at_base = CollectionVersionRef(collection_id=collection_id, commit=base)
        at_head = CollectionVersionRef(collection_id=collection_id, commit=head)
        # A vocabulary the model holds because a module imports it from another repository is
        # never the project's change (package held-imports):
        # its terms change with their owner, as its checks never judge it.
        base_model, head_model = await in_worker_thread(
            lambda: (
                own_model(base_graph, pinned_repositories(context, at_base)),
                own_model(head_graph, pinned_repositories(context, at_head)),
            )
        )
        changes = term_changes(base_model, head_model)
        changed_terms = frozenset(change.iri for change in changes)
        own_changes = _own_changes(base_model, head_model)
        store = context.open_store(collection_id)
        usages = await in_worker_thread(
            lambda: connected_item_usages(
                store,
                head,
                codec=context.item_files,
                types=version_types(context, at_head, store),
                changed_terms=changed_terms,
                own_changes=own_changes,
            )
        )
        return conflict_outcome(
            changes,
            usages,
            regressions,
            rules=context.conflict_rules,
            maximum_listed=context.maximum_listed_conflict_findings,
            additional_findings=await in_worker_thread(
                lambda: (
                    derived_source_findings(store, head, touched, context.item_files)
                    + possible_duplicates(
                        context.process_indexes.at(
                            at_base,
                            store,
                            context.item_files,
                            context.step_catalogue,
                            version_types(context, at_base, store),
                        ).items,
                        context.process_indexes.at(
                            at_head,
                            store,
                            context.item_files,
                            context.step_catalogue,
                            version_types(context, at_head, store),
                        ).items,
                        threshold=context.possible_duplicate_similarity,
                    )
                )
            ),
        )

    async def _regressions(
        self,
        change_set_id: ChangeSetId,
        collection_id: CollectionId,
        base: GitObjectId,
        touched: Sequence[ItemLocation],
        head_check_run: CheckRun | None,
    ) -> tuple[tuple[CheckRegression, ...], bool]:
        if head_check_run is None or not any(item.kind in MODEL_ITEM_KINDS for item in touched):
            return (), False
        base_run = await base_check_run(
            self._context,
            change_set_id=change_set_id,
            base=CollectionVersionRef(collection_id=collection_id, commit=base),
            project_id=None,
        )
        store = self._context.open_store(collection_id)
        codec = self._context.item_files

        def item_of(check_id: str) -> FindingItem | None:
            try:
                reference = VersionRef.parse(check_id)
            except DmwError:
                return None
            version = read_item_version(store, reference, codec)
            return finding_item_of(version) if version is not None else None

        regressions = await in_worker_thread(
            lambda: check_regressions(base_run.report, head_check_run.report, item_of)
        )
        return regressions, True


def _own_changes(base: ModelGraph, head: ModelGraph) -> dict[ItemId, frozenset[str]]:
    """Per ontology module, the terms its own change changes, by the same rule as the whole
    model's (a term it only newly points to is not among them)."""
    base_modules = {module.reference.item_id: module for module in base.modules}
    head_modules = {module.reference.item_id: module for module in head.modules}
    own: dict[ItemId, frozenset[str]] = {}
    for item_id in base_modules.keys() | head_modules.keys():
        old, new = base_modules.get(item_id), head_modules.get(item_id)
        if old is not None and new is not None and old.graph == new.graph:
            continue
        changes = module_term_changes(
            item_id,
            old.graph if old is not None else _EMPTY_GRAPH,
            new.graph if new is not None else _EMPTY_GRAPH,
        )
        own[item_id] = frozenset(change.iri for change in changes)
    return own
