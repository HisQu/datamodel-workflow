"""Change sets: open, commit, merge, send back, resubmit, scrap and reopen (D-5).

Each transition is checked against the state machine before anything is written. Writes
go to Git first and then to the record, conditional on its revision: Git decides who won.
If the server stops between the two, the record lags behind Git; repeating the call sees
Git's state and completes the record, so nothing stays half done.

Who may do what is decided by module A before these calls; they receive the actor only.
Review decisions call the transitions here (reviews.md R-1).

A review decision is written into the record, with its transition or alone, and copied to
the decision log after. Outcomes and Thread answers wait in the record's outbox until module
C confirms them. A stop between these writes loses nothing (ADR-0026, option A).
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Final, final

from dmw.content.domain.change_sets import (
    ChangeSetEvent,
    ChangeSetHistoryEntry,
    ChangeSetMergeFacts,
    ChangeSetOrigin,
    ChangeSetRecord,
    ChangeSetState,
)
from dmw.content.reviews.model import REVIEW_OUTCOMES, ReviewDecisionKind
from dmw.content.reviews.rules import merge_decision
from dmw.content.services.change_sets.change_set_heads import branch_closed_as_scrapped
from dmw.content.services.change_sets.pin_admission import require_admitted_merge
from dmw.content.services.context import in_worker_thread
from dmw.content.versioning.branch_operations import (
    close_change_set_branch_as_scrapped,
    commit_on_branch,
    confirm_change_set_head,
    find_completed_merge,
    merge_change_set_branch,
    reopen_change_set_branch,
    start_change_set_branch,
)
from dmw.content.versioning.ports import CommitDescription
from dmw.content.versioning.repository_layout import (
    branch_reference,
    change_set_branch_reference,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.events import ChangeSetOutcomeRecorded
from dmw.kernel.ids import ChangeSetId

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.domain.corpus_imports import CorpusImportProvenance
    from dmw.content.reviews.model import ReviewDecision
    from dmw.content.services.change_sets.merge_admissions import MergeAdmission
    from dmw.content.services.context import ContentContext
    from dmw.content.versioning.ports import TreeChange
    from dmw.kernel.fencing import FencingToken
    from dmw.kernel.ids import CollectionId, ItemId, UserId
    from dmw.kernel.refs import GitObjectId

_FENCE_ATTEMPTS: Final = 3
_REVISED: Final = "Revised after it was sent back."
"""The history's reason when a revision resubmits a sent-back change set."""
"""Writes that may race a fence raise on the record before it gives up."""
_OUTBOX_BATCH: Final = 100
"""Records the outbox sweep settles in one round."""


