"""Run the checks of a whole model version at one commit of a change set (D-13), and store
the report as a check run for that commit."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.model.project_items import CheckRun, CheckRunId
from dmw.content.project.check_requests import check_request_for
from dmw.content.services.context import in_worker_thread
from dmw.kernel.refs import CollectionVersionRef

if TYPE_CHECKING:
    from dmw.content.services.context import ContentContext
    from dmw.kernel.ids import ChangeSetId, CollectionId
    from dmw.kernel.refs import GitObjectId


async def run_checks_at(
    context: ContentContext,
    *,
    change_set_id: ChangeSetId,
    collection_id: CollectionId,
    commit: GitObjectId,
) -> CheckRun:
    request = await in_worker_thread(
        lambda: check_request_for(context.open_store(collection_id), commit)
    )
    report = await context.check_engine.run_checks(request)
    run = CheckRun(
        check_run_id=CheckRunId.generate(),
        change_set_id=change_set_id,
        version=CollectionVersionRef(collection_id=collection_id, commit=commit),
        ran_at=context.now(),
        report=report,
    )
    await context.records.check_runs.insert(run)
    return run
