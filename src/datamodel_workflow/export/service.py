"""Export only exact internally accepted releases, independently of acceptance.

Current source authorization is checked by the accepted-record loader on every
download and retry. A failed store write never rolls back internal acceptance.
Live promotion requires a native atomic capability enforcing a checked target
revision. Ordinary Graph Store PUT destinations cannot provide that capability.
"""

from datamodel_workflow.core.execution import BoundedExecutor

import asyncio
from collections.abc import Awaitable, Callable
from typing import Protocol, cast
from pydantic import TypeAdapter


from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from ..extraction.release import AcceptedExtraction, AcceptedExtractionRef
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.datamodel.validation.models import (
    CQResult,
    CompetencyQuestion,
    ValidationPolicy,
    DatasetCheckReport,
)
from .cq_results import cq_result_facts
from .models import (
    ExportCommand,
    ExportGraph,
    ExportPackage,
    ExportProgress,
    PromotionReceipt,
)
from .promotion import (
    NativePromotionPort,
    promotion_identity,
    check_promotion,
    checked_export_record,
    promotion_request,
    verify_promotion,
)
from .projection import accepted_export_package, export_questions


class ExportOperationJournal(Protocol):
    """Record resumable export progress under the caller's owner/project scope."""

    async def prepare(
        self,
        command: ExportCommand,
        package: ExportPackage,
        *,
        destination_sha256: str,
    ) -> ExportProgress: ...

    async def command(self, operation_id: str, scope: ThreadScope) -> ExportCommand: ...

    async def progress(
        self, operation_id: str, scope: ThreadScope
    ) -> ExportProgress: ...

    async def graph_completed(
        self, operation_id: str, scope: ThreadScope, graph_iri: str
    ) -> None: ...

    async def record_cqs(
        self,
        operation_id: str,
        scope: ThreadScope,
        results: tuple[dict[str, object], ...],
    ) -> None: ...

    async def complete(
        self,
        operation_id: str,
        scope: ThreadScope,
        *,
        graph_count: int,
        cq_results: tuple[dict[str, object], ...],
    ) -> ExportProgress: ...

    async def record_promotion(
        self,
        operation_id: str,
        scope: ThreadScope,
        receipt: PromotionReceipt,
        report_json: str,
    ) -> None: ...


class AcceptedLoader(Protocol):
    async def __call__(
        self,
        scope: ThreadScope,
        reference: AcceptedExtractionRef,
    ) -> AcceptedExtraction: ...


class ExportDestination(Protocol):
    @property
    def configuration_sha256(self) -> str: ...

    def close(self) -> None: ...

    async def replace(self, graph: ExportGraph) -> None: ...

    async def check_cq(
        self,
        cq: CompetencyQuestion,
        graph_iri: str,
        policy: ValidationPolicy,
    ) -> CQResult: ...


DestinationResolver = Callable[[str, ThreadScope], ExportDestination]


