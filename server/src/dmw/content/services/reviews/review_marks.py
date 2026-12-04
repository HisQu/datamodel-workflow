"""Review units and marks of a change set (curation-ui.md CU-2, CU-5).

The units are computed from the whole diff of the head (not the capped listing), so their
digests are exact. A mark names the head and the unit's digest there; a `needs_change`
mark's note is a comment on the unit's subject, so it can be discussed at once (R-7).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, final

from dmw.content.conflicts.term_changes import term_changes
from dmw.content.discussions.model import DiscussionSubject, SubjectKind
from dmw.content.ontology.class_expressions import definition_changes
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.project.library_edits import library_edits
from dmw.content.project.project_repository import list_item_files
from dmw.content.reviews.bulk import bulk_mark_refusals
from dmw.content.reviews.marks import (
    MarkHistoryEntry,
    MarkVerdict,
    ReviewMark,
    current_marks,
)
from dmw.content.reviews.units import (
    CONVERSATION_UNIT_KEY,
    ModuleDiff,
    OtherItemChange,
    UnitInputs,
    UnitKind,
    review_units,
    units_by_key,
)
from dmw.content.services.change_sets.change_set_heads import touched_items
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.version_catalog import library_blob_reader_at
from dmw.content.versioning.blob_reads import required_blob
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import CollectionVersionRef

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.content.conflicts.model import ConflictFinding
    from dmw.content.discussions.model import CommentId
    from dmw.content.ontology.class_expressions import DefinitionChange
    from dmw.content.reviews.bulk import BulkRefusal
    from dmw.content.reviews.marks import MarkView
    from dmw.content.reviews.units import ReviewUnit
    from dmw.content.services.change_sets.project_change_sets import ProjectChangeSetService
    from dmw.content.services.context import ContentContext
    from dmw.content.services.project.ontology import OntologyService
    from dmw.content.services.reviews.discussions import DiscussionService
    from dmw.content.services.reviews.review_requests import ReviewRequestService
    from dmw.kernel.checks import CheckResult
    from dmw.kernel.ids import ChangeSetId, UserId
    from dmw.kernel.refs import GitObjectId


@dataclass(frozen=True, slots=True)
class ReviewUnitsState:
    """A head's review units, and the conflict findings and check results behind them."""

    head: GitObjectId
    units: tuple[ReviewUnit, ...]
    findings: tuple[ConflictFinding, ...]
    check_results: tuple[CheckResult, ...]
    definitions: Mapping[str, DefinitionChange]
    """The changed classes whose definition differs, before and after, by IRI."""


@dataclass(frozen=True, slots=True)
class UnitsAndMarks:
    head: GitObjectId
    units: tuple[ReviewUnit, ...]
    marks: tuple[MarkView, ...]
    bulk_refusals: Mapping[str, BulkRefusal]
    """By unit key, why a unit isn't marked OK in bulk; one not listed may be (CU-9)."""
    definitions: Mapping[str, DefinitionChange]


