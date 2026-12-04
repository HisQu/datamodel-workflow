"""The change sets of Runs being erased, and the erasure of their scrapped proposals (the
orchestrator's brief of 4 Nov, after Johannes's go of 07:55 to 08:08 to purge four test Runs;
the design note of 4 Nov 08:42).

Module C erases Runs (F158 part 3) and asks here which change sets they proposed or reviewed,
and what keeps each: a change set is someone's content. One that nothing keeps is scrapped,
was proposed from the Runs' entries alone, has its review claimed by none or one of them, has
no comment or issue written in its review, and no notice waiting for its Threads. Module B
erases such a change set when module C names it: a marker on its record, written conditionally
on the revision read, refuses every transition from then on; the checks run again under it;
the call stamps the marker as its own, again conditionally, before anything goes; then its
review records go, then its Git refs, and its record last, so a call cut short is
finished by the next one, and a change set already gone is done. Merged change sets are never
erased.

Who may erase is decided before these calls; they receive the actor only.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Final, final

from dmw.content.domain.change_sets import ChangeSetErasure, ChangeSetState
from dmw.content.domain.run_change_sets import ChangeSetKeep, RunChangeSet
from dmw.content.services.context import in_worker_thread
from dmw.content.versioning.branch_operations import remove_change_set_references
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from collections.abc import Sequence

    from pydantic import JsonValue

    from dmw.content.domain.change_sets import ChangeSetRecord
    from dmw.content.services.context import ContentContext
    from dmw.kernel.ids import ChangeSetId, ThreadId, UserId


@final
class RunProposalErasure:
    __slots__ = ("_context",)

    def __init__(self, context: ContentContext) -> None:
        self._context = context

    async def change_sets_of_runs(self, thread_ids: Sequence[ThreadId]) -> tuple[RunChangeSet, ...]:
        """Every change set these Runs proposed or reviewed, by ID, with what keeps it."""
        records = self._context.records
        await records.ensure_ready()
        runs = frozenset(thread_ids)
        found: dict[str, RunChangeSet] = {}
        for record in await records.change_sets.list_from_threads(thread_ids):
            identifier = str(record.change_set_id)
            keeps = await self._keeps(record, runs)
            found[identifier] = RunChangeSet(identifier, record.state.value, "proposed", keeps)
        for subject in await records.review_subjects.list_of_threads(thread_ids):
            identifier = str(subject.change_set_id)
            if identifier not in found:
                reviewed = await records.change_sets.find(subject.change_set_id)
                state = reviewed.state.value if reviewed is not None else "gone"
                found[identifier] = RunChangeSet(
                    identifier, state, "reviewed", (ChangeSetKeep.REVIEWED_ONLY,)
                )
        return tuple(found[key] for key in sorted(found))

    async def erase(
        self, change_set_ids: Sequence[ChangeSetId], *, of_runs: Sequence[ThreadId], actor: UserId
    ) -> None:
        """Erase each change set, which `of_runs` alone proposed, with its review records and
        refs; one gone already is done. `ILLEGAL_STATE_TRANSITION` names the first that
        something keeps, and erases nothing of it; `CONTENT_VERSION_CONFLICT` if one changed
        since it was read, or another call is erasing it. Each refusal's `erased` lists the IDs
        before it, all gone by then."""
        await self._context.records.ensure_ready()
        runs = frozenset(of_runs)
        for position, change_set_id in enumerate(change_set_ids):
            try:
                await self._erase(change_set_id, runs, actor)
            except DmwError as error:
                if error.code not in _REFUSALS:
                    raise
                erased: list[JsonValue] = [str(each) for each in change_set_ids[:position]]
                details: dict[str, JsonValue] = {
                    **error.details,
                    "change_set_id": str(change_set_id),
                    "erased": erased,
                }
                raise DmwError(error.code, error.message, details=details, cause=error) from error

    async def _erase(
        self, change_set_id: ChangeSetId, runs: frozenset[ThreadId], actor: UserId
    ) -> None:
        records = self._context.records
        record = await records.change_sets.find(change_set_id)
        if record is None:  # its record goes last: nothing of it is left
            return
        marked_here = record.erasing is None
        if marked_here:
            if keeps := await self._keeps(record, runs):
                raise _kept(record, keeps)
            record = await self._marked(record, actor)  # a transition since conflicts here
        # Under the marker no transition happens; a comment, a claim or a decision still can.
        if keeps := await self._keeps(record, runs):
            if marked_here:  # only the call that marked it, and only if no call stamped it since
                await records.change_sets.replace(
                    replace(record, erasing=None, revision=record.revision + 1)
                )
            raise _kept(record, keeps)
        # Stamped before anything goes: the call that marked it can no longer let it go, and of
        # two calls erasing it, one goes on (Sol r1 S5).
        record = await self._marked(record, actor)
        await records.remove_review_records(change_set_id, claimed_by=tuple(runs))
        collection_id = record.collection_id
        await in_worker_thread(
            lambda: remove_change_set_references(
                self._context.open_store(collection_id), change_set_id=change_set_id
            )
        )
        await records.change_sets.delete_erasing(change_set_id)

    async def _marked(self, record: ChangeSetRecord, actor: UserId) -> ChangeSetRecord:
        """The record with this call's marker, written on the revision read."""
        marked = replace(
            record,
            erasing=ChangeSetErasure(by=actor, at=self._context.now()),
            revision=record.revision + 1,
        )
        await self._context.records.change_sets.replace(marked)
        return marked

    async def _keeps(
        self, record: ChangeSetRecord, runs: frozenset[ThreadId]
    ) -> tuple[ChangeSetKeep, ...]:
        records = self._context.records
        origin = () if record.origin is None else record.origin.thread_entries
        subject = await records.review_subjects.find(record.change_set_id)
        found = {
            ChangeSetKeep.STATE: record.state is not ChangeSetState.SCRAPPED,
            ChangeSetKeep.PROPOSED_WITH_OTHERS: not origin
            or any(entry.thread_id not in runs for entry in origin),
            ChangeSetKeep.REVIEWED_ELSEWHERE: subject is not None and subject.thread_id not in runs,
            ChangeSetKeep.DISCUSSED: bool(await records.discussion_in(record.change_set_id)),
            ChangeSetKeep.NOTICES_PENDING: bool(
                record.pending_decisions
                or record.undelivered_outcomes
                or record.undelivered_answers
            ),
        }
        return tuple(keep for keep, holds in found.items() if holds)


_REFUSALS: Final = frozenset(
    {ErrorCode.ILLEGAL_STATE_TRANSITION, ErrorCode.CONTENT_VERSION_CONFLICT}
)


def _kept(record: ChangeSetRecord, keeps: tuple[ChangeSetKeep, ...]) -> DmwError:
    return DmwError(
        ErrorCode.ILLEGAL_STATE_TRANSITION,
        "Something keeps this change set; nothing of it was erased.",
        details={
            "change_set_id": str(record.change_set_id),
            "state": record.state.value,
            "keeps": [keep.value for keep in keeps],
        },
    )
