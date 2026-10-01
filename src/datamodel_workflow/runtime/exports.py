"""Server composition of accepted authority, current grants and export sinks."""

from datamodel_workflow.runtime.bounded_execution import run_bounded

from collections.abc import Callable, Mapping
from typing import Any

from ..application_settings import load_export_bearer_token
from datamodel_workflow.core.errors import ResourceNotFound
from ..export.config import ExportConfig
from ..export.errors import ExportWriteDenied
from ..export.graph_store import GraphStoreDestination
from ..export.repository import ExportRepository
from ..export.service import ExportService
from ..extraction.release import AcceptedExtraction, AcceptedExtractionRef
from datamodel_workflow.core.scopes import ThreadScope
from ..threads.prepared import CheckFrozenSources
from ..threads.acceptance.service import AcceptanceService


def export_service(
    database: Any,
    *,
    project_id: str,
    config: Callable[[], ExportConfig],
    check_sources: CheckFrozenSources,
    environ: Mapping[str, str] | None = None,
) -> ExportService:
    """Only explicit configured token references are resolved at the I/O boundary."""

    async def load_accepted(
        scope: ThreadScope, reference: AcceptedExtractionRef
    ) -> AcceptedExtraction:
        from ..threads.acceptance.extraction import load_accepted_extraction

        return await load_accepted_extraction(
            AcceptanceService(
                database, check_sources=check_sources, bounded_executor=run_bounded
            ),
            scope,
            reference,
        )

    def destination(destination_id: str, scope: ThreadScope) -> GraphStoreDestination:
        target = next(
            (
                target
                for target in config().destinations
                if target.destination_id == destination_id
            ),
            None,
        )
        if target is None:
            raise ResourceNotFound("configured export destination not found")
        if scope.project_id != project_id or scope.owner_id not in target.writer_ids:
            raise ExportWriteDenied("export destination write access denied")
        headers = {}
        if target.bearer_token_env is not None:
            token = load_export_bearer_token(target, environ=environ)
            if token is None:
                raise ExportWriteDenied("export destination credentials unavailable")
            headers["Authorization"] = "Bearer " + token.get_secret_value()
        return GraphStoreDestination(
            target.transport, headers=headers, bounded_executor=run_bounded
        )

    return ExportService(
        ExportRepository(database),
        load_accepted=load_accepted,
        destination=destination,
        bounded_executor=run_bounded,
    )
