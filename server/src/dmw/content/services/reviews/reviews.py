"""Reviews of project change sets: decisions, the merge rule and the review list
(reviews.md R-1 to R-4, R-9).

Who curates which touched item, and whether the project has more than one member, are
module A's answers; the API passes them in, and this service never checks permissions.
Every decision names the exact head it was made on, and a head that moved makes it stale
before anything is written. State transitions go through `ChangeSetService`, so the
change-set history and the decisions always agree.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, final

from dmw.content.candidates.model import CandidateState
from dmw.content.domain.change_sets import ChangeSetState
from dmw.content.project.item_kinds import ItemLocation
from dmw.content.reviews.model import (
    MergeAcknowledgement,
    ReviewDecision,
    ReviewDecisionId,
    ReviewDecisionKind,
    ReviewListEntry,
    ReviewListView,
    ReviewView,
)
from dmw.content.reviews.rules import (
    ReviewRestrictions,
    counted_coverage,
    inconsistency_check_ids,
    open_findings,
    requires_second_reviewer,
    review_summary,
    uncovered_items,
)
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Sequence

    from dmw.content.domain.change_sets import ChangeSetRecord
    from dmw.content.reviews.model import AcknowledgementRequest, OpenFindings, ReleaseNote
    from dmw.content.services.change_sets.change_sets import ChangeSetService
    from dmw.content.services.change_sets.project_change_sets import ProjectChangeSetService
    from dmw.content.services.context import ContentContext
    from dmw.content.services.reviews.review_requests import ReviewRequestService
    from dmw.kernel.ids import ChangeSetId, ProjectId, UserId
    from dmw.kernel.refs import GitObjectId

type CoverageOf = Callable[[ProjectId, Sequence[ItemLocation]], Awaitable[frozenset[ItemLocation]]]
"""Which of these items the caller curates: module A's answer, asked by the API."""

_STATES_OF_VIEW: Final = {
    ReviewListView.OPEN: (ChangeSetState.OPEN, ChangeSetState.SENT_BACK),
    ReviewListView.TO_REVIEW: (ChangeSetState.OPEN,),
    ReviewListView.MERGED: (ChangeSetState.MERGED,),
}


