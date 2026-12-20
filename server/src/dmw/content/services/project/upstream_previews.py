"""What an upstream import would do, before anyone starts it (#289; built provisionally
2026-12-18, awaiting acceptance).

The import's own read and edits (`UpstreamImports.planned_edits`, refused as the import refuses
them) are written as a commit that no ref names on the version the person reads
(`prospective_commit`). That commit is then read as the import's review reads its head: the
modules' releases (`module_updates`), the term changes and the items that use them (the
conflict check's `outcome`), and what the merge would refuse in the document view
(`DocumentViewAdmission`, issue #283). Nothing is proposed and nothing is stored. The costly
checks (reasoning, shapes) run on the change set the import opens.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, final

from dmw.content.conflicts.model import FindingKind, TermChangeKind
from dmw.content.services.change_sets.change_set_heads import touched_items
from dmw.content.services.change_sets.edit_planning import NO_LIBRARY_PINS, plan_project_edits
from dmw.content.services.context import in_worker_thread
from dmw.content.versioning.branch_operations import prospective_commit
from dmw.content.versioning.ports import CommitDescription
from dmw.kernel.refs import CollectionVersionRef

if TYPE_CHECKING:
    from collections.abc import Collection

    from dmw.content.conflicts.conflict_checker import ConflictChecker
    from dmw.content.conflicts.model import ConflictOutcome, FindingItem, TermChange
    from dmw.content.project.item_kinds import ItemLocation
    from dmw.content.services.change_sets.document_view_admission import (
        DocumentViewAdmission,
        ViewBlock,
    )
    from dmw.content.services.context import ContentContext
    from dmw.content.services.process.project_libraries import ProjectLibraryService
    from dmw.content.services.project.term_alignments import TermAlignmentService
    from dmw.content.services.project.upstream_imports import UpstreamImports
    from dmw.content.term_alignment.upstream_modules import ModuleUpdate
    from dmw.kernel.ids import ItemId, ProjectId, UserId
    from dmw.kernel.refs import GitObjectId


@dataclass(frozen=True, slots=True)
class BrokenItem:
    """An item the import leaves as it is that names terms the import removes or renames:
    what it would break, unless the item is revised with it."""

    item: FindingItem
    terms: tuple[str, ...]
    renamed_to: tuple[str | None, ...]
    """Per term, its new name where the import renames it."""


@dataclass(frozen=True, slots=True)
class UpstreamPreview:
    """What importing the upstream `commit` would change, break and be refused for."""

    commit: str
    module_updates: tuple[ModuleUpdate, ...]
    term_changes: tuple[TermChange, ...]
    broken: tuple[BrokenItem, ...]
    other_uses: int
    """Items the import leaves as they are that use a term whose meaning it changes otherwise:
    the review lists them."""
    document_view: tuple[ViewBlock, ...]
    """What the merge would refuse in the document view the project binds."""


def broken_items(
    outcome: ConflictOutcome, touched: Collection[ItemId]
) -> tuple[tuple[BrokenItem, ...], int]:
    """From a conflict check's `outcome`, the items not in `touched` that use a term the head
    removes (a renamed term is removed under its old name), one per item in the outcome's
    order, and how many other untouched items use a changed term. Pure."""
    removed: dict[ItemId, BrokenItem] = {}
    using: set[ItemId] = set()
    for finding in outcome.findings:
        item = finding.item
        if finding.kind is not FindingKind.TERM_USED or item is None or finding.term is None:
            continue
        if item.item_id in touched:
            continue
        using.add(item.item_id)
        if TermChangeKind.REMOVED not in finding.term_change_kinds:
            continue
        known = removed.get(item.item_id)
        removed[item.item_id] = BrokenItem(
            item=item,
            terms=(*(known.terms if known else ()), finding.term),
            renamed_to=(*(known.renamed_to if known else ()), finding.renamed_to),
        )
    return tuple(removed.values()), len(using - removed.keys())


@final
class UpstreamPreviews:
    __slots__ = ("_alignments", "_conflicts", "_context", "_imports", "_libraries", "_views")

    def __init__(  # noqa: PLR0913, PLR0917 - the reads one preview composes; each its own type
        self,
        context: ContentContext,
        imports: UpstreamImports,
        libraries: ProjectLibraryService,
        conflicts: ConflictChecker,
        views: DocumentViewAdmission,
        alignments: TermAlignmentService,
    ) -> None:
        self._context = context
        self._imports = imports
        self._libraries = libraries
        self._conflicts = conflicts
        self._views = views
        self._alignments = alignments

    async def preview(
        self,
        project_id: ProjectId,
        version: CollectionVersionRef,
        named: str,
        *,
        person: UserId,
    ) -> UpstreamPreview | None:
        """What importing the line `named` at `version` would do, read through `person`'s
        grants as their import Run would read it; `None` when the pins name that version
        already. Refused as the import would refuse it."""
        planned = await self._imports.planned_edits(project_id, version, named, person=person)
        if planned is None:
            return None
        collection = version.collection_id
        plan = await plan_project_edits(
            self._context,
            self._libraries,
            collection,
            version.commit,
            [edit.to_edit() for edit in planned.edits],
            admit_pins=NO_LIBRARY_PINS,
        )
        store = self._context.open_store(collection)

        def written() -> tuple[GitObjectId, tuple[ItemLocation, ...]]:
            commit = prospective_commit(
                store,
                parent=version.commit,
                changes=plan.changes,
                description=CommitDescription(message=plan.message, author=person),
            )
            return commit, touched_items(store, version.commit, commit)

        commit, touched = await in_worker_thread(written)
        head = CollectionVersionRef(collection, commit)
        outcome = await self._conflicts.outcome(
            collection_id=collection, base=version.commit, head=commit, touched=touched
        )
        broken, other_uses = broken_items(outcome, {location.item_id for location in touched})
        return UpstreamPreview(
            commit=planned.commit,
            module_updates=await self._alignments.module_updates_between(version, head),
            term_changes=outcome.term_changes,
            broken=broken,
            other_uses=other_uses,
            document_view=await self._views.brought_between(collection, version.commit, commit),
        )