@final
class ChangeSetService:
    __slots__ = ("_admit_merge", "_context")

    def __init__(self, context: ContentContext) -> None:
        self._context = context
        self._admit_merge: MergeAdmission | None = None

    def admit_merges_with(self, admit: MergeAdmission | None) -> MergeAdmission | None:
        """Ask `admit` before each merge with the head merged and the target head it then moves
        from; it raises to refuse one (`module.py` composes it). Returns the one it replaces."""
        replaced, self._admit_merge = self._admit_merge, admit
        return replaced

    async def open_change_set(  # noqa: PLR0913 - one change set, by keyword
        self,
        *,
        collection_id: CollectionId,
        title: str,
        actor: UserId,
        description: str = "",
        origin: ChangeSetOrigin | None = None,
        corpus_import: CorpusImportProvenance | None = None,
    ) -> ChangeSetRecord:
        """Start a change set on the collection's main branch, at its current head."""
        await self._context.collection(collection_id)
        change_set_id = ChangeSetId.generate()
        base_commit = await in_worker_thread(
            lambda: start_change_set_branch(
                self._context.open_store(collection_id),
                change_set_id=change_set_id,
                target_branch=self._context.main_branch,
            )
        )
        record = ChangeSetRecord(
            change_set_id=change_set_id,
            collection_id=collection_id,
            title=title,
            target_branch_name=self._context.main_branch_name,
            base_commit=base_commit,
            state=ChangeSetState.OPEN,
            revision=1,
            opened_by=actor,
            opened_at=self._context.now(),
            merge=None,
            history=(),
            description=description,
            origin=origin,
            corpus_import=corpus_import,
        )
        await self._context.records.change_sets.insert(record)
        return record

    async def change_set(self, change_set_id: ChangeSetId) -> ChangeSetRecord:
        await self._context.records.ensure_ready()
        record = await self._context.records.change_sets.find(change_set_id)
        if record is None:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "No change set has this ID.",
                details={"resource_kind": "change_set", "change_set_id": str(change_set_id)},
            )
        return record

    async def change_set_head(self, change_set_id: ChangeSetId) -> GitObjectId | None:
        """The head of the change set's branch; `None` once it is merged or scrapped."""
        record = await self.change_set(change_set_id)
        return await in_worker_thread(
            lambda: self._context.open_store(record.collection_id).read_reference(
                change_set_branch_reference(change_set_id)
            )
        )

    async def commit_to_change_set(
        self,
        change_set_id: ChangeSetId,
        *,
        expected_head: GitObjectId,
        changes: Sequence[TreeChange],
        description: CommitDescription,
        created_items: Sequence[ItemId] = (),
    ) -> GitObjectId:
        """Add a commit on `expected_head`; a moved, merged or scrapped branch conflicts, as
        does a proposal not ready yet (its first write is `proposal_retries.commit_initial`).
        The locations of `created_items` are written once the change set admits the commit,
        before Git, so every committed item can be found by its bare reference (D-3). A commit
        to a sent-back change set is the revision its review asked for, so the change set is in
        review again at once, resubmitted by the commit's author (14 Dec: nobody hands it in); a
        commit the server makes itself is no such revision."""
        record = await self.change_set(change_set_id)
        record.require_takes_commits()
        await self._context.records.item_locations.register(record.collection_id, created_items)
        head = await in_worker_thread(
            lambda: commit_on_branch(
                self._context.open_store(record.collection_id),
                branch=change_set_branch_reference(change_set_id),
                expected_head=expected_head,
                changes=changes,
                description=description,
            )
        )
        # The server's own commits (rebuilt parts) revise nothing a reviewer asked for.
        if record.state is ChangeSetState.SENT_BACK and description.author is not None:
            await self._record(
                await self.change_set(change_set_id),
                ChangeSetEvent.RESUBMIT,
                description.author,
                _REVISED,
            )
        return head

    async def raise_effect_fence(self, change_set_id: ChangeSetId, fence: FencingToken) -> None:
        """Admit an effect started under `fence`, so that from now on an effect under an
        older token is refused; refuse this one if a newer token was admitted already
        (ADR-0026-D5). The turn that claimed the effect admits its token when the effect
        starts, before its authority is checked. One conditional write on the record's
        revision."""
        for _attempt in range(_FENCE_ATTEMPTS):
            record = await self.change_set(change_set_id)
            _require_fence(record, fence)
            if record.effect_fence == fence:
                return
            try:
                await self._context.records.change_sets.replace(
                    replace(record, effect_fence=fence, revision=record.revision + 1)
                )
            except DmwError as error:
                if error.code is not ErrorCode.CONTENT_VERSION_CONFLICT:
                    raise
                continue
            return
        raise DmwError(
            ErrorCode.CONTENT_VERSION_CONFLICT,
            "The change set kept changing while this effect started; try again.",
            details={"change_set_id": str(change_set_id)},
        )

    async def record_decision(
        self, decision: ReviewDecision, *, fence: FencingToken | None = None
    ) -> ReviewDecision:
        """Write `decision` into its change set's record, in one write conditional on the
        record's revision, and copy it to the decision log. Returns the decision it repeats
        instead, if one was recorded with the same answer key or, for a merge, on the same
        head: one merge intent per head. With `fence`, a newer admitted token refuses the
        write; admitting one changes the revision, so a holder whose claim was taken over
        cannot record a decision after the check (ADR-0026, option A)."""
        for _attempt in range(_FENCE_ATTEMPTS):
            record = await self.change_set(decision.change_set_id)
            record.require_not_erasing()  # its outbox would go with it (Sol r1 S4)
            if fence is not None:
                _require_fence(record, fence)
            repeated = await self._repeated(record, decision)
            if repeated is not None:
                await self.copy_decisions(record)
                return repeated
            updated = _with_decision(replace(record, revision=record.revision + 1), decision)
            try:
                await self._context.records.change_sets.replace(updated)
            except DmwError as error:
                if error.code is not ErrorCode.CONTENT_VERSION_CONFLICT:
                    raise
                continue
            await self.copy_decisions(updated)
            return decision
        raise DmwError(
            ErrorCode.CONTENT_VERSION_CONFLICT,
            "The change set kept changing while the decision was recorded; try again.",
            details={"change_set_id": str(decision.change_set_id)},
        )

    async def decision_for_answer(
        self, change_set_id: ChangeSetId, answer_key: str | None
    ) -> ReviewDecision | None:
        """The decision a Thread answer with this key carried, copied or not yet."""
        if answer_key is None:
            return None
        record = await self.change_set(change_set_id)
        pending = next((d for d in record.pending_decisions if d.answer_key == answer_key), None)
        if pending is not None:
            return pending
        return await self._context.records.review_decisions.find_by_answer_key(
            change_set_id, answer_key
        )

    async def merge_intent(
        self, record: ChangeSetRecord, head: GitObjectId
    ) -> ReviewDecision | None:
        """The merge decision recorded on `head`, copied to the decision log first if a stop
        left it in the record."""
        await self.copy_decisions(record)
        decisions = await self._context.records.review_decisions.list_for(record.change_set_id)
        return merge_decision(decisions, head)

    async def copy_decisions(self, record: ChangeSetRecord) -> None:
        """Copy the decisions written with `record` to the decision log, then drop them from
        the record. Each keeps its ID, so copying one twice changes nothing."""
        if not record.pending_decisions:
            return
        decisions = self._context.records.review_decisions
        for decision in record.pending_decisions:
            await decisions.insert(decision)
        await self._context.records.change_sets.clear_pending_decisions(
            record.change_set_id, [decision.decision_id for decision in record.pending_decisions]
        )

    async def settle_outbox(self) -> list[ChangeSetRecord]:
        """Copy the decisions a stop left in their records, and return the records whose
        Thread notices module C has not confirmed yet: the outbox (ADR-0026-D4)."""
        await self._context.records.ensure_ready()
        records = await self._context.records.change_sets.list_with_outbox(_OUTBOX_BATCH)
        for record in records:
            await self.copy_decisions(record)
        return [
            record
            for record in records
            if record.undelivered_outcomes or record.undelivered_answers
        ]

    async def confirm_delivered(
        self,
        change_set_id: ChangeSetId,
        *,
        outcomes: Sequence[int] = (),
        answers: Sequence[str] = (),
    ) -> None:
        """Module C has delivered these notices to its Threads: drop them from the outbox."""
        if outcomes or answers:
            await self._context.records.change_sets.clear_delivered(
                change_set_id, outcomes=outcomes, answers=answers
            )

    async def require_effect_fence(
        self, change_set_id: ChangeSetId, fence: FencingToken | None
    ) -> None:
        """Refuse if an effect under a newer token than `fence` has started since."""
        if fence is not None:
            _require_fence(await self.change_set(change_set_id), fence)

    async def merge_change_set(
        self,
        change_set_id: ChangeSetId,
        *,
        reviewed_head: GitObjectId,
        actor: UserId,
        reason: str,
        fence: FencingToken | None = None,
    ) -> ChangeSetRecord:
        """Merge exactly `reviewed_head`, all items or none. Repeating a merge that Git has
        already done completes the record and returns it. With `fence`, a newer token
        admitted on the record refuses the merge before Git, and the record's write, on
        its revision, refuses it after."""
        record = await self.change_set(change_set_id)
        if record.state is ChangeSetState.MERGED:
            return record
        record.require_event(ChangeSetEvent.MERGE)
        if fence is not None:
            _require_fence(record, fence)
        admitted_at = await require_admitted_merge(self._context, record, reviewed_head)
        if self._admit_merge is not None:
            await self._admit_merge(record, reviewed_head, admitted_at)
        target_branch = branch_reference(record.target_branch_name)

        def merge_in_git() -> ChangeSetMergeFacts:
            store = self._context.open_store(record.collection_id)
            completed = find_completed_merge(
                store, change_set_id=change_set_id, target_branch=target_branch
            )
            if completed is None:
                completed = merge_change_set_branch(
                    store,
                    change_set_id=change_set_id,
                    target_branch=target_branch,
                    expected_change_set_head=reviewed_head,
                    expected_target_head=admitted_at,
                    description=CommitDescription(
                        message=f"Merge change set '{record.title}'", author=actor
                    ),
                )
            return ChangeSetMergeFacts(
                change_set_head=completed.change_set_head, merge_commit=completed.merge_commit
            )

        merge = await in_worker_thread(merge_in_git)
        return await self._record(record, ChangeSetEvent.MERGE, actor, reason, merge=merge)

    async def send_back_change_set(
        self,
        change_set_id: ChangeSetId,
        *,
        reviewed_head: GitObjectId,
        actor: UserId,
        reason: str,
        decision: ReviewDecision | None = None,
    ) -> ChangeSetRecord:
        """Return `reviewed_head` with feedback; the branch stays and takes commits. A commit
        on another head before the branch is confirmed at it conflicts; one after it follows
        the send-back. `decision` is written in the same write as the transition."""
        record = await self.change_set(change_set_id)
        await in_worker_thread(
            lambda: confirm_change_set_head(
                self._context.open_store(record.collection_id),
                change_set_id=change_set_id,
                head=reviewed_head,
            )
        )
        return await self._record(
            record, ChangeSetEvent.SEND_BACK, actor, reason, decision=decision
        )

    async def resubmit_change_set(
        self, change_set_id: ChangeSetId, *, actor: UserId, reason: str
    ) -> ChangeSetRecord:
        record = await self.change_set(change_set_id)
        if record.state is ChangeSetState.OPEN:
            return record  # A revision resubmitted it already (`commit_to_change_set`).
        return await self._record(record, ChangeSetEvent.RESUBMIT, actor, reason)

    async def scrap_change_set(
        self,
        change_set_id: ChangeSetId,
        *,
        actor: UserId,
        reason: str,
        reviewed_head: GitObjectId | None = None,
        decision: ReviewDecision | None = None,
    ) -> ChangeSetRecord:
        """Close it as redundant or outdated; its commits stay under an archive ref. With
        `reviewed_head`, only that head: a commit on the branch since conflicts. `decision`
        is written in the same write as the transition."""
        record = await self.change_set(change_set_id)
        record.require_event(ChangeSetEvent.SCRAP)

        def scrap_in_git() -> None:
            store = self._context.open_store(record.collection_id)
            if not branch_closed_as_scrapped(store, change_set_id):
                close_change_set_branch_as_scrapped(
                    store, change_set_id=change_set_id, expected_head=reviewed_head
                )

        await in_worker_thread(scrap_in_git)
        return await self._record(record, ChangeSetEvent.SCRAP, actor, reason, decision=decision)

    async def reopen_change_set(
        self, change_set_id: ChangeSetId, *, actor: UserId, reason: str
    ) -> ChangeSetRecord:
        record = await self.change_set(change_set_id)
        record.require_event(ChangeSetEvent.REOPEN)

        def reopen_in_git() -> None:
            store = self._context.open_store(record.collection_id)
            if branch_closed_as_scrapped(store, change_set_id):
                reopen_change_set_branch(store, change_set_id=change_set_id)

        await in_worker_thread(reopen_in_git)
        return await self._record(record, ChangeSetEvent.REOPEN, actor, reason)

    async def _record(  # noqa: PLR0913 - one transition, by keyword
        self,
        record: ChangeSetRecord,
        event: ChangeSetEvent,
        actor: UserId,
        reason: str,
        *,
        merge: ChangeSetMergeFacts | None = None,
        decision: ReviewDecision | None = None,
    ) -> ChangeSetRecord:
        entry = ChangeSetHistoryEntry(
            event=event, actor=actor, at=self._context.now(), reason=reason
        )
        updated = record.after(entry, merge=merge)
        if event in REVIEW_OUTCOMES:
            updated = replace(
                updated, undelivered_outcomes=(*updated.undelivered_outcomes, len(record.history))
            )
        if decision is not None:
            updated = _with_decision(updated, decision)
        await self._context.records.change_sets.replace(updated)
        await self.copy_decisions(updated)
        events = self._context.events
        if event in REVIEW_OUTCOMES and events is not None:
            collection = await self._context.collection(record.collection_id)
            await events.publish(
                ChangeSetOutcomeRecorded(
                    change_set_id=record.change_set_id, project_id=collection.project_id
                )
            )
        return updated

    async def _repeated(
        self, record: ChangeSetRecord, decision: ReviewDecision
    ) -> ReviewDecision | None:
        """The decision recorded before that `decision` repeats: the same Thread answer, or
        a merge of the same head."""

        def repeats(earlier: ReviewDecision) -> bool:
            if decision.answer_key is not None and earlier.answer_key == decision.answer_key:
                return True
            return (
                decision.kind is ReviewDecisionKind.MERGE
                and earlier.kind is ReviewDecisionKind.MERGE
                and earlier.reviewed_head == decision.reviewed_head
            )

        pending = next((d for d in record.pending_decisions if repeats(d)), None)
        if pending is not None:
            return pending
        # Read after the record: a decision is dropped from it only once it is copied there.
        if decision.answer_key is not None:
            answered = await self._context.records.review_decisions.find_by_answer_key(
                record.change_set_id, decision.answer_key
            )
            if answered is not None:
                return answered
        if decision.kind is not ReviewDecisionKind.MERGE:
            return None
        return await self.merge_intent(record, decision.reviewed_head)


def _with_decision(record: ChangeSetRecord, decision: ReviewDecision) -> ChangeSetRecord:
    """`record` holding `decision` to copy, and its Thread answer to confirm, if it has one."""
    answers = record.undelivered_answers
    if decision.answer_key is not None:
        answers = (*answers, decision.answer_key)
    return replace(
        record,
        pending_decisions=(*record.pending_decisions, decision),
        undelivered_answers=answers,
    )


def _require_fence(record: ChangeSetRecord, fence: FencingToken) -> None:
    if fence.is_superseded_by(record.effect_fence):
        raise DmwError(
            ErrorCode.CONTENT_VERSION_CONFLICT,
            "A newer claim of this step has taken the effect over; this one is stale.",
            details={
                "change_set_id": str(record.change_set_id),
                "reason": "stale_fencing_token",
            },
        )
