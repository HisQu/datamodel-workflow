"""Erasing Runs with everything they produced, on a list a person confirmed (F158 part 3,
Johannes, 3 Nov: "remove the failed example of 3/1482 from existance and that that workflow run
ever ran"; 11:44: "Yes go ahead on removing the 3/1482 run").

The caller names root Runs of one project. Their sub-Runs are those the batches their steps
started ran (`run_plan_units`), down to the last; a fork is not one, it is built on them.

`inventory` reads, and changes nothing: the Runs, their batches, how many records of each kind
go with them, their knowledge data (module D), and what keeps them, by kind and ID, never
content: a fork, a memory kept from them, another Thread, batch or item naming them, a comment
or issue on their entries, a change set they proposed or reviewed (module B), a release that
holds one of their results, or a result of another Run in their lineages (module D). Its digest
is what a person confirms.

`erase` takes that digest. It reads the inventory again and erases nothing if the digest
differs or anything keeps the Runs. Otherwise module D erases exactly the listed results, with
their graphs; then each Run goes through module C's one removal of Runs (`RunRemoval`), sub-Runs
first: closed on the last entry it read, checked again under its lock, removed with the records
only it has; then its live hosting records, the batches with their items and chunks, and the
tool uploads of its turns. One audit record stays: who, when, the digest, the counts and the
backup the caller names; no content. A call cut short is finished by the same call.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, final

from dmw.content.public.reviews import DiscussionSubject, SubjectKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ThreadId, TurnId
from dmw.kernel.json_forms.rfc8785 import jcs_digest
from dmw.kernel.refs import ThreadEntryRef

if TYPE_CHECKING:
    from collections.abc import Sequence

    from pydantic import JsonValue

    from dmw.kernel.ids import ProjectId, UserId
    from dmw.threads.ports import RunResultErasure
    from dmw.threads.run_erasure.persistence.records import ErasureRecords
    from dmw.threads.run_removal.service import RunRemoval
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.tool_turns.tool_uploads import ToolUploads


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
    kept: dict[str, tuple[str, ...]] = field(default_factory=dict)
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
    __slots__ = ("_context", "_records", "_removal", "_results", "_uploads")

    def __init__(
        self,
        context: ServiceContext,
        *,
        records: ErasureRecords,
        removal: RunRemoval,
        results: RunResultErasure,
        uploads: ToolUploads,
    ) -> None:
        self._context = context
        self._records = records
        self._removal = removal
        self._results = results
        self._uploads = uploads

    async def inventory(self, project_id: ProjectId, roots: Sequence[ThreadId]) -> ErasureInventory:
        records = self._records
        held = await records.in_project(project_id, roots)
        batches, sub_runs = await records.started_by(held)
        runs = [*held, *sub_runs]
        results = await self._results.results_of_runs(project_id, runs)
        kept = {kind: tuple(ids) for kind, ids in (await records.built_on(runs, batches)).items()}
        if discussed := await self._discussed(project_id, runs):
            kept["comments and issues"] = discussed
        change_sets = await self._context.content.review_subjects.change_sets_of_runs(runs)
        if change_sets:
            kept["change sets"] = tuple(
                f"{found.change_set_id} ({found.via}, {found.state})" for found in change_sets
            )
        if results.released:
            kept["releases"] = results.released
        if results.built_on:
            kept["results of other Runs in their lineages"] = results.built_on
        return ErasureInventory(
            project_id=str(project_id),
            roots=tuple(str(root) for root in held),
            sub_runs=tuple(str(run) for run in sub_runs),
            missing=tuple(str(root) for root in roots if root not in held),
            batches=tuple(str(batch) for batch in batches),
            records=await records.counts(runs, batches),
            results=results.results,
            kept=kept,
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
        """Erase the Runs as the confirmed inventory lists them; `actor` runs the project."""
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
        held = await self._records.in_project(project_id, roots)
        batches, sub_runs = await self._records.started_by(held)
        runs = [*sub_runs, *held]
        turns = await self._records.turn_ids(runs)
        erased_results = await self._results.erase(project_id, inventory.results)
        for run in runs:
            kept = await self._removal.remove_unless_kept(
                run,
                actor,
                kept_by=lambda: self._records.built_on(runs, batches),
                keeps=bool,
            )
            if kept:
                raise DmwError(
                    ErrorCode.ILLEGAL_STATE_TRANSITION,
                    "A Run was built on while it was being erased; the rest stays.",
                    details={"thread_id": str(run)},
                )
            await self._records.remove_live_records(run)
        await self._records.remove_batches(batches)
        for turn in turns:
            await self._uploads.discard(TurnId.parse(turn))
        await self._records.record_erasure(
            {
                "project_id": str(project_id),
                "by": str(actor),
                "at": self._context.now(),
                "digest": inventory.digest,
                "backup": backup,
                "roots": list(inventory.roots),
                "counts": {
                    "runs": len(runs),
                    "results": erased_results,
                    "batches": len(batches),
                    **inventory.records,
                },
            }
        )
        return ErasureReport(
            digest=inventory.digest, runs=len(runs), results=erased_results, batches=len(batches)
        )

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
