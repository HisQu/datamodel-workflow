"""Extraction drafts use the existing queue without gaining annotation authority."""

from __future__ import annotations

from datamodel_workflow.runtime.bounded_execution import run_bounded

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, create_autospec

import pytest
from gta.completion.errors import RateLimitedError

from datamodel_workflow.core.errors import ResourceNotFound
from datamodel_workflow.extraction.candidate import prepare_candidate
from datamodel_workflow.extraction.prepared import prepare_extraction
from datamodel_workflow.generation.context import (
    AnnotationDraft,
    CompletionSelection,
)
from datamodel_workflow.runtime.generation import WorkflowExecutor
from datamodel_workflow.threads.acceptance import (
    AcceptanceConflict,
    AcceptanceService,
)
from datamodel_workflow.threads.models import AcceptCommand, ThreadCreate
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.threads.prepared import PreparedWork
from datamodel_workflow.threads.config import WorkerPolicy
from datamodel_workflow.threads.queue import ThreadQueue, queued_work, now_utc
from tests.support.threads import thread_record
from datamodel_workflow.threads.repository import ThreadConflict, ThreadRepository
from datamodel_workflow.threads.service import ThreadService
from datamodel_workflow.threads.worker import ThreadWorker
from tests.support.extraction import (
    PROMPT,
    SOURCE,
    extraction_contract,
    extraction_source,
)

pytest_plugins = ("tests.support.mongo",)

SCOPE = ThreadScope(project_id="test", owner_id="reviewer")
POLICY = WorkerPolicy(poll_seconds=0.01)


def _prepared():
    candidate = prepare_candidate(
        prompt_source=SOURCE,
        prompt_text=PROMPT,
        contract=extraction_contract(),
    )
    return prepare_extraction(
        candidate,
        source=extraction_source(),
        intent="Extract named people.",
        selection=CompletionSelection(provider="test", model="test"),
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_mongo_extraction_draft_is_frozen_retryable_and_never_annotation_accepted(
    disposable_mongo,
) -> None:
    repository = ThreadRepository(disposable_mongo)
    acceptance = AcceptanceService(disposable_mongo, bounded_executor=run_bounded)
    service = ThreadService(repository, acceptance, policy=POLICY)
    prepared = _prepared()
    thread = await repository.create(
        ThreadCreate(
            **SCOPE.model_dump(),
            thread_id="extract-one",
            task="extraction",
            branch="main",
            documents=(prepared.source.document,),
            initial_message=prepared.intent,
            initial_status="needs_input",
        )
    )
    queued = await service.run_prepared(
        "extract-one",
        SCOPE,
        prepared,
        thread.revision,
    )
    stored = await repository.prepared_for(queued)
    assert stored == prepared
    assert stored.candidate.candidate_sha256 == prepared.candidate.candidate_sha256
    assert stored.source.document == prepared.source.document
    attempt = await repository.items.find_one(
        {
            "thread_id": "extract-one",
            "item_id": queued.current_attempt_id,
        }
    )
    assert attempt is not None
    assert attempt["body"]["documents"] == [
        prepared.source.document.model_dump(mode="json")
    ]
    assert (
        attempt["body"]["snapshot"]["closure_sha256"]
        == prepared.candidate.contract.closure_sha256
    )

    worker = ThreadWorker(
        ThreadQueue(repository),
        WorkflowExecutor(1),
        policy=POLICY,
    )
    await worker.recover()
    await worker.run(stop=asyncio.Event(), until_idle=True)
    finished = await repository.get("extract-one", SCOPE)
    assert finished.status == "needs_input"
    draft = await repository.item_for(finished, finished.current_draft.item_id)
    assert draft is not None and draft.type == "draft"
    content = draft.body.content
    assert content.kind == "extraction"
    assert content.candidate_sha256 == prepared.candidate.candidate_sha256
    assert not content.report.valid
    assert await disposable_mongo.accepted_results.count_documents({}) == 0

    with pytest.raises(ThreadConflict):
        await service.edit(
            "extract-one",
            SCOPE,
            draft=AnnotationDraft(header=(), subentries=()),
            expected_revision=finished.revision,
        )
    with pytest.raises(ThreadConflict):
        await service.copy("extract-one", SCOPE, new_thread_id="copy", branch="main")
    with pytest.raises(AcceptanceConflict):
        await acceptance.accept(
            AcceptCommand(
                **SCOPE.model_dump(),
                operation_id="extract-accept",
                thread_id="extract-one",
                draft_item_id=finished.current_draft.item_id,
                draft_revision=1,
                expected_accepted_revision=0,
                document=prepared.source.document,
            )
        )
    assert await disposable_mongo.accepted_results.count_documents({}) == 0

    with pytest.raises(ThreadConflict):
        await service.retry(
            "extract-one",
            SCOPE,
            prepared.model_copy(update={"intent": "different"}),
            finished.revision,
        )
    with pytest.raises(ResourceNotFound):
        await service.retry(
            "extract-one",
            ThreadScope(project_id="test", owner_id="other"),
            prepared,
            finished.revision,
        )
    retried = await service.retry(
        "extract-one",
        SCOPE,
        prepared,
        finished.revision,
    )
    assert retried.status == "queued"
    assert await repository.prepared_for(retried) == prepared
    with pytest.raises(ThreadConflict):
        await service.retry("extract-one", SCOPE, prepared, finished.revision)


@pytest.mark.asyncio
async def test_extraction_rate_limit_never_auto_replays_partially_spent_run() -> None:
    async def rate_limited(_payload: PreparedWork, _context):
        raise RateLimitedError(retry_after=1.0)

    prepared = _prepared()
    work = queued_work(prepared, POLICY, now_utc())
    work.pop("prepared")
    work["attempt_item_id"] = "attempt"
    work["token"] = "claim"
    claimed = thread_record(
        thread_id="thread",
        project_id="test",
        owner_id="owner",
        task="extraction",
        documents=(extraction_source().document,),
        status="running",
        current_attempt_id="attempt",
        work=work,
    )
    queue = create_autospec(ThreadQueue, instance=True)
    queue.fail.return_value = True
    queue.checkpoints.return_value = ()
    queue.repository = SimpleNamespace(
        get=AsyncMock(return_value=claimed),
        prepared_for=AsyncMock(return_value=prepared),
    )
    execute = AsyncMock(side_effect=rate_limited)
    worker = ThreadWorker(queue, execute, policy=POLICY)
    await worker._execute(claimed)
    queue.require_executable_release.assert_awaited_once_with(claimed, prepared)
    execute.assert_awaited_once()
    queue.fail.assert_awaited_once()
    assert queue.fail.await_args.args[1] == "rate_limited_model_run"
    queue.defer.assert_not_awaited()