@final
class ReviewService:
    __slots__ = ("_change_sets", "_context", "_project_change_sets", "_review_requests")

    def __init__(
        self,
        context: ContentContext,
        *,
        change_sets: ChangeSetService,
        project_change_sets: ProjectChangeSetService,
        review_requests: ReviewRequestService,
    ) -> None:
        self._context = context
        self._change_sets = change_sets
        self._project_change_sets = project_change_sets
        self._review_requests = review_requests

    async def review_view(
        self,
        change_set_id: ChangeSetId,
        *,
        caller_covered: frozenset[ItemLocation],
        caller: UserId | None = None,
        project_is_shared: bool = True,
    ) -> ReviewView:
        """The review page. With `caller`, their coverage of executable items they wrote
        does not count where four eyes apply (R-2)."""
        view = await self._project_change_sets.change_set_view(change_set_id)
        head = view.diff.head
        records = self._context.records
        conflict_check = await records.conflict_checks.latest_for(change_set_id, head)
        decisions = await records.review_decisions.list_for(change_set_id)
        touched = [ItemLocation(kind=item.kind, item_id=item.item_id) for item in view.diff.items]
        restrictions = await self._restrictions(change_set_id, project_is_shared=project_is_shared)
        if caller is not None:
            caller_covered = counted_coverage(caller_covered, caller, restrictions=restrictions)
        return ReviewView(
            change_set=view,
            conflict_check=conflict_check,
            decisions=tuple(reversed(decisions)),
            summary=review_summary(
                touched, decisions, head, caller_covered=caller_covered, restrictions=restrictions
            ),
            open_findings=open_findings(
                view.check_run,
                conflict_check,
                open_candidate_count=await self.open_candidate_count(change_set_id),
            ),
        )

    async def decide(  # noqa: PLR0913 - one decision, by keyword
        self,
        change_set_id: ChangeSetId,
        *,
        kind: ReviewDecisionKind,
        reviewed_head: GitObjectId,
        covered_items: frozenset[ItemLocation],
        comment: str,
        actor: UserId,
        reviewer_grants: tuple[str, ...] = (),
        project_is_shared: bool = True,
    ) -> ReviewView:
        """Approve, request changes (send back) or scrap, on exactly `reviewed_head`. An
        author's approval is recorded, but does not count for executable items where four
        eyes apply (R-2)."""
        if kind is ReviewDecisionKind.MERGE:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "A merge is decided with the merge operation, which checks approvals.",
                details={"field": "kind"},
            )
        record = await self._current(change_set_id, reviewed_head)
        self._check_comment(kind, comment)
        if kind is ReviewDecisionKind.APPROVE and record.state is not ChangeSetState.OPEN:
            raise DmwError(
                ErrorCode.ILLEGAL_STATE_TRANSITION,
                f"A change set that is {record.state.value} cannot be approved.",
                details={"state_machine": "change_set", "state": record.state.value},
            )
        if kind is ReviewDecisionKind.REQUEST_CHANGES:
            await self._change_sets.send_back_change_set(
                change_set_id, reviewed_head=reviewed_head, actor=actor, reason=comment
            )
        elif kind is ReviewDecisionKind.SCRAP:
            await self._change_sets.scrap_change_set(
                change_set_id, reviewed_head=reviewed_head, actor=actor, reason=comment
            )
        await self._record(
            change_set_id,
            kind=kind,
            head=reviewed_head,
            covered_items=covered_items,
            comment=comment,
            actor=actor,
            acknowledgement=None,
            reviewer_grants=reviewer_grants,
        )
        await self._review_requests.settle_by_decision(change_set_id, actor)
        return await self.review_view(
            change_set_id,
            caller_covered=covered_items,
            caller=actor,
            project_is_shared=project_is_shared,
        )

    async def merge(  # noqa: PLR0913 - one merge, by keyword
        self,
        change_set_id: ChangeSetId,
        *,
        reviewed_head: GitObjectId,
        covered_items: frozenset[ItemLocation],
        acknowledgement: AcknowledgementRequest | None,
        reason: str,
        actor: UserId,
        reviewer_grants: tuple[str, ...] = (),
        project_is_shared: bool = True,
        release: ReleaseNote | None = None,
    ) -> ReviewView:
        """Merge exactly `reviewed_head` if every touched item is covered (R-2), the model
        at it is logically consistent (Q-40), and with an acknowledgement of whatever else
        is open there (R-3). Executable items need a curator other than the change set's
        authors where `content.reviews` says so. Nothing is written otherwise."""
        record = await self._change_sets.change_set(change_set_id)
        if record.state is ChangeSetState.MERGED:
            return await self.review_view(
                change_set_id,
                caller_covered=covered_items,
                caller=actor,
                project_is_shared=project_is_shared,
            )
        await self._current(change_set_id, reviewed_head)
        self._check_comment(ReviewDecisionKind.MERGE, reason, field="reason")
        decisions = await self._context.records.review_decisions.list_for(change_set_id)
        # A recorded merge decision is durable intent. Git and the state record can
        # each fail independently; retry the idempotent merge with its original audit.
        pending = next(
            (
                d
                for d in decisions
                if d.kind is ReviewDecisionKind.MERGE and d.reviewed_head == reviewed_head
            ),
            None,
        )
        if pending is not None:
            await self._change_sets.merge_change_set(
                change_set_id,
                reviewed_head=reviewed_head,
                actor=pending.reviewer,
                reason=pending.comment,
            )
            return await self.review_view(
                change_set_id,
                caller_covered=covered_items,
                caller=actor,
                project_is_shared=project_is_shared,
            )
        touched = await self._project_change_sets.touched_items(change_set_id)
        restrictions = await self._restrictions(change_set_id, project_is_shared=project_is_shared)
        uncovered = uncovered_items(
            touched,
            decisions,
            reviewed_head,
            merger_covered=counted_coverage(covered_items, actor, restrictions=restrictions),
            restrictions=restrictions,
        )
        if uncovered:
            raise _approvals_missing(uncovered, restrictions=restrictions)
        await self._require_consistent(change_set_id, reviewed_head)
        acknowledged = await self._acknowledged(change_set_id, reviewed_head, acknowledgement)
        await self._record(
            change_set_id,
            kind=ReviewDecisionKind.MERGE,
            head=reviewed_head,
            covered_items=covered_items,
            comment=reason,
            actor=actor,
            acknowledgement=acknowledged,
            reviewer_grants=reviewer_grants,
            release=release,
        )
        await self._change_sets.merge_change_set(
            change_set_id, reviewed_head=reviewed_head, actor=actor, reason=reason
        )
        await self._review_requests.settle_by_decision(change_set_id, actor)
        return await self.review_view(
            change_set_id,
            caller_covered=covered_items,
            caller=actor,
            project_is_shared=project_is_shared,
        )

    async def list_reviews(  # noqa: PLR0913 - one listing, by keyword
        self,
        project_id: ProjectId,
        *,
        view: ReviewListView,
        caller: UserId,
        coverage_of: CoverageOf,
        limit: int,
        project_is_shared: bool = True,
    ) -> list[ReviewListEntry]:
        """The project's change sets for one view of the review list, newest first."""
        records: list[ChangeSetRecord] = []
        for state in _STATES_OF_VIEW[view]:
            records.extend(
                await self._project_change_sets.list_change_sets(
                    project_id, state=state, limit=limit
                )
            )
        records.sort(key=lambda record: record.opened_at, reverse=True)
        entries: list[ReviewListEntry] = []
        for record in records[:limit]:
            entry = await self.list_entry(
                project_id, record, caller, coverage_of, project_is_shared=project_is_shared
            )
            if view is not ReviewListView.TO_REVIEW or (
                entry.caller_covered and not entry.caller_approved_head
            ):
                entries.append(entry)
        return entries

    async def list_entry(
        self,
        project_id: ProjectId,
        record: ChangeSetRecord,
        caller: UserId,
        coverage_of: CoverageOf,
        *,
        project_is_shared: bool,
    ) -> ReviewListEntry:
        """One row of the review list (R-9)."""
        change_set_id = record.change_set_id
        _, collection = await self._project_change_sets.project_change_set(change_set_id)
        head = await self._project_change_sets.displayed_head(record, collection)
        touched = await self._project_change_sets.touched_items(change_set_id)
        records = self._context.records
        decisions = await records.review_decisions.list_for(change_set_id)
        check_run = await records.check_runs.latest_for(change_set_id, head)
        conflict_check = await records.conflict_checks.latest_for(change_set_id, head)
        restrictions = await self._restrictions(change_set_id, project_is_shared=project_is_shared)
        return ReviewListEntry(
            record=record,
            head=head,
            touched_count=len(touched),
            uncovered_count=len(
                uncovered_items(
                    touched, decisions, head, merger_covered=frozenset(), restrictions=restrictions
                )
            ),
            check_status=check_run.status if check_run is not None else None,
            conflict_counts=conflict_check.outcome.counts if conflict_check is not None else None,
            caller_covered=counted_coverage(
                await coverage_of(project_id, touched), caller, restrictions=restrictions
            ),
            caller_approved_head=any(
                decision.reviewer == caller
                and decision.kind is ReviewDecisionKind.APPROVE
                and decision.reviewed_head == head
                for decision in decisions
            ),
            last_decision_at=decisions[-1].at if decisions else None,
        )

    async def _restrictions(
        self,
        change_set_id: ChangeSetId,
        *,
        project_is_shared: bool,
    ) -> ReviewRestrictions:
        """The authors whose coverage does not count for the change set's executable items
        (R-2, four eyes); empty where the policy does not apply or nothing is executable."""
        if not requires_second_reviewer(
            self._context.executable_items_require_second_reviewer,
            project_is_shared=project_is_shared,
        ):
            return ReviewRestrictions()
        skills = await self._project_change_sets.executable_skills(change_set_id)
        return ReviewRestrictions(
            authors=await self._project_change_sets.authors(change_set_id),
            executable_skills=skills,
        )

    async def _current(
        self, change_set_id: ChangeSetId, reviewed_head: GitObjectId
    ) -> ChangeSetRecord:
        """The change set, if `reviewed_head` is its head; `REVIEW_DECISION_STALE` if not."""
        record, collection = await self._project_change_sets.project_change_set(change_set_id)
        head = await self._project_change_sets.displayed_head(record, collection)
        if head != reviewed_head:
            raise DmwError(
                ErrorCode.REVIEW_DECISION_STALE,
                "The change set has another head than the one reviewed; read it again.",
                details={"change_set_id": str(change_set_id), "current_head": str(head)},
            )
        return record

    def _check_comment(
        self, kind: ReviewDecisionKind, comment: str, *, field: str = "comment"
    ) -> None:
        maximum = self._context.maximum_comment_characters
        if len(comment) > maximum or (kind.needs_comment and not comment.strip()):
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                f"Requesting changes, scrapping and merging need a reason; a comment has at most "
                f"{maximum} characters.",
                details={"field": field, "setting": "content.maximum_comment_characters"},
            )

    async def _require_consistent(self, change_set_id: ChangeSetId, head: GitObjectId) -> None:
        check_run = await self._context.records.check_runs.latest_for(change_set_id, head)
        inconsistent = inconsistency_check_ids(check_run)
        if inconsistent:
            raise DmwError(
                ErrorCode.MERGE_BLOCKED_BY_INCONSISTENCY,
                "The data model at this head is logically inconsistent; an acknowledgement cannot "
                "merge it. Fix the change set first.",
                details={"failing_check_ids": list(inconsistent)},
            )

    async def _acknowledged(
        self,
        change_set_id: ChangeSetId,
        head: GitObjectId,
        acknowledgement: AcknowledgementRequest | None,
    ) -> MergeAcknowledgement | None:
        """The acknowledgement to record, after checking it names the latest runs."""
        records = self._context.records
        check_run = await records.check_runs.latest_for(change_set_id, head)
        conflict_check = await records.conflict_checks.latest_for(change_set_id, head)
        findings = open_findings(
            check_run,
            conflict_check,
            open_candidate_count=await self.open_candidate_count(change_set_id),
        )
        if acknowledgement is None:
            if findings.any:
                raise _acknowledgement_required(findings)
            return None
        latest_check_run = check_run.check_run_id if check_run is not None else None
        latest_conflict_check = (
            conflict_check.conflict_check_id if conflict_check is not None else None
        )
        if (
            acknowledgement.check_run_id != latest_check_run
            or acknowledgement.conflict_check_id != latest_conflict_check
        ):
            raise DmwError(
                ErrorCode.REVIEW_DECISION_STALE,
                "The acknowledgement names other check runs than the latest on this head.",
                details={
                    "check_run_id": str(latest_check_run) if latest_check_run else None,
                    "conflict_check_id": (
                        str(latest_conflict_check) if latest_conflict_check else None
                    ),
                },
            )
        if not acknowledgement.note.strip():
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "An acknowledgement needs a note.",
                details={"field": "acknowledgement.note"},
            )
        return MergeAcknowledgement(
            check_run_id=latest_check_run,
            conflict_check_id=latest_conflict_check,
            note=acknowledgement.note,
            open_findings=findings,
        )

    async def open_candidate_count(self, change_set_id: ChangeSetId) -> int:
        """Open candidate proposals at or above the review threshold (CU-6): open findings."""
        threshold = self._context.candidates.review_threshold
        return sum(
            1
            for candidate in await self._context.records.term_candidates.list_for(change_set_id)
            if candidate.state is CandidateState.OPEN and candidate.scores.total >= threshold
        )

    async def _record(  # noqa: PLR0913 - one decision record, by keyword
        self,
        change_set_id: ChangeSetId,
        *,
        kind: ReviewDecisionKind,
        head: GitObjectId,
        covered_items: frozenset[ItemLocation],
        comment: str,
        actor: UserId,
        reviewer_grants: tuple[str, ...],
        acknowledgement: MergeAcknowledgement | None,
        release: ReleaseNote | None = None,
    ) -> None:
        await self._context.records.review_decisions.insert(
            ReviewDecision(
                decision_id=ReviewDecisionId.generate(),
                change_set_id=change_set_id,
                reviewed_head=head,
                reviewer=actor,
                kind=kind,
                covered_items=covered_items,
                comment=comment,
                acknowledgement=acknowledgement,
                at=self._context.now(),
                reviewer_grants=reviewer_grants,
                release=release,
            )
        )