@final
class ReviewMarkService:
    __slots__ = (
        "_context",
        "_discussions",
        "_ontology",
        "_project_change_sets",
        "_review_requests",
    )

    def __init__(
        self,
        context: ContentContext,
        *,
        ontology: OntologyService,
        project_change_sets: ProjectChangeSetService,
        discussions: DiscussionService,
        review_requests: ReviewRequestService,
    ) -> None:
        self._context = context
        self._ontology = ontology
        self._project_change_sets = project_change_sets
        self._discussions = discussions
        self._review_requests = review_requests

    async def units_and_marks(self, change_set_id: ChangeSetId) -> UnitsAndMarks:
        state = await self.review_state(change_set_id)
        head, units = state.head, state.units
        await self._context.records.ensure_ready()
        marks = await self._context.records.review_marks.list_for(change_set_id)
        return UnitsAndMarks(
            head=head,
            units=units,
            marks=current_marks(marks, units_by_key(units), head),
            bulk_refusals=await self.bulk_refusals(change_set_id, state, units),
            definitions=state.definitions,
        )

    async def bulk_refusals(
        self, change_set_id: ChangeSetId, state: ReviewUnitsState, units: Sequence[ReviewUnit]
    ) -> Mapping[str, BulkRefusal]:
        """Which of `units` aren't marked OK in bulk at `state`'s head, and why: what the
        units read serves and what the bulk command refuses with, from one rule. Only a
        proposal that needs a decision holds its term back (CU-6)."""
        candidates = await self._context.records.term_candidates.list_for(change_set_id)
        threshold = self._context.candidates.review_threshold
        return bulk_mark_refusals(
            units,
            findings=state.findings,
            check_results=state.check_results,
            open_candidate_terms={c.term for c in candidates if c.needs_resolution(threshold)},
        )

    async def units(self, change_set_id: ChangeSetId) -> tuple[GitObjectId, tuple[ReviewUnit, ...]]:
        state = await self.review_state(change_set_id)
        return state.head, state.units

    async def review_state(self, change_set_id: ChangeSetId) -> ReviewUnitsState:
        """The units at the head, with the findings and check results they came from: all
        read at the base and head captured once, so they belong to the head they name."""
        versions = await self._project_change_sets.compared_versions(change_set_id)
        records = self._context.records
        conflict_check = await records.conflict_checks.latest_for(change_set_id, versions.head)
        check_run = await records.check_runs.latest_for(change_set_id, versions.head)
        collection_id = versions.collection_id
        base_model = await self._ontology.model_graph(
            CollectionVersionRef(collection_id, versions.base)
        )
        head_model = await self._ontology.model_graph(
            CollectionVersionRef(collection_id, versions.head)
        )
        codec = self._context.item_files.rdf

        def read() -> tuple[list[ModuleDiff], list[OtherItemChange]]:
            store = self._context.open_store(collection_id)
            base_files = {f.location: f.file.blob for f in list_item_files(store, versions.base)}
            head_files = {f.location: f.file.blob for f in list_item_files(store, versions.head)}
            touched = set(touched_items(store, versions.base, versions.head))
            copies = library_edits(
                store,
                base=versions.base,
                head=versions.head,
                added=[item for item in touched if item not in base_files and item in head_files],
                read_library_blob_at=library_blob_reader_at(self._context, collection_id, store),
            )
            modules: list[ModuleDiff] = []
            others: list[OtherItemChange] = []
            for item in touched:
                old, new = base_files.get(item), head_files.get(item)
                if item.kind is not ProjectItemKind.ONTOLOGY_MODULE:
                    # The project's own version of a library item changes that item (D7).
                    copy = old is None and new is not None and item in copies
                    others.append(OtherItemChange(item=item, old=old, new=new, library_copy=copy))
                    continue
                old_triples = (
                    codec.parse(required_blob(store, old)).graph.triples if old else frozenset()
                )
                new_triples = (
                    codec.parse(required_blob(store, new)).graph.triples if new else frozenset()
                )
                modules.append(
                    ModuleDiff(
                        item=item,
                        added=new_triples - old_triples,
                        removed=old_triples - new_triples,
                    )
                )
            return modules, others

        modules, others = await in_worker_thread(read)
        # The conflict check stored the same diff for this base and head; a head it hasn't
        # checked yet is diffed here, by the same owner.
        changes = (
            conflict_check.outcome.term_changes
            if conflict_check is not None and conflict_check.base_commit == versions.base
            else await in_worker_thread(lambda: term_changes(base_model, head_model))
        )
        findings = conflict_check.outcome.findings if conflict_check is not None else ()
        check_results = check_run.results if check_run is not None else ()
        units = review_units(
            UnitInputs(
                modules=modules,
                other_items=others,
                term_changes={change.iri: change for change in changes},
                term_kinds={
                    change.iri: card.kind
                    for change in changes
                    if (
                        card := head_model.terms.get(change.iri) or base_model.terms.get(change.iri)
                    )
                },
                findings=findings,
                check_results=check_results,
                maximum_listed_triples=self._context.maximum_listed_diff_triples,
            )
        )
        return ReviewUnitsState(
            head=versions.head,
            units=units,
            findings=tuple(findings),
            check_results=tuple(check_results),
            definitions=await in_worker_thread(
                lambda: definition_changes(base_model, head_model, [c.iri for c in changes])
            ),
        )

    async def mark(  # noqa: PLR0913 - one mark, by keyword
        self,
        change_set_id: ChangeSetId,
        *,
        head: GitObjectId,
        unit_key: str,
        verdict: MarkVerdict | None,
        note: str,
        actor: UserId,
    ) -> ReviewMark:
        """Set (or, with `verdict` `None`, clear) the actor's mark on a unit at `head`."""
        current_head, units = await self.units(change_set_id)
        if current_head != head:
            raise DmwError(
                ErrorCode.REVIEW_DECISION_STALE,
                "The change set has another head than the one reviewed; read it again.",
                details={"change_set_id": str(change_set_id), "current_head": str(current_head)},
            )
        unit = units_by_key(units).get(unit_key)
        if unit is None:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "The change set has no such review unit at this head.",
                details={"field": "unit_key", "unit_key": unit_key},
            )
        comment_id = None
        if verdict is MarkVerdict.NEEDS_CHANGE:
            if not note.strip():
                raise DmwError(
                    ErrorCode.INVALID_VALUE,
                    "A 'needs change' mark needs a note.",
                    details={"field": "note"},
                )
            project_id = (await self._project_change_sets.change_set_view(change_set_id)).project_id
            comment = await self._discussions.comment(
                project_id=project_id,
                subject=_subject(unit, change_set_id),
                body=note,
                issue_id=None,
                at_version=None,
                change_set_id=change_set_id,
                actor=actor,
            )
            comment_id = comment.comment_id
        mark = await self._store(change_set_id, unit, head, verdict, comment_id, actor)
        await self._settle_requests(change_set_id, units, head, actor)
        return mark

    async def mark_units_ok(
        self,
        change_set_id: ChangeSetId,
        *,
        state: ReviewUnitsState,
        units: Sequence[ReviewUnit],
        actor: UserId,
    ) -> tuple[ReviewMark, ...]:
        """Mark each of `units` OK at `state`'s head: one mark record per unit (CU-9). The
        caller has checked that each is safe to mark in bulk."""
        marks = [
            await self._store(change_set_id, unit, state.head, MarkVerdict.OK, None, actor)
            for unit in units
        ]
        await self._settle_requests(change_set_id, state.units, state.head, actor)
        return tuple(marks)

    async def _store(  # noqa: PLR0913, PLR0917 - one mark, by position
        self,
        change_set_id: ChangeSetId,
        unit: ReviewUnit,
        head: GitObjectId,
        verdict: MarkVerdict | None,
        comment_id: CommentId | None,
        actor: UserId,
    ) -> ReviewMark:
        records = self._context.records.review_marks
        await self._context.records.ensure_ready()
        previous = await records.find(change_set_id, actor, unit.key)
        history = (
            (*previous.history, MarkHistoryEntry(previous.verdict, previous.head, previous.at))
            if previous is not None
            else ()
        )
        mark = ReviewMark(
            change_set_id=change_set_id,
            reviewer=actor,
            unit_key=unit.key,
            verdict=verdict,
            comment_id=comment_id,
            head=head,
            unit_digest=unit.digest,
            at=self._context.now(),
            history=history,
        )
        await records.store(mark)
        return mark

    async def _settle_requests(
        self,
        change_set_id: ChangeSetId,
        units: Sequence[ReviewUnit],
        head: GitObjectId,
        actor: UserId,
    ) -> None:
        """Requests to `actor` whose units they have now all marked are done (CU-10)."""
        marks = await self._context.records.review_marks.list_for(change_set_id)
        marked = {
            view.mark.unit_key
            for view in current_marks(marks, units_by_key(units), head)
            if view.current and view.mark.reviewer == actor
        }
        await self._review_requests.settle_by_marks(change_set_id, actor, marked)


def _subject(unit: ReviewUnit, change_set_id: ChangeSetId) -> DiscussionSubject:
    """What a unit's note is about: its term, its item, or else the change set."""
    if unit.kind is UnitKind.TERM and unit.term is not None:
        return DiscussionSubject(SubjectKind.ONTOLOGY_TERM, unit.term)
    if unit.kind in {UnitKind.ITEM, UnitKind.AFFECTED} and unit.key != CONVERSATION_UNIT_KEY:
        return DiscussionSubject(SubjectKind.ITEM, unit.key.split(":", 1)[1])
    return DiscussionSubject(SubjectKind.CHANGE_SET, str(change_set_id))
