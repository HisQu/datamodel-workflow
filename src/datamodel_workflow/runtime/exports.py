"""Server composition of accepted authority, current grants and export sinks."""

from datamodel_workflow.runtime.bounded_execution import run_bounded

from collections.abc import Awaitable, Callable, Mapping
from typing import Any

from datamodel_workflow.runtime.settings.deployment import load_bearer_token
from datamodel_workflow.core.errors import ResourceNotFound
from ..export.config import ExportConfig
from ..export.errors import ExportWriteDenied
from .graph_store import GraphStoreDestination
from .export_journal import ExportRepository
from ..export.service import ExportService
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.text_references import DocumentRef
from datamodel_workflow.steps.kinds.installed import REGISTRY
from .pipeline_results import PipelineResults
from .pipeline_release import PipelineRelease
from .pipeline_storage import PipelineStore


def export_service(
    database: Any,
    *,
    project_id: str,
    config: Callable[[], ExportConfig],
    check_sources: Callable[[ThreadScope, tuple[DocumentRef, ...]], Awaitable[None]],
    environ: Mapping[str, str] | None = None,
    authorize_write: Callable[[ThreadScope], Awaitable[None]] | None = None,
) -> ExportService:
    """Only explicit configured token references are resolved at the I/O boundary."""

    releases = PipelineRelease(
        database,
        PipelineResults(PipelineStore(database), REGISTRY, check_sources),
        run_bounded,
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
            token = load_bearer_token(target.bearer_token_env, environ=environ)
            if token is None:
                raise ExportWriteDenied("export destination credentials unavailable")
            headers["Authorization"] = "Bearer " + token.get_secret_value()
        return GraphStoreDestination(
            target.transport, headers=headers, bounded_executor=run_bounded
        )

    return ExportService(
        ExportRepository(database),
        load_accepted=releases.load_accepted,
        destination=destination,
        bounded_executor=run_bounded,
        authorize_write=authorize_write,
    )
