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

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, final

from dmw.content.public.reviews import DiscussionSubject, SubjectKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import BatchId, ThreadId, TurnId
from dmw.kernel.json_forms.rfc8785 import jcs_digest
from dmw.kernel.refs import ThreadEntryRef
from dmw.threads.domain.lifecycles import ThreadState
from dmw.threads.run_erasure.operation import ErasureOperation, ErasureState

if TYPE_CHECKING:
    from collections.abc import Sequence

    from pydantic import JsonValue

    from dmw.data import RunResults
    from dmw.kernel.ids import ProjectId, UserId
    from dmw.threads.ports import RunResultErasure
    from dmw.threads.run_erasure.persistence.records import ErasureRecords
    from dmw.threads.run_removal.service import RunRemoval
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.thread_actions.thread_control import Hosting
    from dmw.threads.services.tool_turns.tool_uploads import ToolUploads

type Kept = dict[str, tuple[str, ...]]


@dataclass(frozen=True, slots=True, kw_only=True)
class ErasureInventory:
    project_id: str
    roots: tuple[str, ...]
    sub_runs: tuple[str, ...]
    missing: tuple[str, ...]
    """Named Runs the project does not hold."""
    batches: tuple[str, ...]
    records: dict[str, int]
    """How many records of each kind go with the Runs, by collection."""
    results: tuple[str, ...]
    """Their knowledge data, by result key."""
    kept: Kept = field(default_factory=dict)
    """What keeps the Runs, by kind, each by ID."""

    @property
    def erasable(self) -> bool:
        return not self.missing and not self.kept

    def as_json(self) -> dict[str, JsonValue]:
        return {
            "project_id": self.project_id,
            "roots": list(self.roots),
            "sub_runs": list(self.sub_runs),
            "missing": list(self.missing),
            "batches": list(self.batches),
            "records": dict(self.records),
            "results": list(self.results),
            "kept": {kind: list(ids) for kind, ids in self.kept.items()},
        }

    @property
    def digest(self) -> str:
        return jcs_digest(self.as_json())


