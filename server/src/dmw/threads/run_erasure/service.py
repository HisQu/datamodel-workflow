"""Erasing Runs with everything they produced, on a list a person confirmed (F158 part 3,
Johannes, 3 Nov: "remove the failed example of 3/1482 from existance and that that workflow run
ever ran"; 11:44: "Yes go ahead on removing the 3/1482 run").

The caller names root Runs of one project. Their sub-Runs are those the batches their steps
started ran (`run_plan_units`), down to the last; a fork is not one, it is built on them.

`inventory` reads, and changes nothing: the Runs, their batches, how many records of each kind
go with them, their knowledge data (module D), and what keeps them, by kind and ID, never
content: a Run still running, a fork, a memory kept from them, another Thread, batch or item
naming them, a comment or issue on their entries, a change set they proposed or reviewed
(module B), a release that holds one of their results, or a result of another Run in their
lineages (module D). Its digest is what a person confirms.

`erase` takes that digest and runs one stored operation through its states (operation.py): it
freezes the confirmed IDs, closes every Run before anything is deleted, reads everything that
keeps them once more and compares the selection with the frozen one; then it removes only the
frozen IDs: module D the results (checking again first), each Run through module C's one
removal (`RunRemoval`), sub-Runs first, its live hosting records, then the batches and the
tool uploads of its turns. A refusal erases nothing, and the Runs it closed stay closed. A call
cut short is finished by the same call; the operation is the one audit record.
"""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING, final

from dmw.content.public.reviews import DiscussionSubject, SubjectKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import BatchId, ChangeSetId, ThreadId, TurnId
from dmw.kernel.refs import ThreadEntryRef
from dmw.threads.domain.lifecycles import ThreadState
from dmw.threads.events import ThreadListingChanged
from dmw.threads.run_erasure.inventory import ErasureInventory, ErasureReport
from dmw.threads.run_erasure.operation import (
    ErasureKeptKind,
    ErasureOperation,
    ErasureState,
    Kept,
)

if TYPE_CHECKING:
    from collections.abc import Collection, Sequence

    from dmw.data import RunResults
    from dmw.kernel.ids import ProjectId, UserId
    from dmw.threads.ports import RunResultErasure
    from dmw.threads.run_erasure.persistence.records import ErasureRecords
    from dmw.threads.run_removal.service import RunRemoval
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.thread_actions.thread_control import Hosting
    from dmw.threads.services.tool_turns.tool_uploads import ToolUploads


