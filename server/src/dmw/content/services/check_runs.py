"""Run the checks of a whole model version at one commit of a change set (D-13), and store
the report as a check run for that commit.

A change set that touches a process item, or a shapes item or question that might check the
process graph, also gets the second request on the process graph (process-governance.md
PG-3) if the project or a library it pins has any process checks: a library's shapes and
questions check every project that pins it (PG-5). Its report joins the same check run.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.content.model.project_items import CheckRun, CheckRunId
from dmw.content.process.graph.item_triples import PROCESS_ITEM_KINDS
from dmw.content.process.graph.process_graph import change_context
from dmw.content.project.check_requests import (
    check_request_for,
    process_check_request,
    process_checks_for,
)
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.project.project_repository import list_item_files
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process_graphs import module_curators, process_graph_at
from dmw.content.services.project_libraries import library_closure
from dmw.kernel.refs import CollectionVersionRef, VersionRef

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.project.item_kinds import ItemLocation
    from dmw.content.services.context import ContentContext
    from dmw.kernel.checks import CheckRequest
    from dmw.kernel.ids import ChangeSetId, CollectionId, ProjectId
    from dmw.kernel.refs import GitObjectId

PROCESS_CHECK_TRIGGERS: Final = PROCESS_ITEM_KINDS | {
    ProjectItemKind.SHAPES,
    ProjectItemKind.COMPETENCY_QUESTION,
}
"""Touching one of these kinds runs the process checks."""


@dataclass(frozen=True, slots=True)
class ProcessCheckScope:
    """What the process checks of a change set's head need: its project and the items it
    touches."""

    project_id: ProjectId
    touched: Sequence[ItemLocation]


async def run_checks_at(
    context: ContentContext,
    *,
    change_set_id: ChangeSetId,
    collection_id: CollectionId,
    commit: GitObjectId,
    process: ProcessCheckScope | None,
) -> CheckRun:
    """`process` is `None` where only the model's checks matter (a base the conflict check
    compares with)."""
    version = CollectionVersionRef(collection_id=collection_id, commit=commit)
    wants_process_checks = process is not None and any(
        item.kind in PROCESS_CHECK_TRIGGERS for item in process.touched
    )
    curators = (
        await module_curators(context, version, process.project_id)
        if process is not None and wants_process_checks
        else {}
    )

    def build_requests() -> tuple[CheckRequest, CheckRequest | None]:
        store = context.open_store(collection_id)
        model_request = check_request_for(store, commit)
        if process is None or not wants_process_checks:
            return model_request, None
        checks = process_checks_for(store, commit)
        for library in library_closure(context, version):
            library_store = context.open_store(library.version.collection_id)
            checks = checks + process_checks_for(library_store, library.version.commit)
        if not checks:
            return model_request, None
        touched_ids = {item.item_id for item in process.touched}
        touched_versions = [
            VersionRef(item_id=item_file.location.item_id, version=item_file.file.blob)
            for item_file in list_item_files(store, commit)
            if item_file.location.item_id in touched_ids
        ]
        graph = process_graph_at(context, version, process.project_id, curators)
        context_graph = change_context(touched_versions, version, context.instance_iris)
        return model_request, process_check_request(checks, graph, context_graph)

    model_request, process_request = await in_worker_thread(build_requests)
    report = await context.check_engine.run_checks(model_request)
    process_report = (
        await context.check_engine.run_checks(process_request)
        if process_request is not None
        else None
    )
    run = CheckRun(
        check_run_id=CheckRunId.generate(),
        change_set_id=change_set_id,
        version=version,
        ran_at=context.now(),
        report=report,
        process_report=process_report,
    )
    await context.records.check_runs.insert(run)
    return run
