"""Extraction drafts use the existing queue without gaining annotation authority."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from gta.completion.errors import RateLimitedError

from src.datamodel_workflow.extraction.candidate import prepare_candidate
from src.datamodel_workflow.extraction.prepared import prepare_extraction
from src.datamodel_workflow.generation.context import (
    AnnotationDraft,
    CompletionSelection,
)
from src.datamodel_workflow.runtime.generation import WorkflowExecutor
from src.datamodel_workflow.threads.acceptance import (
    AcceptanceConflict,
    AcceptanceService,
)
from src.datamodel_workflow.threads.models import (
    AcceptCommand,
    ThreadCreate,
    ThreadScope,
)
from src.datamodel_workflow.threads.prepared import prepared_run
from src.datamodel_workflow.threads.config import WorkerPolicy
from src.datamodel_workflow.threads.queue import ThreadQueue
from src.datamodel_workflow.threads.repository import ThreadConflict, ThreadRepository
from src.datamodel_workflow.threads.service import ThreadService
from src.datamodel_workflow.threads.worker import ThreadWorker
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
        prompt_source=SOURCE, prompt_text=PROMPT, contract=extraction_contract(),
    )
    return prepare_extraction(
        candidate, source=extraction_source(), intent="Extract named people.",
        selection=CompletionSelection(provider="test", model="test"),
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_mongo_extraction_draft_is_frozen_retryable_and_never_annotation_accepted(
    disposable_mongo,
) -> None:
    repository = ThreadRepository(disposable_mongo)
    acceptance = AcceptanceService(disposable_mongo)
    service = ThreadService(repository, acceptance, policy=POLICY)
    prepared = _prepared()
    thread = await repository.create(ThreadCreate(
        **SCOPE.model_dump(), thread_id="extract-one", task="extraction",
        branch="main", documents=(prepared.source.document,),
        initial_message=prepared.intent, initial_status="needs_input",
    ))
    queued = await service.run_prepared(
        "extract-one", SCOPE, prepared, thread["revision"],
    )
    stored = prepared_run(queued["work"]["prepared"])
    assert stored == prepared
    assert stored.candidate.candidate_sha256 == prepared.candidate.candidate_sha256
    assert stored.source.document == prepared.source.document
    attempt = await repository.items.find_one({
        "thread_id": "extract-one", "item_id": queued["current_attempt_id"],
    })
    assert attempt is not None
    assert attempt["body"]["documents"] == [prepared.source.document.model_dump(mode="json")]
    assert attempt["body"]["snapshot"]["closure_sha256"] == prepared.candidate.contract.closure_sha256

    worker = ThreadWorker(
        ThreadQueue(repository), WorkflowExecutor(1),
        policy=POLICY,
    )
    await worker.recover()
    await worker.run(stop=asyncio.Event(), until_idle=True)
    finished = await repository.get("extract-one", SCOPE)
    assert finished["status"] == "needs_input"
    draft = await repository.items.find_one({
        "thread_id": "extract-one", "item_id": finished["current_draft"]["item_id"],
    })
    assert draft is not None
    content = draft["body"]["content"]
    assert content["kind"] == "extraction"
    assert content["candidate_sha256"] == prepared.candidate.candidate_sha256
    assert not content["report"]["valid"]
    assert await disposable_mongo.accepted_results.count_documents({}) == 0

    with pytest.raises(ThreadConflict, match="cannot be edited as an annotation"):
        await service.edit(
            "extract-one", SCOPE, draft=AnnotationDraft(header=(), subentries=()),
            expected_revision=finished["revision"],
        )
    with pytest.raises(ThreadConflict, match="cannot be copied as an annotation"):
        await service.copy("extract-one", SCOPE, new_thread_id="copy", branch="main")
    with pytest.raises(AcceptanceConflict, match="only annotation"):
        await acceptance.accept(AcceptCommand(
            **SCOPE.model_dump(), operation_id="extract-accept",
            thread_id="extract-one", draft_item_id=finished["current_draft"]["item_id"],
            draft_revision=1, expected_accepted_revision=0,
            document=prepared.source.document,
        ))
    assert await disposable_mongo.accepted_results.count_documents({}) == 0

    with pytest.raises(ThreadConflict, match="frozen prepared run"):
        await service.retry(
            "extract-one", SCOPE, prepared.model_copy(update={"intent": "different"}),
            finished["revision"],
        )
    with pytest.raises(LookupError):
        await service.retry(
            "extract-one", ThreadScope(project_id="test", owner_id="other"),
            prepared, finished["revision"],
        )
    retried = await service.retry(
        "extract-one", SCOPE, prepared, finished["revision"],
    )
    assert retried["status"] == "queued"
    assert prepared_run(retried["work"]["prepared"]) == prepared
    with pytest.raises(ThreadConflict):
        await service.retry("extract-one", SCOPE, prepared, finished["revision"])


@pytest.mark.asyncio
async def test_extraction_rate_limit_never_auto_replays_partially_spent_run() -> None:
    async def rate_limited(_payload: dict[str, object], _owner_id: str):
        raise RateLimitedError(retry_after=1.0)

    queue = SimpleNamespace(
        fail=AsyncMock(return_value=True), defer=AsyncMock(),
        repository=SimpleNamespace(get=AsyncMock()),
    )
    worker = ThreadWorker(queue, rate_limited, policy=POLICY)
    await worker._execute({
        "_id": "thread", "current_attempt_id": "attempt",
        "owner_id": "owner",
        "work": {"prepared": {"kind": "extraction"}, "token": "claim"},
    })
    queue.fail.assert_awaited_once()
    assert queue.fail.await_args.args[1] == "rate_limited_model_run"
    queue.defer.assert_not_awaited()