@final
class RunErasure:
    __slots__ = ("_context", "_hosting", "_records", "_removal", "_results", "_uploads")

    def __init__(  # noqa: PLR0913 - each owner the erasure asks, by keyword
        self,
        context: ServiceContext,
        *,
        records: ErasureRecords,
        hosting: Hosting,
        removal: RunRemoval,
        results: RunResultErasure,
        uploads: ToolUploads,
    ) -> None:
        self._context = context
        self._records = records
        self._hosting = hosting
        self._removal = removal
        self._results = results
        self._uploads = uploads

    async def inventory(self, project_id: ProjectId, roots: Sequence[ThreadId]) -> ErasureInventory:
        records = self._records
        held = await records.in_project(project_id, roots)
        batches, sub_runs = await records.started_by(held)
        runs = [*held, *sub_runs]
        results = await self._results.results_of_runs(project_id, runs)
        proposals = await self._erasable_proposals(runs)
        return ErasureInventory(
            project_id=str(project_id),
            roots=tuple(str(root) for root in held),
            sub_runs=tuple(str(run) for run in sub_runs),
            missing=tuple(str(root) for root in roots if root not in held),
            batches=tuple(str(batch) for batch in batches),
            records=await records.counts(runs, batches),
            results=results.results,
            proposals=tuple(str(proposal) for proposal in proposals),
            kept=await self._kept(project_id, runs, batches, results, own=proposals),
        )

    async def erase(
        self,
        project_id: ProjectId,
        roots: Sequence[ThreadId],
        *,
        confirmed: str,
        actor: UserId,
        backup: str | None,
    ) -> ErasureReport:
        """Erase the Runs as the confirmed inventory lists them, or finish the erasure a call
        with this digest began; `actor` runs the project."""
        operation = await self._records.find(confirmed)
        if operation is None:
            operation = await self._start(project_id, roots, confirmed, actor, backup)
        if operation.project_id != project_id or set(operation.roots) != set(roots):
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "This digest confirmed another list of Runs.",
                details={"digest": confirmed},
            )
        while True:
            match operation.state:
                case ErasureState.FENCING:
                    operation = await self._fence(operation, actor)
                case ErasureState.ERASING_RESULTS:
                    operation = await self._erase_results(operation)
                case ErasureState.REMOVING_RUNS:
                    operation = await self._remove_runs(operation, actor)
                case ErasureState.REMOVING_BATCHES:
                    operation = await self._remove_batches(operation)
                case ErasureState.REFUSED:
                    raise _refusal(operation)
                case ErasureState.DONE:
                    return ErasureReport(
                        digest=operation.digest,
                        runs=len(operation.runs),
                        results=len(operation.results),
                        batches=len(operation.batches),
                    )

    async def _start(
        self,
        project_id: ProjectId,
        roots: Sequence[ThreadId],
        confirmed: str,
        actor: UserId,
        backup: str | None,
    ) -> ErasureOperation:
        """The operation with the confirmed IDs and entries frozen, before anything changes.
        The digest is read again after each Run's last entry: one written in between refuses
        here, one written later refuses at the fence (Sol r2 S7)."""
        inventory = await self._confirmed(project_id, roots, confirmed)
        if not inventory.erasable:
            raise DmwError(
                ErrorCode.ILLEGAL_STATE_TRANSITION,
                "Something keeps these Runs; nothing was erased.",
                details={"digest": inventory.digest},
            )
        runs = [ThreadId.parse(run) for run in (*inventory.sub_runs, *inventory.roots)]
        boundary = {run: (await self._context.runner.load(run)).view.last_number for run in runs}
        await self._confirmed(project_id, roots, confirmed)
        return await self._records.start(
            ErasureOperation(
                digest=inventory.digest,
                project_id=project_id,
                by=actor,
                started_at=self._context.now(),
                backup=backup,
                state=ErasureState.FENCING,
                roots=tuple(ThreadId.parse(run) for run in inventory.roots),
                sub_runs=tuple(ThreadId.parse(run) for run in inventory.sub_runs),
                batches=tuple(BatchId.parse(batch) for batch in inventory.batches),
                results=inventory.results,
                turns=tuple(await self._records.turn_ids(runs)),
                records=dict(inventory.records),
                boundary=boundary,
                proposals=inventory.proposals,
            )
        )

    async def _confirmed(
        self, project_id: ProjectId, roots: Sequence[ThreadId], confirmed: str
    ) -> ErasureInventory:
        inventory = await self.inventory(project_id, roots)
        if inventory.digest != confirmed:
            raise DmwError(
                ErrorCode.CONTENT_VERSION_CONFLICT,
                "What these Runs hold changed since the list was confirmed; nothing was erased.",
                details={"confirmed": confirmed, "now": inventory.digest},
            )
        return inventory

    async def _fence(self, operation: ErasureOperation, actor: UserId) -> ErasureOperation:
        """Close every Run on exactly the last entry the confirmed list holds, so no turn,
        message or step writes to it any more, and one written since refuses. The close is
        recorded before it happens and withdrawn if it does not (Sol r2 S9). Nothing is
        erased here; the check comes right before the results go."""
        for run in operation.runs:
            if run in operation.fenced:
                continue
            view = (await self._context.runner.load(run)).view
            if view.state is ThreadState.CLOSED:
                # Closed before the list, or by this erasure's own close, which an earlier
                # call recorded but could not see through: its one entry, nothing else
                # (Sol r3 S10).
                own_close = 1 if run in operation.closed else 0
                if view.last_number != operation.boundary[run] + own_close:
                    return await self._refuse(
                        operation, {ErasureKeptKind.WRITTEN_SINCE: (str(run),)}
                    )
                operation = await self._records.fenced(operation, run, view.last_number)
                continue
            if view.open_turn is not None:
                return await self._refuse(operation, {ErasureKeptKind.RUNNING: (str(run),)})
            operation = await self._records.closing(operation, run)
            try:
                await self._hosting.close(
                    run,
                    actor,
                    actor_administers_project=True,
                    expected_last_entry=operation.boundary[run],
                )
            except DmwError as error:
                if error.code not in {ErrorCode.THREAD_LOG_CONFLICT, ErrorCode.THREAD_BUSY}:
                    raise
                operation = await self._records.not_closed(operation, run)
                return await self._refuse(operation, {ErasureKeptKind.WRITTEN_SINCE: (str(run),)})
            # The conditional close appended exactly one entry after the boundary; the Run as
            # `close` reloads it may hold more by then, which the checks refuse (Sol r4 S12).
            operation = await self._records.fenced(operation, run, operation.boundary[run] + 1)
        return await self._records.move(operation, ErasureState.ERASING_RESULTS)

    async def _moved(self, operation: ErasureOperation) -> tuple[str, ...]:
        """The Runs still held that are no longer as the fence left them: reopened, written
        to or running (Sol r2 S8). A Run already removed has not moved."""
        return tuple([str(run) for run in operation.runs if await self._run_moved(operation, run)])

    async def _run_moved(self, operation: ErasureOperation, run: ThreadId) -> bool:
        if await self._context.storage.threads.find(run) is None:
            return False
        view = (await self._context.runner.load(run)).view
        closed = view.state is ThreadState.CLOSED and view.open_turn is None
        return not closed or view.last_number != operation.fenced.get(run)

    async def _check(self, operation: ErasureOperation) -> Kept:
        """Everything that keeps the frozen Runs, read now, right before their results go:
        each call, a resume hours later too (Sol r2 S8)."""
        kept: Kept = {}
        if moved := await self._moved(operation):
            kept[ErasureKeptKind.MOVED] = moved
        batches, sub_runs = await self._records.started_by(operation.roots)
        if set(sub_runs) != set(operation.sub_runs) or set(batches) != set(operation.batches):
            kept[ErasureKeptKind.STARTED_SINCE] = tuple(
                sorted(
                    {str(r) for r in sub_runs} ^ {str(r) for r in operation.sub_runs}
                    | {str(b) for b in batches} ^ {str(b) for b in operation.batches}
                )
            )
        results = await self._results.results_of_runs(operation.project_id, operation.runs)
        if new := sorted(set(results.results) - set(operation.results)):
            kept[ErasureKeptKind.RECORDED_SINCE] = tuple(new)
        own = await self._erasable_proposals(operation.runs)
        kept.update(
            await self._kept(
                operation.project_id,
                operation.runs,
                operation.batches,
                results,
                own=[proposal for proposal in own if str(proposal) in operation.proposals],
            )
        )
        if kept:  # what an earlier call of the same erasure already took (Sol r1 S2)
            gone = set(operation.proposals) - await self._listed_proposals(operation.runs)
            erased = (*sorted(set(operation.results) - set(results.results)), *sorted(gone))
            if erased:
                kept[ErasureKeptKind.ALREADY_ERASED] = erased
        return kept

    async def _erase_results(self, operation: ErasureOperation) -> ErasureOperation:
        if kept := await self._check(operation):
            return await self._refuse(operation, kept)
        try:  # module B checks each again under its own conditional write
            await self._context.content.run_proposal_erasure.erase(
                [ChangeSetId.parse(proposal) for proposal in operation.proposals],
                of_runs=operation.runs,
                actor=operation.by,
            )
        except DmwError as error:
            if error.code not in {
                ErrorCode.ILLEGAL_STATE_TRANSITION,
                ErrorCode.CONTENT_VERSION_CONFLICT,
            }:
                raise
            return await self._refuse(operation, await self._proposal_refusal(operation, error))
        try:
            await self._results.erase(operation.project_id, operation.results)
        except DmwError as error:  # a release or lineage result made since: none erased
            if error.code is not ErrorCode.ILLEGAL_STATE_TRANSITION:
                raise
            details = error.details or {}
            kept = {
                kind: tuple(str(value) for value in values)
                for detail, kind in (
                    ("releases", ErasureKeptKind.RELEASES),
                    ("built_on", ErasureKeptKind.LINEAGE),
                )
                if isinstance(values := details.get(detail), list) and values
            }
            if operation.proposals:  # module B erased them all just before
                kept[ErasureKeptKind.ALREADY_ERASED] = operation.proposals
            return await self._refuse(operation, kept)
        return await self._records.move(operation, ErasureState.REMOVING_RUNS)

    async def _remove_runs(self, operation: ErasureOperation, actor: UserId) -> ErasureOperation:
        """Each Run through the one removal of Runs; its check, before any close and again
        under the Run's lock, holds the Run to its fence too (Sol r3 S11). Each Run removed
        leaves the project's live lists (`thread_unlisted`, its owner's decision, 3 Nov)."""
        for run in operation.runs:
            kept = await self._removal.remove_unless_kept(
                run,
                actor,
                kept_by=partial(self._kept_at_removal, operation, run),
                keeps=bool,
            )
            if kept is not None:  # `None` alone means removed; `{}` is a close that conflicted
                raise DmwError(
                    ErrorCode.ILLEGAL_STATE_TRANSITION,
                    "A Run was built on, reopened or written to after the last check; its "
                    "results are gone, the Run stays. Settle it, then call again to finish.",
                    details={
                        "thread_id": str(run),
                        "kept": {kind.value: list(ids) for kind, ids in kept.items()},
                    },
                )
            await self._context.events.publish(
                ThreadListingChanged(thread_id=run, project_id=operation.project_id)
            )
            await self._records.remove_live_records(run)
        return await self._records.move(operation, ErasureState.REMOVING_BATCHES)

    async def _remove_batches(self, operation: ErasureOperation) -> ErasureOperation:
        await self._records.remove_batches(operation.batches)
        for turn in operation.turns:
            await self._uploads.discard(TurnId.parse(turn))
        return await self._records.move(operation, ErasureState.DONE)

    async def _refuse(self, operation: ErasureOperation, kept: Kept) -> ErasureOperation:
        refused = await self._records.move(operation, ErasureState.REFUSED, kept=kept)
        raise _refusal(refused)

    async def _kept(
        self,
        project_id: ProjectId,
        runs: Sequence[ThreadId],
        batches: Sequence[BatchId],
        results: RunResults,
        *,
        own: Collection[ChangeSetId],
    ) -> Kept:
        kept = await self._kept_by_people_of(project_id, runs, batches, own=own)
        running = [str(run) for run in runs if await self._running(run)]
        if running:
            kept[ErasureKeptKind.RUNNING] = tuple(running)
        if results.released:
            kept[ErasureKeptKind.RELEASES] = results.released
        if results.built_on:
            kept[ErasureKeptKind.LINEAGE] = results.built_on
        return kept

    async def _kept_at_removal(self, operation: ErasureOperation, run: ThreadId) -> Kept:
        kept = await self._kept_by_people_of(
            operation.project_id,
            operation.runs,
            operation.batches,
            own=[ChangeSetId.parse(proposal) for proposal in operation.proposals],
        )
        if await self._run_moved(operation, run):
            kept[ErasureKeptKind.MOVED] = (str(run),)
        return kept

    async def _kept_by_people_of(
        self,
        project_id: ProjectId,
        runs: Sequence[ThreadId],
        batches: Sequence[BatchId],
        *,
        own: Collection[ChangeSetId],
    ) -> Kept:
        """What people or agents built on the Runs from outside them: what keeps a Run at
        its removal, too. The Runs' `own` scrapped proposals go with them, so keep nothing."""
        kept: Kept = {
            kind: tuple(ids) for kind, ids in (await self._records.built_on(runs, batches)).items()
        }
        if discussed := await self._discussed(project_id, runs):
            kept[ErasureKeptKind.COMMENTS] = discussed
        going = {str(proposal) for proposal in own}
        change_sets = [
            found
            for found in await self._context.content.run_proposal_erasure.change_sets_of_runs(runs)
            if found.change_set_id not in going
        ]
        if named := await self._records.naming_proposals(list(own), runs, batches):
            kept[ErasureKeptKind.NAMED_ELSEWHERE] = (
                *kept.get(ErasureKeptKind.NAMED_ELSEWHERE, ()),
                *named,
            )
        if change_sets:
            kept[ErasureKeptKind.CHANGE_SETS] = tuple(
                f"{found.change_set_id} ({', '.join(found.keeps) or found.state})"
                for found in change_sets
            )
        return kept

    async def _proposal_refusal(self, operation: ErasureOperation, error: DmwError) -> Kept:
        """What module B's refusal names: the change set that keeps the Runs now, and those of
        the frozen list it erased before it (no longer listed)."""
        refused = (error.details or {}).get("change_set_id")
        kept: Kept = {
            ErasureKeptKind.CHANGE_SETS: (str(refused),) if refused else operation.proposals
        }
        left = await self._listed_proposals(operation.runs)
        if erased := tuple(proposal for proposal in operation.proposals if proposal not in left):
            kept[ErasureKeptKind.ALREADY_ERASED] = erased
        return kept

    async def _listed_proposals(self, runs: Sequence[ThreadId]) -> set[str]:
        """Every change set module B still lists for the Runs, kept or not: a frozen proposal
        missing here is gone."""
        found = await self._context.content.run_proposal_erasure.change_sets_of_runs(runs)
        return {each.change_set_id for each in found}

    async def _erasable_proposals(self, runs: Sequence[ThreadId]) -> tuple[ChangeSetId, ...]:
        """The change sets module B erases with the Runs: those it names no keeper for."""
        found = await self._context.content.run_proposal_erasure.change_sets_of_runs(runs)
        return tuple(ChangeSetId.parse(each.change_set_id) for each in found if not each.keeps)

    async def _running(self, run: ThreadId) -> bool:
        if await self._context.storage.threads.find(run) is None:
            return False
        return (await self._context.runner.load(run)).view.open_turn is not None

    async def _discussed(self, project_id: ProjectId, runs: Sequence[ThreadId]) -> tuple[str, ...]:
        entries = [
            ThreadEntryRef(ThreadId.parse(run), number)
            for run, number in await self._records.entry_numbers(runs)
        ]
        if not entries:
            return ()
        discussion = await self._context.content.discussions.discussion_of(
            project_id,
            [DiscussionSubject(kind=SubjectKind.THREAD_ENTRY, value=str(e)) for e in entries],
        )
        return (
            *(str(comment.comment_id) for comment in discussion.comments),
            *(str(issue.issue_id) for issue in discussion.issues),
        )


def _refusal(operation: ErasureOperation) -> DmwError:
    erased = ErasureKeptKind.ALREADY_ERASED in operation.kept
    return DmwError(
        ErrorCode.ILLEGAL_STATE_TRANSITION,
        "Something keeps these Runs; "
        + ("only what is named as already erased went" if erased else "nothing was erased")
        + ". The Runs this erasure closed stay closed: reopen those that should go on.",
        details={
            "digest": operation.digest,
            "kept": {kind.value: list(ids) for kind, ids in operation.kept.items()},
            "closed": [str(run) for run in operation.closed],
        },
    )