@dataclass(frozen=True, slots=True, kw_only=True)
class ErasureReport:
    digest: str
    runs: int
    results: int
    batches: int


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
        return ErasureInventory(
            project_id=str(project_id),
            roots=tuple(str(root) for root in held),
            sub_runs=tuple(str(run) for run in sub_runs),
            missing=tuple(str(root) for root in roots if root not in held),
            batches=tuple(str(batch) for batch in batches),
            records=await records.counts(runs, batches),
            results=results.results,
            kept=await self._kept(project_id, runs, batches, results),
        )

    async def erase(
        self,
        project_id: ProjectId,
        roots: Sequence[ThreadId],
        *,
        confirmed: str,
        actor: UserId,
        backup: str,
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
        backup: str,
    ) -> ErasureOperation:
        """The operation with the confirmed IDs frozen, before anything changes."""
        inventory = await self.inventory(project_id, roots)
        if inventory.digest != confirmed:
            raise DmwError(
                ErrorCode.CONTENT_VERSION_CONFLICT,
                "What these Runs hold changed since the list was confirmed; nothing was erased.",
                details={"confirmed": confirmed, "now": inventory.digest},
            )
        if not inventory.erasable:
            raise DmwError(
                ErrorCode.ILLEGAL_STATE_TRANSITION,
                "Something keeps these Runs; nothing was erased.",
                details={"digest": inventory.digest},
            )
        runs = [ThreadId.parse(run) for run in (*inventory.sub_runs, *inventory.roots)]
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
            )
        )

    async def _fence(self, operation: ErasureOperation, actor: UserId) -> ErasureOperation:
        """Close every Run, so no turn, message or step writes to it any more; then read what
        keeps them once more and compare the selection with the frozen one. Nothing is
        erased here."""
        for run in operation.runs:
            loaded = await self._context.runner.load(run)
            if loaded.view.state is ThreadState.CLOSED:
                continue
            if loaded.view.open_turn is not None:
                return await self._refuse(operation, {"running": (str(run),)})
            try:
                await self._hosting.close(
                    run,
                    actor,
                    actor_administers_project=True,
                    expected_last_entry=loaded.view.last_number,
                )
            except DmwError as error:
                if error.code not in {ErrorCode.THREAD_LOG_CONFLICT, ErrorCode.THREAD_BUSY}:
                    raise
                return await self._refuse(operation, {"written since the list": (str(run),)})
            operation = await self._records.closed(operation, run)
        batches, sub_runs = await self._records.started_by(operation.roots)
        results = await self._results.results_of_runs(operation.project_id, operation.runs)
        kept = await self._kept(operation.project_id, operation.runs, operation.batches, results)
        if set(sub_runs) != set(operation.sub_runs) or set(batches) != set(operation.batches):
            kept["Runs or batches started since the list"] = tuple(
                sorted(
                    {str(r) for r in sub_runs} ^ {str(r) for r in operation.sub_runs}
                    | {str(b) for b in batches} ^ {str(b) for b in operation.batches}
                )
            )
        if set(results.results) != set(operation.results):
            kept["results recorded since the list"] = tuple(
                sorted(set(results.results) ^ set(operation.results))
            )
        if kept:
            return await self._refuse(operation, kept)
        return await self._records.move(operation, ErasureState.ERASING_RESULTS)

    async def _erase_results(self, operation: ErasureOperation) -> ErasureOperation:
        try:
            await self._results.erase(operation.project_id, operation.results)
        except DmwError as error:  # a release or lineage result made since: none erased
            if error.code is not ErrorCode.ILLEGAL_STATE_TRANSITION:
                raise
            details = error.details or {}
            return await self._refuse(
                operation,
                {
                    kind: tuple(str(value) for value in values)
                    for kind in ("releases", "built_on")
                    if isinstance(values := details.get(kind), list) and values
                },
            )
        return await self._records.move(operation, ErasureState.REMOVING_RUNS)

    async def _remove_runs(self, operation: ErasureOperation, actor: UserId) -> ErasureOperation:
        for run in operation.runs:
            kept = await self._removal.remove_unless_kept(
                run,
                actor,
                kept_by=lambda: self._kept_by_people(operation),
                keeps=bool,
            )
            if kept is not None:  # `None` alone means removed; `{}` is a close that conflicted
                raise DmwError(
                    ErrorCode.ILLEGAL_STATE_TRANSITION,
                    "A Run was built on after the last check; its results are gone, the Run "
                    "stays. Settle what keeps it, then call again to finish.",
                    details={"thread_id": str(run), "kept": {k: list(v) for k, v in kept.items()}},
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
    ) -> Kept:
        kept = await self._kept_by_people_of(project_id, runs, batches)
        running = [str(run) for run in runs if await self._running(run)]
        if running:
            kept["running"] = tuple(running)
        if results.released:
            kept["releases"] = results.released
        if results.built_on:
            kept["results of other Runs in their lineages"] = results.built_on
        return kept

    async def _kept_by_people(self, operation: ErasureOperation) -> Kept:
        return await self._kept_by_people_of(
            operation.project_id, operation.runs, operation.batches
        )

    async def _kept_by_people_of(
        self, project_id: ProjectId, runs: Sequence[ThreadId], batches: Sequence[BatchId]
    ) -> Kept:
        """What people or agents built on the Runs from outside them: what keeps a Run at
        its removal, too."""
        kept: Kept = {
            kind: tuple(ids) for kind, ids in (await self._records.built_on(runs, batches)).items()
        }
        if discussed := await self._discussed(project_id, runs):
            kept["comments and issues"] = discussed
        change_sets = await self._context.content.review_subjects.change_sets_of_runs(runs)
        if change_sets:
            kept["change sets"] = tuple(
                f"{found.change_set_id} ({found.via}, {found.state})" for found in change_sets
            )
        return kept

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
    return DmwError(
        ErrorCode.ILLEGAL_STATE_TRANSITION,
        "Something keeps these Runs; nothing was erased. The Runs this erasure closed stay "
        "closed: reopen those that should go on.",
        details={
            "digest": operation.digest,
            "kept": {kind: list(ids) for kind, ids in operation.kept.items()},
            "closed": [str(run) for run in operation.closed],
        },
    )
