"""Reviews of change sets: decisions, merge rule, review list (reviews.md R-1 to R-4, R-9).

Who curates which touched item, and whether the project has more than one member, are
module A's answers; the API passes them in, and this service never checks permissions.
Every decision names the exact head it was made on, and a head that moved makes it stale
before anything is written. Decisions and state transitions go through `ChangeSetService`,
which writes a decision in the same write as its transition, so the change-set history and
the decisions always agree, and a merge decision, the merge's durable intent, in a write
fenced like the merge (ADR-0026, option A).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, final

from dmw.content.domain.change_sets import (
    CHANGE_SET_STATE_MACHINE,
    ChangeSetEvent,
    ChangeSetState,
)
from dmw.content.project.item_kinds import ItemLocation
from dmw.content.reviews.model import (
    ReviewDecision,
    ReviewDecisionId,
    ReviewDecisionKind,
    ReviewListEntry,
    ReviewListView,
    ReviewView,
)
from dmw.content.reviews.rules import (
    ReviewRestrictions,
    approvals_missing,
    counted_coverage,
    every_author,
    review_summary,
    uncovered_items,
)
from dmw.content.services.reviews.merge_acknowledgements import (
    checked_acknowledgement,
    head_findings,
    require_mergeable,
)
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Sequence

    from dmw.content.domain.change_sets import ChangeSetRecord
    from dmw.content.reviews.model import (
        AcknowledgementRequest,
        MergeAcknowledgement,
        ReleaseNote,
        ThreadAnswer,
    )
    from dmw.content.reviews.rules import SecondReviewerRequired
    from dmw.content.services.change_sets.change_sets import ChangeSetService
    from dmw.content.services.change_sets.project_change_sets import ProjectChangeSetService
    from dmw.content.services.context import ContentContext
    from dmw.content.services.reviews.review_requests import ReviewRequestService
    from dmw.content.services.versions.version_labels import VersionLabelService
    from dmw.kernel.fencing import FencingToken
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
    __slots__ = (
        "_change_sets",
        "_context",
        "_project_change_sets",
        "_review_requests",
        "_version_labels",
    )

    def __init__(
        self,
        context: ContentContext,
        *,
        change_sets: ChangeSetService,
        project_change_sets: ProjectChangeSetService,
        review_requests: ReviewRequestService,
        version_labels: VersionLabelService,
    ) -> None:
        self._context = context
        self._change_sets = change_sets
        self._project_change_sets = project_change_sets
        self._review_requests = review_requests
        self._version_labels = version_labels

    async def review_view(  # noqa: PLR0913 - one review page, by keyword
        self,
        change_set_id: ChangeSetId,
        *,
        caller_covered: frozenset[ItemLocation],
        caller: UserId | None = None,
        second_reviewer_required: SecondReviewerRequired = every_author,
        merge_blocks: bool = True,
        own_work: frozenset[ItemLocation] = frozenset(),
    ) -> ReviewView:
        """The review page. `caller_covered`: the touched items `caller` curates, module A's
        answer; what of it counts is the rules' (R-2); `own_work`, what their merge covers as
        their own routine work (F-A). Without `merge_blocks`, for a reader that will not show
        them, the head is not compared with its base (R-3)."""
        view = await self._project_change_sets.change_set_view(change_set_id)
        head = view.diff.head
        records = self._context.records
        conflict_check = await records.conflict_checks.latest_for(change_set_id, head)
        decisions = await records.review_decisions.list_for(change_set_id)
        touched = [ItemLocation(kind=item.kind, item_id=item.item_id) for item in view.diff.items]
        rules = await self._restrictions(
            change_set_id, second_reviewer_required=second_reviewer_required
        )
        findings, blocks = await head_findings(
            self._context, view, conflict_check, with_merge_blocks=merge_blocks
        )
        return ReviewView(
            change_set=view,
            conflict_check=conflict_check,
            decisions=tuple(reversed(decisions)),
            summary=review_summary(
                touched, decisions, head, caller, caller_covered, own_work, restrictions=rules
            ),
            open_findings=findings,
            maximum_comment_characters=self._context.maximum_comment_characters,
            subject=await records.review_subjects.find(change_set_id),
            merge_blocks=blocks,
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
        second_reviewer_required: SecondReviewerRequired = every_author,
        thread_answer: ThreadAnswer | None = None,
    ) -> ReviewView:
        """Approve, request changes (send back) or scrap, on exactly `reviewed_head`. An
        author's approval is recorded, but does not count for executable items where four
        eyes apply (R-2). A repeated `thread_answer` records nothing again."""
        if kind is ReviewDecisionKind.MERGE:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "A merge is decided with the merge operation, which checks approvals.",
                details={"field": "kind"},
            )
        key = thread_answer.key if thread_answer is not None else None
        if await self._change_sets.decision_for_answer(change_set_id, key) is not None:
            return await self._caller_view(
                change_set_id, covered_items, actor, second_reviewer_required
            )
        record = await self._current(change_set_id, reviewed_head)
        self._check_comment(kind, comment)
        if kind is ReviewDecisionKind.APPROVE and record.state is not ChangeSetState.OPEN:
            raise DmwError(
                ErrorCode.ILLEGAL_STATE_TRANSITION,
                f"A change set that is {record.state.value} cannot be approved.",
                details={"state_machine": "change_set", "state": record.state.value},
            )
        decision = self._decision(
            change_set_id,
            kind=kind,
            head=reviewed_head,
            covered_items=covered_items,
            comment=comment,
            actor=actor,
            acknowledgement=None,
            reviewer_grants=reviewer_grants,
            thread_answer=thread_answer,
        )
        if kind is ReviewDecisionKind.REQUEST_CHANGES:
            await self._change_sets.send_back_change_set(
                change_set_id,
                reviewed_head=reviewed_head,
                actor=actor,
                reason=comment,
                decision=decision,
            )
        elif kind is ReviewDecisionKind.SCRAP:
            await self._change_sets.scrap_change_set(
                change_set_id,
                reviewed_head=reviewed_head,
                actor=actor,
                reason=comment,
                decision=decision,
            )
        else:
            await self._change_sets.record_decision(decision)
        await self._review_requests.settle_by_decision(change_set_id, actor)
        return await self._caller_view(
            change_set_id, covered_items, actor, second_reviewer_required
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
        second_reviewer_required: SecondReviewerRequired = every_author,
        release: ReleaseNote | None = None,
        fence: FencingToken | None = None,
    ) -> ReviewView:
        """Merge exactly `reviewed_head` if every touched item is covered (R-2), nothing
        blocks it, and whatever else is open is acknowledged (R-3). Executable items need a
        curator other than an author where module A says so of that author (ST-2). Nothing
        is written otherwise. A `fence` older than one admitted for the change set is refused
        (ADR-0026-D5): before the rules are checked, by the write of the merge decision, and
        by the merge's own record write after Git."""
        record = await self._change_sets.change_set(change_set_id)
        if record.state is ChangeSetState.MERGED:
            return await self._caller_view(
                change_set_id, covered_items, actor, second_reviewer_required
            )
        await self._change_sets.require_effect_fence(change_set_id, fence)
        record = await self._current(change_set_id, reviewed_head)
        self._check_comment(ReviewDecisionKind.MERGE, reason, field="reason")
        # A recorded merge decision is durable intent. Git and the state record can
        # each fail independently; retry the idempotent merge with its original audit.
        intent = await self._change_sets.merge_intent(record, reviewed_head)
        if intent is None:
            acknowledged = await self._admitted(
                record,
                reviewed_head=reviewed_head,
                covered_items=covered_items,
                acknowledgement=acknowledgement,
                actor=actor,
                second_reviewer_required=second_reviewer_required,
                release=release,
            )
            intent = await self._change_sets.record_decision(
                self._decision(
                    change_set_id,
                    kind=ReviewDecisionKind.MERGE,
                    head=reviewed_head,
                    covered_items=covered_items,
                    comment=reason,
                    actor=actor,
                    acknowledgement=acknowledged,
                    reviewer_grants=reviewer_grants,
                    release=release,
                ),
                fence=fence,
            )
        await self._change_sets.merge_change_set(
            change_set_id,
            reviewed_head=reviewed_head,
            actor=intent.reviewer,
            reason=intent.comment,
            fence=fence,
        )
        await self._review_requests.settle_by_decision(change_set_id, intent.reviewer)
        return await self._caller_view(
            change_set_id, covered_items, actor, second_reviewer_required
        )

    async def _caller_view(
        self,
        change_set_id: ChangeSetId,
        covered_items: frozenset[ItemLocation],
        actor: UserId,
        second_reviewer_required: SecondReviewerRequired,
    ) -> ReviewView:
        """The review page as the deciding curator sees it."""
        return await self.review_view(
            change_set_id,
            caller_covered=covered_items,
            caller=actor,
            second_reviewer_required=second_reviewer_required,
        )

    async def merge_admission(  # noqa: PLR0913 - one merge request, by keyword
        self,
        change_set_id: ChangeSetId,
        *,
        reviewed_head: GitObjectId,
        covered_items: frozenset[ItemLocation],
        acknowledgement: AcknowledgementRequest | None,
        reason: str,
        actor: UserId,
        second_reviewer_required: SecondReviewerRequired = every_author,
        release: ReleaseNote | None = None,
    ) -> None:
        """Raise what `merge` would refuse with, writing nothing but the checks of a head
        that has none (`_admitted`). A curator asks to merge
        in a Thread's review step with this; the merge step then runs `merge`, which asks
        again (ADR-0026-D2, D7)."""
        record = await self._current(change_set_id, reviewed_head)
        self._check_comment(ReviewDecisionKind.MERGE, reason, field="reason")
        await self._admitted(
            record,
            reviewed_head=reviewed_head,
            covered_items=covered_items,
            acknowledgement=acknowledgement,
            actor=actor,
            second_reviewer_required=second_reviewer_required,
            release=release,
        )

    async def _admitted(  # noqa: PLR0913 - one merge request, by keyword
        self,
        record: ChangeSetRecord,
        *,
        reviewed_head: GitObjectId,
        covered_items: frozenset[ItemLocation],
        acknowledgement: AcknowledgementRequest | None,
        actor: UserId,
        second_reviewer_required: SecondReviewerRequired,
        release: ReleaseNote | None,
    ) -> MergeAcknowledgement | None:
        """The merge rules on `reviewed_head`: the change set may merge in its state, every
        touched item is covered (R-2), nothing blocks it (R-3), bumps name modified items
        only (ADR-0033), and whatever else is open is acknowledged (R-3)."""
        CHANGE_SET_STATE_MACHINE.apply(record.state, ChangeSetEvent.MERGE)
        change_set_id = record.change_set_id
        decisions = await self._context.records.review_decisions.list_for(change_set_id)
        touched = await self._project_change_sets.touched_items(change_set_id)
        restrictions = await self._restrictions(
            change_set_id, second_reviewer_required=second_reviewer_required
        )
        uncovered = uncovered_items(
            touched,
            decisions,
            reviewed_head,
            merger_covered=counted_coverage(covered_items, actor, restrictions=restrictions),
            restrictions=restrictions,
        )
        if uncovered:
            raise approvals_missing(uncovered, restrictions=restrictions)
        if await self._context.records.check_runs.latest_for(change_set_id, reviewed_head) is None:
            # Every write checks its head (D-13); one whose checks did not run is checked now,
            # so the rules below judge what the checks find. A run that is new to the
            # acknowledgement makes it stale: the curator sees the findings first.
            await self._project_change_sets.run_checks(change_set_id)
        await require_mergeable(self._context, record, reviewed_head, acknowledgement)
        await self._version_labels.require_confirmable(change_set_id, reviewed_head, release)
        return await checked_acknowledgement(
            self._context, change_set_id, reviewed_head, acknowledgement, touched=touched
        )

    async def list_reviews(  # noqa: PLR0913 - one listing, by keyword
        self,
        project_id: ProjectId,
        *,
        view: ReviewListView,
        caller: UserId,
        coverage_of: CoverageOf,
        limit: int,
        second_reviewer_required: SecondReviewerRequired = every_author,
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
                project_id,
                record,
                caller,
                coverage_of,
                second_reviewer_required=second_reviewer_required,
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
        second_reviewer_required: SecondReviewerRequired,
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
        restrictions = await self._restrictions(
            change_set_id, second_reviewer_required=second_reviewer_required
        )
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
            conflict_counts=(
                conflict_check.outcome.counts_besides_regressions() if conflict_check else None
            ),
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
            subject=await records.review_subjects.find(change_set_id),
        )

    async def _restrictions(
        self, change_set_id: ChangeSetId, *, second_reviewer_required: SecondReviewerRequired
    ) -> ReviewRestrictions:
        """The authors whose coverage does not count for the change set's executable items
        (R-2, four eyes): those module A says need a second reviewer."""
        changes = self._project_change_sets
        authors = frozenset(filter(second_reviewer_required, await changes.authors(change_set_id)))
        if not authors:
            return ReviewRestrictions()
        return ReviewRestrictions(
            authors=authors, executable_skills=await changes.executable_skills(change_set_id)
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

    def _decision(  # noqa: PLR0913 - one decision record, by keyword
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
        thread_answer: ThreadAnswer | None = None,
    ) -> ReviewDecision:
        return ReviewDecision(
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
            thread_answer=thread_answer,
        )
