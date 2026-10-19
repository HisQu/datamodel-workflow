"""Pushing a dataset version to a configured target, recorded with its state (K-7)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, final

from dmw.data.knowledge.model.exports import (
    ExportEvent,
    ExportProblem,
    ExportRecord,
    ExportState,
)
from dmw.data.knowledge.model.values import DatasetId, ExportId
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.data.knowledge.exporters.ports import DatasetExporter
    from dmw.data.knowledge.model.datasets import DatasetVersion
    from dmw.data.knowledge.model.exports import GraphReceipt
    from dmw.data.knowledge.services.context import KnowledgeContext
    from dmw.data.knowledge.services.datasets import Datasets
    from dmw.kernel.ids import UserId

TARGET_RESOURCE_KIND: Final = "export_target"


@final
class Exports:
    __slots__ = ("_context", "_datasets", "_exporters")

    def __init__(
        self,
        context: KnowledgeContext,
        datasets: Datasets,
        exporters: Mapping[str, DatasetExporter],
    ) -> None:
        self._context = context
        self._datasets = datasets
        self._exporters = exporters

    @property
    def targets(self) -> tuple[DatasetExporter, ...]:
        return tuple(self._exporters[target_id] for target_id in sorted(self._exporters))

    async def push(self, version: DatasetVersion, *, target_id: str, actor: UserId) -> ExportRecord:
        """Export the version to the target and return the record: `succeeded` with a
        receipt per graph, or `failed` with the problem. Exporting again overwrites the
        same graphs there (PUT), so a failed export can simply be repeated."""
        exporter = self._exporters.get(target_id)
        if exporter is None:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "No export target has this ID.",
                details={"resource_kind": TARGET_RESOURCE_KIND, "target_id": target_id},
            )
        records = self._context.records.exports
        release = version.release
        requested = ExportRecord(
            export_id=str(ExportId.generate()),
            dataset_id=release.dataset_id,
            version=release.number,
            project_id=release.project_id,
            target_id=target_id,
            target_kind=exporter.kind,
            state=ExportState.REQUESTED,
            requested_by=str(actor),
            requested_at=self._context.now(),
            finished_at=None,
            package_digest=version.package_digest,
            graphs=(),
            problem=None,
        )
        await records.insert(requested)
        running = await records.transition(
            requested,
            ExportEvent.START,
            requested.model_copy(update={"state": ExportState.RUNNING}),
        )
        try:
            receipts = await exporter.export(await self._datasets.export_package(version))
        except DmwError as error:
            return await self._finish(running, ExportEvent.FAIL, (), problem=error)
        return await self._finish(running, ExportEvent.SUCCEED, receipts, problem=None)

    async def list_of(self, version: DatasetVersion) -> list[ExportRecord]:
        release = version.release
        return await self._context.records.exports.list_of(
            DatasetId.parse(release.dataset_id), release.number
        )

    async def recover(self) -> None:
        """At startup: an export left running or requested by a stopped server failed,
        and the target may hold some of its graphs (`export_interrupted`)."""
        records = self._context.records.exports
        interrupted = DmwError(
            ErrorCode.EXPORT_INTERRUPTED,
            "The server stopped during this export; the target may hold some of its graphs. "
            "Export the version again to overwrite them.",
        )
        for state in (ExportState.REQUESTED, ExportState.RUNNING):
            for record in await records.list_in_state(state):
                await self._finish(record, ExportEvent.FAIL, (), problem=interrupted)

    async def _finish(
        self,
        record: ExportRecord,
        event: ExportEvent,
        receipts: tuple[GraphReceipt, ...],
        *,
        problem: DmwError | None,
    ) -> ExportRecord:
        state = ExportState.SUCCEEDED if event is ExportEvent.SUCCEED else ExportState.FAILED
        finished = record.model_copy(
            update={
                "state": state,
                "finished_at": self._context.now(),
                "graphs": receipts,
                "problem": (
                    ExportProblem(
                        code=problem.code.identifier,
                        detail=problem.message,
                        details=dict(problem.details),
                    )
                    if problem is not None
                    else None
                ),
            }
        )
        return await self._context.records.exports.transition(record, event, finished)
