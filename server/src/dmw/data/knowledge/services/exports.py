"""Pushing a dataset version to a configured target, recorded with its state (K-7)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, final

from dmw.data.knowledge.domain.exports import (
    ExportEvent,
    ExportProblem,
    ExportRecord,
    ExportState,
)
from dmw.data.knowledge.domain.values import DatasetId, ExportId
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.rdf import Iri

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

    from dmw.data.knowledge.domain.datasets import DatasetVersion
    from dmw.data.knowledge.domain.exports import GraphReceipt
    from dmw.data.knowledge.exporters.ports import DatasetExporter, ExportPackage
    from dmw.data.knowledge.services.context import KnowledgeContext
    from dmw.data.knowledge.services.datasets import Datasets
    from dmw.kernel.ids import UserId

TARGET_RESOURCE_KIND: Final = "export_target"


@final
class Exports:
    __slots__ = ("_context", "_datasets", "_exporters", "_started")

    def __init__(
        self,
        context: KnowledgeContext,
        datasets: Datasets,
        exporters: Mapping[str, DatasetExporter],
    ) -> None:
        self._context = context
        self._datasets = datasets
        self._exporters = exporters
        self._started = context.now()
        """When this server's module D started: an export requested since is its own."""

    async def push(
        self,
        version: DatasetVersion,
        *,
        target_id: str,
        actor: UserId,
        captured: frozenset[str] = frozenset(),
        package: ExportPackage | None = None,
    ) -> ExportRecord:
        """Export the version to the target and return the record: `succeeded` with a
        receipt per graph, or `failed` with the problem. Exporting again overwrites the
        same graphs there (PUT), so a failed export can simply be repeated.

        The export guard (K-7): a graph the last successful export to this target wrote and
        that the target holds differently now was changed there. The push is refused as
        `export_target_changed`, with nothing written, until the change is captured
        (`captured` names such graphs, as the backward direction K-8 will once it has
        recorded the change).

        A version without a passing check report (D4: one made before the release checks,
        or without module B) is refused as `dataset_version_unchecked`, with nothing
        written: what DMW publishes to a target was checked as a whole. Downloading the
        package stays possible: it reads an immutable version."""
        if not version.checks_passed:
            raise unchecked(version)
        exporter = self._exporters.get(target_id)
        if exporter is None:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "No export target has this ID.",
                details={"resource_kind": TARGET_RESOURCE_KIND, "target_id": target_id},
            )
        if package is None:
            package = await self._datasets.export_package(version)
        await self._guard(version, exporter, package.graphs, captured)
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
            receipts = await exporter.export(package)
        except DmwError as error:
            return await self._finish(running, ExportEvent.FAIL, (), problem=error)
        return await self._finish(running, ExportEvent.SUCCEED, receipts, problem=None)

    async def _guard(
        self,
        version: DatasetVersion,
        exporter: DatasetExporter,
        graphs: Mapping[Iri, object],
        captured: frozenset[str],
    ) -> None:
        release = version.release
        previous = next(
            (
                record
                for record in await self._context.records.exports.succeeded_of_dataset(
                    DatasetId.parse(release.dataset_id)
                )
                if record.target_id == exporter.target_id
            ),
            None,
        )
        if previous is None:
            return
        wrote = {
            receipt.graph: receipt.read_back
            for receipt in previous.graphs
            if receipt.read_back is not None and Iri(receipt.graph) in graphs
        }
        if not wrote:
            return
        held = await exporter.read_back([Iri(graph) for graph in sorted(wrote)])
        changed = sorted(
            graph
            for graph, digest in wrote.items()
            if held.get(graph) != digest and graph not in captured
        )
        if changed:
            listed: list[JsonValue] = list(changed[:50])
            raise DmwError(
                ErrorCode.EXPORT_TARGET_CHANGED,
                f"The export target '{exporter.target_id}' holds {len(changed)} graph(s) "
                "differently from what DMW last wrote. Capture the change before exporting, "
                "or it would be overwritten.",
                details={"target_id": exporter.target_id, "graphs": listed},
            )

    async def list_of(self, version: DatasetVersion) -> list[ExportRecord]:
        release = version.release
        return await self._context.records.exports.list_of(
            DatasetId.parse(release.dataset_id), release.number
        )

    async def recover(self) -> None:
        """At startup: an export left running or requested by a stopped server failed,
        and the target may hold some of its graphs (`export_interrupted`). The server runs
        this in the background while it already serves requests, so an export requested
        since this server started is its own, still running, and left to finish."""
        records = self._context.records.exports
        interrupted = DmwError(
            ErrorCode.EXPORT_INTERRUPTED,
            "The server stopped during this export; the target may hold some of its graphs. "
            "Export the version again to overwrite them.",
        )
        for state in (ExportState.REQUESTED, ExportState.RUNNING):
            for record in await records.list_in_state(state):
                if record.requested_at < self._started:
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
                "problem": ExportProblem.of(problem) if problem is not None else None,
            }
        )
        return await self._context.records.exports.transition(record, event, finished)


def unchecked(version: DatasetVersion) -> DmwError:
    """What DMW publishes was checked as a whole (D4); a version without a passing report
    is refused, with nothing written."""
    release = version.release
    return DmwError(
        ErrorCode.DATASET_VERSION_UNCHECKED,
        f"Dataset version {release.number} was not checked as a whole, so it cannot "
        "be exported; create a new version of the same results to check them.",
        details={"dataset_id": release.dataset_id, "version": release.number},
    )