class ExportService:
    def __init__(
        self,
        repository: ExportOperationJournal,
        *,
        load_accepted: AcceptedLoader,
        destination: DestinationResolver,
        bounded_executor: BoundedExecutor,
        authorize_write: Callable[[ThreadScope], Awaitable[None]] | None = None,
    ) -> None:
        self.bounded_executor = bounded_executor
        self.repository = repository
        self.load_accepted = load_accepted
        self.destination = destination
        self.authorize_write = authorize_write

    async def _require_write(self, scope: ThreadScope) -> None:
        if self.authorize_write is not None:
            await self.authorize_write(scope)

    async def _accepted(
        self,
        scope: ThreadScope,
        reference: AcceptedExtractionRef,
    ) -> AcceptedExtraction:
        accepted = await self.load_accepted(scope, reference)
        if (
            (
                accepted.release.project_id,
                accepted.release.owner_id,
                accepted.release.branch,
            )
            != (scope.project_id, scope.owner_id, reference.branch)
            or accepted.source != reference.source
            or accepted.accepted_revision != reference.accepted_revision
            or accepted.release.release_sha256 != reference.release_sha256
        ):
            raise IntegrityViolation(
                "accepted export loader returned a different frozen selection"
            )
        return accepted

    async def download(
        self,
        scope: ThreadScope,
        reference: AcceptedExtractionRef,
        *,
        subject_iri: str | None = None,
    ) -> ExportPackage:
        return await self._package(await self._accepted(scope, reference), subject_iri)

    async def _package(
        self, accepted: AcceptedExtraction, subject_iri: str | None = None
    ) -> ExportPackage:
        return await asyncio.to_thread(
            self.bounded_executor,
            accepted_export_package,
            (accepted, subject_iri),
            seconds=accepted.validation_contract.policy.max_seconds,
            label="accepted export serialization",
        )

    async def export(self, command: ExportCommand) -> ExportProgress:
        await self._require_write(command)
        # Resolve configured server destination; request bodies contain no URLs,
        # credentials, graph names, or claim that pre-GET followed by PUT is CAS.
        sink = self.destination(command.destination_id, command)
        try:
            return await self._export_to(command, sink)
        finally:
            sink.close()

    async def _export_to(
        self, command: ExportCommand, sink: ExportDestination
    ) -> ExportProgress:
        if command.mode == "live_promotion":
            return await self._promote(command, sink)
        accepted = await self._accepted(command, command.selection)
        questions = export_questions(accepted)
        package = await self._package(accepted)
        progress = await self.repository.prepare(
            command, package, destination_sha256=sink.configuration_sha256
        )
        if progress.state == "complete":
            return progress
        for graph in package.graphs:
            if graph.descriptor.graph_iri in progress.completed_graphs:
                continue
            await self._require_write(command)
            await sink.replace(graph)
            await self.repository.graph_completed(
                command.operation_id, command, graph.descriptor.graph_iri
            )
        view = next(
            graph.descriptor.graph_iri
            for graph in package.graphs
            if graph.descriptor.role == "cq-view"
        )
        results = tuple(
            [
                await self._check_cq(command, sink, cq, view, accepted)
                for cq in questions
            ]
        )
        result_facts = tuple(cq_result_facts(result) for result in results)
        await self.repository.record_cqs(command.operation_id, command, result_facts)
        if any(
            result.execution.status != "passed" or result.comparison.status != "passed"
            for result in results
        ):
            raise InvalidRequest(
                "exported dataset questions did not match reviewed outcomes",
                code="export.cq.reviewed_outcome_mismatch",
            )
        return await self.repository.complete(
            command.operation_id,
            command,
            graph_count=len(package.graphs),
            cq_results=result_facts,
        )

    async def _promote(
        self, command: ExportCommand, sink: ExportDestination
    ) -> ExportProgress:
        port = cast(NativePromotionPort | None, getattr(sink, "promotion", None))
        if port is None:
            raise InvalidRequest(
                "Destination has no native conditional promotion capability",
                code="export.mode.live_promotion_unavailable",
            )
        accepted = await self._accepted(command, command.selection)
        original = await self._package(accepted)
        identity = promotion_identity(
            command, original, sink.configuration_sha256, port
        )
        snapshot = await port.prepare(identity)
        checked = await asyncio.to_thread(
            check_promotion, accepted, identity, snapshot, self.bounded_executor
        )
        package = await self._package(checked_export_record(accepted, checked))
        request = promotion_request(identity, snapshot.snapshot, checked, package)
        progress = await self.repository.prepare(
            command, package, destination_sha256=sink.configuration_sha256
        )
        if progress.state == "complete":
            return progress
        await self._require_write(command)
        await self._accepted(command, command.selection)
        reply = await port.promote(request)
        verify_promotion(request, reply)
        await self.repository.record_promotion(
            command.operation_id,
            command,
            reply,
            TypeAdapter(DatasetCheckReport).dump_json(checked.report).decode(),
        )
        for graph in package.graphs:
            await self.repository.graph_completed(
                command.operation_id, command, graph.descriptor.graph_iri
            )
        return await self.repository.complete(
            command.operation_id,
            command,
            graph_count=len(package.graphs),
            cq_results=tuple(cq_result_facts(cq) for cq in checked.report.cqs),
        )

    async def _check_cq(
        self,
        scope: ThreadScope,
        sink: ExportDestination,
        cq: CompetencyQuestion,
        graph_iri: str,
        accepted: AcceptedExtraction,
    ) -> CQResult:
        await self._require_write(scope)
        return await sink.check_cq(cq, graph_iri, accepted.validation_contract.policy)

    async def retry(self, operation_id: str, scope: ThreadScope) -> ExportProgress:
        return await self.export(await self.repository.command(operation_id, scope))
