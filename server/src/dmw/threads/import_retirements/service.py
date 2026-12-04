"""Retiring the imported example Runs a seed no longer ships (Thread import, decision 4A).

A seed names the recordings it retired (`seed.json` `retired_runs`); its loader hands them
over at the next load, through the project's API, as whoever runs the project. The project's
Runs imported from them, found by their import record's provenance, equal in all three
fields, are removed with the records that are only their own. One that people or agents built
on is kept with all it has, and counted: what module C's one answer finds (`RunRemoval.built_on`:
a fork, a memory, a reference from another Thread or a batch, a comment or issue on one of its
entries), and, as this retirement's own policy, an entry the import did not write, a pin, a live
session or knowledge data recorded from one of its entries (module D).

It runs while the server serves; module C's one removal of Runs (`run_removal`) closes each
Run, checks it again under the Run's own lock and removes it there. Forks, comments and issues,
memory keeps, other Threads' references and knowledge data do not take that lock: one that
read the Run before its removal and writes after the last check, within milliseconds, is not
seen (the window the orchestrator put to Johannes on 2 Nov).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.structured_logging import log_fields

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.kernel.ids import ProjectId, ThreadId, UserId
    from dmw.kernel.refs import ThreadEntryRef
    from dmw.threads.import_retirements.persistence.records import ImportedRunRecords
    from dmw.threads.ports import ResultDecisions
    from dmw.threads.run_removal.service import RunRemoval
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.thread_actions.imports import RecordingProvenance

_logger: Final = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True, kw_only=True)
class AddedOnTop:
    """What people or agents added on top of one imported Run, in every module."""

    forks: int
    added_entries: int
    memories: int
    pins: int
    references: int
    discussions: int
    """Comments and issues on its entries (module B)."""
    knowledge_data: int
    """Its entries recorded as knowledge data (module D)."""

    @property
    def any(self) -> bool:
        return any(
            (
                self.forks,
                self.added_entries,
                self.memories,
                self.pins,
                self.references,
                self.discussions,
                self.knowledge_data,
            )
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class RetirementReport:
    retired: int
    """Runs nobody built on: removed."""
    kept: int
    """Runs people or agents built on: kept with everything they hold."""
    built_on: AddedOnTop
    """Of the kept Runs, what was added on top, summed."""


@final
class ImportRetirements:
    __slots__ = ("_context", "_knowledge", "_records", "_removal")

    def __init__(
        self,
        context: ServiceContext,
        *,
        records: ImportedRunRecords,
        removal: RunRemoval,
        knowledge: ResultDecisions,
    ) -> None:
        self._context = context
        self._records = records
        self._removal = removal
        self._knowledge = knowledge

    async def retire(
        self,
        project_id: ProjectId,
        recordings: Sequence[RecordingProvenance],
        *,
        actor: UserId,
    ) -> RetirementReport:
        """Retire the project's Runs imported from `recordings`; `actor` runs the project.
        Running it again changes nothing but what was added meanwhile."""
        retired = 0
        kept: list[AddedOnTop] = []
        for thread_id in await self._records.imported_from(project_id, recordings):
            on_top = await self._retired(thread_id, project_id, actor)
            if on_top is None:
                retired += 1
            else:
                kept.append(on_top)
        report = RetirementReport(retired=retired, kept=len(kept), built_on=_summed(kept))
        _log(project_id, report)
        return report

    async def _retired(
        self, thread_id: ThreadId, project_id: ProjectId, actor: UserId
    ) -> AddedOnTop | None:
        """`None` once the Run is removed; what keeps it otherwise."""
        return await self._removal.remove_unless_kept(
            thread_id,
            actor,
            kept_by=lambda: self._added_on_top(thread_id, project_id),
            keeps=lambda on_top: on_top.any,
        )

    async def _added_on_top(self, thread_id: ThreadId, project_id: ProjectId) -> AddedOnTop:
        # This order is deliberate. What other writers can add while the check reads is read
        # last: the discussions after the stored counts, knowledge data after the discussions
        # (Sol r1 P2).
        stored = await self._records.added_on_top(thread_id)
        built = await self._removal.built_on(project_id, [thread_id])
        return AddedOnTop(
            forks=len(built.forks),
            added_entries=stored.added_entries,
            memories=len(built.memories),
            pins=stored.pins,
            references=len(built.named_elsewhere) + stored.live_records,
            discussions=len(built.comments),
            knowledge_data=sum([await self._is_data(entry) for entry in built.entries]),
        )

    async def _is_data(self, entry: ThreadEntryRef) -> bool:
        try:
            await self._knowledge.view(entry)
        except DmwError as error:
            if error.code is not ErrorCode.RESOURCE_NOT_FOUND:
                raise
            return False
        return True


def _summed(kept: Sequence[AddedOnTop]) -> AddedOnTop:
    return AddedOnTop(
        forks=sum(on_top.forks for on_top in kept),
        added_entries=sum(on_top.added_entries for on_top in kept),
        memories=sum(on_top.memories for on_top in kept),
        pins=sum(on_top.pins for on_top in kept),
        references=sum(on_top.references for on_top in kept),
        discussions=sum(on_top.discussions for on_top in kept),
        knowledge_data=sum(on_top.knowledge_data for on_top in kept),
    )


def _log(project_id: ProjectId, report: RetirementReport) -> None:
    built_on = report.built_on
    _logger.info(
        "Imported Runs retired",
        extra=log_fields(
            project=str(project_id),
            retired=report.retired,
            kept=report.kept,
            forks=built_on.forks,
            added_entries=built_on.added_entries,
            memories=built_on.memories,
            pins=built_on.pins,
            references=built_on.references,
            discussions=built_on.discussions,
            knowledge_data=built_on.knowledge_data,
        ),
    )
