"""How a Thread learns what became of its change sets (ADR-0026-D4).

Module B publishes `ChangeSetOutcomeRecorded` when a change set is sent back, scrapped or
merged, by any path. Each Thread named as the change set's origin, and its review Thread,
gets one `outcome_notice` per outcome, read from B's history, which stays the truth: the
notice is keyed by the change set and the outcome's place in that history, so it is written
once however often it is delivered.

B saves each outcome's notice in the change set's outbox, in the write that records the
outcome, and this confirms it once the notices are in their Threads. The event is the fast
path; the outbox sweep, at startup and every maintenance round of any process, delivers what
a stop left, review answers included (`ChangeSetReviewAnswers.deliver`). A stop between B's
write and the notice loses nothing (ADR-0026-D4, option A). Startup also reconciles the
change sets of open Threads, for outcomes recorded before the outbox existed.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, final

from dmw.content.public.reviews import REVIEW_OUTCOMES
from dmw.content.public.versioning import ChangeSetEvent
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId
from dmw.threads.domain.entries import (
    SYSTEM_AUTHOR,
    HumanInputPayload,
    HumanStepRequestedPayload,
    OutcomeNoticePayload,
)
from dmw.threads.domain.turn_entries import ChangeSetResult, StepOutputPayload
from dmw.threads.services.thread_log.log import EntryDraft

if TYPE_CHECKING:
    from dmw.content.public.versioning import ChangeSetRecord
    from dmw.kernel.events import ChangeSetOutcomeRecorded
    from dmw.kernel.ids import ThreadId
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.thread_actions.change_set_reviews import ChangeSetReviewAnswers

OUTCOME_KEY_PREFIX: Final = "outcome:"


@final
class ReviewOutcomes:
    __slots__ = ("_answers", "_context")

    def __init__(self, context: ServiceContext, answers: ChangeSetReviewAnswers) -> None:
        self._context = context
        self._answers = answers

    async def on_outcome_recorded(self, event: ChangeSetOutcomeRecorded) -> None:
        await self.note(event.change_set_id)

    async def sweep(self) -> None:
        """Deliver what module B's outbox still holds: outcome notices and review answers."""
        for record in await self._context.content.change_sets.settle_outbox():
            if record.undelivered_outcomes:
                await self.note(record.change_set_id)
            for answer_key in record.undelivered_answers:
                await self._answers.deliver(record.change_set_id, answer_key)

    async def note(self, change_set_id: ChangeSetId) -> None:
        """Write the change set's outcomes into its origin Threads and its review Thread,
        each once, refresh each Thread's list line, then confirm them to B's outbox."""
        content = self._context.content
        try:
            record, collection = await content.project_change_sets.project_change_set(change_set_id)
        except DmwError as error:
            if error.code is not ErrorCode.RESOURCE_NOT_FOUND:
                raise
            # A corpus change set, such as an import a Run proposed: its Run learns the outcome
            # too, so its goal reads the merge (W-22).
            record, collection = await content.corpus_change_sets.corpus_change_set(change_set_id)
        outcomes = [
            (position, entry)
            for position, entry in enumerate(record.history)
            if entry.event in REVIEW_OUTCOMES
        ]
        if not outcomes:
            await self._confirm(record)
            return
        threads: dict[ThreadId, None] = {}
        if record.origin is not None:
            threads.update(dict.fromkeys(ref.thread_id for ref in record.origin.thread_entries))
        subject = await content.review_subjects.find(change_set_id)
        if subject is not None:
            threads[subject.thread_id] = None
        storage, log = self._context.storage, self._context.log
        for thread_id in threads:
            thread = await storage.threads.find(thread_id)
            if thread is None or thread.project_id != collection.project_id:
                continue
            for position, entry in outcomes:
                await log.append(
                    thread,
                    EntryDraft(
                        author=SYSTEM_AUTHOR,
                        payload=OutcomeNoticePayload(
                            kind="outcome_notice",
                            change_set_id=str(change_set_id),
                            outcome=entry.event,
                            by=str(entry.actor),
                            reason=entry.reason,
                            merged_head=(
                                str(record.merge.change_set_head)
                                if entry.event is ChangeSetEvent.MERGE and record.merge is not None
                                else None
                            ),
                        ),
                        idempotency_key=f"{OUTCOME_KEY_PREFIX}{change_set_id}:{position}",
                    ),
                    expected_last=None,
                )
            # The runner writes the record the Thread list reads and tells the list (W-22 X02);
            # it runs no work.
            await self._context.runner.refresh(thread_id)
        await self._confirm(record)

    async def _confirm(self, record: ChangeSetRecord) -> None:
        """Every outcome `record` lists as undelivered is now in its Threads."""
        await self._context.content.change_sets.confirm_delivered(
            record.change_set_id, outcomes=record.undelivered_outcomes
        )

    async def reconcile(self, thread_id: ThreadId) -> None:
        """At startup: the outcomes of every change set the Thread's own entries proposed,
        answered or asked to review, for outcomes recorded before B's outbox existed."""
        thread = await self._context.storage.threads.find(thread_id)
        if thread is None:
            return
        change_sets: dict[str, None] = {}
        for entry in await self._context.log.read_path(thread):
            if entry.number < thread.first_own_number:
                continue
            payload = entry.payload
            reviewed = (
                payload.reviewed_input() if isinstance(payload, HumanStepRequestedPayload) else None
            )
            output = (
                payload.output
                if isinstance(payload, StepOutputPayload)
                else payload.result
                if isinstance(payload, HumanInputPayload)
                else reviewed.value
                if reviewed is not None
                else None
            )
            if isinstance(output, ChangeSetResult):
                change_sets[output.change_set_id] = None
        for change_set_id in change_sets:
            await self.note(ChangeSetId.parse(change_set_id))