def _approvals_missing(
    uncovered: Sequence[ItemLocation], *, restrictions: ReviewRestrictions
) -> DmwError:
    second_reviewer = [
        item for item in uncovered if restrictions.is_executable(item) and restrictions.authors
    ]
    message = "Every touched item needs an approval by one of its curators on this head."
    if second_reviewer:
        message += " Executable items need a curator who did not write the change set."
    return DmwError(
        ErrorCode.REVIEW_APPROVALS_MISSING,
        message,
        details={
            "uncovered_items": [
                {"kind": item.kind.value, "item_id": str(item.item_id)} for item in uncovered
            ],
            "second_reviewer_items": [str(item.item_id) for item in second_reviewer],
        },
    )


def _acknowledgement_required(findings: OpenFindings) -> DmwError:
    return DmwError(
        ErrorCode.REVIEW_ACKNOWLEDGEMENT_REQUIRED,
        "Checks fail, did not run or found conflicts, or possible duplicates are open on this "
        "head; acknowledge them to merge.",
        details={
            "check_run_missing": findings.check_run_missing,
            "failing_check_ids": list(findings.failing_check_ids),
            "not_runnable_check_ids": list(findings.not_runnable_check_ids),
            "conflict_check_missing": findings.conflict_check_missing,
            "conflict_finding_count": findings.conflict_finding_count,
            "open_candidate_count": findings.open_candidate_count,
        },
    )
