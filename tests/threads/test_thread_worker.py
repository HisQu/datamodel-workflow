"""Real Mongo checks at the scheduling, cancellation and recovery boundaries."""

from datamodel_workflow.runtime.bounded_execution import run_bounded

from datamodel_workflow.threads.queue import QueueSchedule
import asyncio
from datetime import timedelta

import pytest
from gta.completion.errors import RateLimitedError

from datamodel_workflow.threads.acceptance import AcceptanceService
from datamodel_workflow.threads.models import ThreadCreate
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.threads.config import WorkerPolicy
from datamodel_workflow.threads.queue import ThreadQueue, now_utc
from datamodel_workflow.threads.repository import (
    AuditItem,
    ThreadConflict,
    ThreadRepository,
    ThreadRevisionConflict,
)
from datamodel_workflow.threads.worker import ThreadWorker, singleton_lock
from datamodel_workflow.threads.prepared import make_attempt
from tests.support.annotation import prepared_annotation
from datamodel_workflow.threads.cq.contracts import CQDecisionRequest
from datamodel_workflow.threads.context_models import (
    CQQuestionCollection,
    ResolvedIntentCQSource,
)
from datamodel_workflow.threads.item_bodies import CQDecisionBody
from datamodel_workflow.core.content_hash import json_sha256, utf8_sha256
from datamodel_workflow.core.text_references import document_reference

pytest_plugins = ("tests.support.mongo",)
POLICY = WorkerPolicy(poll_seconds=0.01, rate_limit_delay_seconds=1.0)
SCOPE = ThreadScope(project_id="rg", owner_id="reviewer")


def _output(*, valid=True):
    return {
        "draft": {"header": [], "subentries": []},
        "report": {"valid": valid, "issues": []},
        "section_spans": [[0, 4]],
    }


def _cq_decision(thread_id, *, operation_id="decision-op"):
    request = CQDecisionRequest.model_validate(
        {
            "operation_id": operation_id,
            "source_selections": [
                {
                    "source": {"kind": "intent", "item_id": thread_id + ":initial"},
                    "source_question_ids": [],
                }
            ],
            "action": "author",
            "results": [
                {
                    "id": "q1",
                    "question": "Who?",
                    "rationale": "Research question",
                    "scope": "document",
                }
            ],
            "reason": "Record research question",
        }
    )
    collection = CQQuestionCollection(questions=request.results)
    source = ResolvedIntentCQSource(
        kind="intent",
        item_id=thread_id + ":initial",
        collection=CQQuestionCollection(),
        source_sha256=utf8_sha256("Annotate"),
        intent_text="Annotate",
        intent_sequence=1,
    )
    return CQDecisionBody(
        request=request,
        sources=(source,),
        result=collection,
        result_sha256=json_sha256(collection.model_dump(mode="json")),
        links=(),
        actor_id=SCOPE.owner_id,
    ).model_dump(mode="json")


async def enqueue(database, key, lane="interactive", branch="main"):
    repository = ThreadRepository(database)
    run = prepared_annotation()
    document = document_reference(
        project_id="rg",
        corpus_id="rg",
        document_id=key,
        revision="1",
        text=run.header.text + "\n" + run.subentries[0].text,
    )
    run = run.model_copy(update={"document": document})
    thread = await repository.create(
        ThreadCreate(
            **SCOPE.model_dump(),
            thread_id=key,
            task="annotation",
            branch=branch,
            documents=(document,),
            initial_message="Annotate",
            lane=lane,
        )
    )
    await ThreadQueue(repository).enqueue(
        key,
        SCOPE,
        make_attempt(run, (key + ":initial",)).model_copy(
            update={"attempt_id": key + "-attempt"}
        ),
        run,
        thread.revision,
        schedule=QueueSchedule(policy=POLICY),
    )
    return repository


def test_worker_lock_rejects_overlap_and_releases(tmp_path):
    path = tmp_path / "worker.lock"
    with singleton_lock(path), pytest.raises(RuntimeError), singleton_lock(path):
        pytest.fail("overlapping worker")
    with singleton_lock(path):
        pass


@pytest.mark.integration
@pytest.mark.asyncio
async def test_twenty_jobs_bounded_concurrency_and_both_lanes(disposable_mongo):
    for index in range(20):
        repository = await enqueue(
            disposable_mongo,
            f"job-{index:02}",
            lane="interactive" if index < 15 else "batch",
        )
    queue = ThreadQueue(repository)
    running = peak = 0
    order = []
    first_wave = asyncio.Event()

    async def execute(payload, _owner_id):
        nonlocal running, peak
        running += 1
        peak = max(peak, running)
        order.append(payload.document.document_id)
        if len(order) == 4:
            first_wave.set()
        if len(order) <= 4:
            await asyncio.wait_for(first_wave.wait(), 3)
        await asyncio.sleep(0.02)
        running -= 1
        return _output(), True

    worker = ThreadWorker(queue, execute, policy=POLICY)
    await worker.recover()
    await worker.run(stop=asyncio.Event(), until_idle=True)
    assert peak == 4
    assert len(order) == len(set(order)) == 20
    assert order[4].startswith(
        "job-15"
    )  # batch gets service after four interactive claims
    assert await repository.threads.count_documents({"status": "needs_review"}) == 20
    assert await disposable_mongo.accepted_results.count_documents({}) == 0


@pytest.mark.integration
@pytest.mark.asyncio
async def test_api_restart_preserves_queue_worker_restart_fails_claims(
    disposable_mongo,
):
    repository = await enqueue(disposable_mongo, "queued")
    await enqueue(disposable_mongo, "running")
    queue = ThreadQueue(repository)
    claimed = await queue.claim()
    assert claimed
    # An API repository instance has no startup action on the worker's queue.
    fresh = ThreadRepository(disposable_mongo)
    assert (await fresh.get(claimed.thread_id, SCOPE)).status == "running"
    assert await ThreadQueue(fresh).recover_interrupted() == 1
    assert (await fresh.get(claimed.thread_id, SCOPE)).status == "failed"
    assert await fresh.threads.count_documents({"status": "queued"}) == 1


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cancel_rejects_late_completion_and_cannot_accept(disposable_mongo):
    repository = await enqueue(disposable_mongo, "cancelled")
    queue = ThreadQueue(repository)
    claimed = await queue.claim()
    await repository.transition(
        claimed.thread_id, SCOPE, "cancelled", claimed.revision, reason="owner_cancel"
    )
    assert not await queue.finish(claimed, _output(), valid=True)
    assert not await queue.fail(claimed, "too late")
    assert await repository.items.count_documents({"type": "draft"}) == 0


@pytest.mark.integration
@pytest.mark.asyncio
async def test_completion_survives_multiple_audit_appends(
    disposable_mongo, monkeypatch
):
    repository = await enqueue(disposable_mongo, "audit-race")
    queue = ThreadQueue(repository)
    claimed = await queue.claim()
    original_record = repository.record_item
    competing = [
        ("user_message", {"text": "Additional context"}),
        (
            "cq_decision",
            _cq_decision(claimed.thread_id, operation_id="concurrent-cq_decision"),
        ),
    ]
    draft_ids = []

    async def interleave(*args, **kwargs):
        if kwargs["item"].kind == "draft":
            draft_ids.append(kwargs["item"].item_id)
            if competing:
                kind, body = competing.pop(0)
                current = await repository.get(claimed.thread_id, SCOPE)
                await original_record(
                    claimed.thread_id,
                    SCOPE,
                    item=AuditItem(item_id=f"concurrent-{kind}", kind=kind, body=body),
                    expected_revision=current.revision,
                )
        return await original_record(*args, **kwargs)

    monkeypatch.setattr(repository, "record_item", interleave)
    assert await queue.finish(claimed, _output(), valid=True)
    assert len(draft_ids) == 3 and len(set(draft_ids)) == 1
    thread = await repository.get(claimed.thread_id, SCOPE)
    assert thread.status == "needs_review"
    items = await repository.items_for(claimed.thread_id, SCOPE)
    drafts = [item for item in items if item.type == "draft"]
    assert len(drafts) == 1
    assert drafts[0].item_id == draft_ids[0]
    assert (
        drafts[0].body.content.model_dump(mode="json", exclude_unset=True) == _output()
    )
    assert [item.type for item in items[-3:]] == [
        "user_message",
        "cq_decision",
        "draft",
    ]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_outcome_retry_rejects_lost_claim_and_propagates_collision(
    disposable_mongo,
    monkeypatch,
):
    repository = await enqueue(disposable_mongo, "lost-claim")
    queue = ThreadQueue(repository)
    claimed = await queue.claim()
    original_record = repository.record_item
    cancelled = False

    async def cancel_before_draft(*args, **kwargs):
        nonlocal cancelled
        if kwargs["item"].kind == "draft" and not cancelled:
            cancelled = True
            current = await repository.get(claimed.thread_id, SCOPE)
            await original_record(
                claimed.thread_id,
                SCOPE,
                item=AuditItem(
                    item_id="owner-cancel",
                    kind="status",
                    body={
                        "from": "running",
                        "to": "cancelled",
                        "reason": "owner_cancel",
                    },
                ),
                expected_revision=current.revision,
                changes={"status": "cancelled"},
            )
        return await original_record(*args, **kwargs)

    monkeypatch.setattr(repository, "record_item", cancel_before_draft)
    assert not await queue.finish(claimed, _output(), valid=True)
    assert (
        await repository.items.count_documents(
            {"thread_id": claimed.thread_id, "type": "draft"}
        )
        == 0
    )

    replacement = await enqueue(disposable_mongo, "replaced-claim")
    replacement_queue = ThreadQueue(replacement)
    first = await replacement_queue.claim()
    original_replacement_record = replacement.record_item
    replaced = False

    async def replace_before_status(*args, **kwargs):
        nonlocal replaced
        if (
            kwargs["item"].kind == "status"
            and kwargs["item"].body.get("reason") == "failed"
            and not replaced
        ):
            replaced = True
            current = await replacement.get(first.thread_id, SCOPE)
            await original_replacement_record(
                first.thread_id,
                SCOPE,
                item=AuditItem(
                    item_id="replacement-claim",
                    kind="status",
                    body={"from": "running", "to": "running", "reason": "replace"},
                ),
                expected_revision=current.revision,
                changes={"work.token": "new-token"},
            )
        return await original_replacement_record(*args, **kwargs)

    monkeypatch.setattr(replacement, "record_item", replace_before_status)
    assert not await replacement_queue.fail(first, "failed")
    assert (await replacement.get(first.thread_id, SCOPE)).work.token == "new-token"

    async def collision(*args, **kwargs):
        raise injected_failure

    monkeypatch.setattr(replacement, "record_item", collision)
    current = await replacement.get(first.thread_id, SCOPE)
    injected_failure = ThreadConflict("audit item identity collision")
    with pytest.raises(ThreadConflict) as failure:
        await replacement_queue.fail(current, "failed")
    assert failure.value is injected_failure

    calls = 0

    async def unmet_predicate(*args, **kwargs):
        nonlocal calls
        calls += 1
        return await original_replacement_record(
            *args, **{**kwargs, "required": {**kwargs["required"], "lane": "missing"}}
        )

    monkeypatch.setattr(replacement, "record_item", unmet_predicate)
    with pytest.raises(ThreadRevisionConflict):
        await replacement_queue.fail(current, "failed")
    assert calls == 1


@pytest.mark.integration
@pytest.mark.asyncio
async def test_rate_limit_defers_without_busy_loop_and_honours_deadline(
    disposable_mongo,
):
    repository = await enqueue(disposable_mongo, "limited")
    queue = ThreadQueue(repository)
    count = 0

    async def execute(_, _owner_id):
        nonlocal count
        count += 1
        raise RateLimitedError(retry_after=60.0)

    worker = ThreadWorker(queue, execute, policy=POLICY)
    await worker.run(stop=asyncio.Event(), until_idle=True)
    assert count == 1
    thread = await repository.get("limited", SCOPE)
    assert thread.status == "queued" and thread.work.deferrals == 1
    assert await queue.claim() is None
    claimed = await queue.claim(at=now_utc() + timedelta(seconds=61))
    assert claimed is not None
    assert await queue.defer(claimed, policy=POLICY, retry_after=86400.0)
    assert (await repository.get("limited", SCOPE)).status == "failed"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_rate_limit_outcome_survives_concurrent_cq_audit(
    disposable_mongo, monkeypatch
):
    repository = await enqueue(disposable_mongo, "limited-audit")
    queue = ThreadQueue(repository)
    claimed = await queue.claim()
    original_record = repository.record_item
    status_ids = []

    async def interleave(*args, **kwargs):
        if (
            kwargs["item"].kind == "status"
            and kwargs["item"].body.get("reason") == "rate_limited"
        ):
            status_ids.append(kwargs["item"].item_id)
            if len(status_ids) == 1:
                current = await repository.get(claimed.thread_id, SCOPE)
                await original_record(
                    claimed.thread_id,
                    SCOPE,
                    item=AuditItem(
                        item_id="concurrent-cq",
                        kind="cq_decision",
                        body=_cq_decision(
                            claimed.thread_id, operation_id="concurrent-cq"
                        ),
                    ),
                    expected_revision=current.revision,
                )
        return await original_record(*args, **kwargs)

    monkeypatch.setattr(repository, "record_item", interleave)
    assert await queue.defer(claimed, policy=POLICY, retry_after=60.0)
    assert len(status_ids) == 2 and len(set(status_ids)) == 1
    thread = await repository.get(claimed.thread_id, SCOPE)
    assert thread.status == "queued"
    assert thread.work.deferrals == 1
    assert thread.work.token is None
    items = await repository.items_for(claimed.thread_id, SCOPE)
    assert [item.type for item in items[-2:]] == ["cq_decision", "status"]
    assert items[-1].item_id == status_ids[0]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_atomic_claims_and_validation_needed_state(disposable_mongo):
    repository = await enqueue(disposable_mongo, "one")
    queue = ThreadQueue(repository)
    claims = await asyncio.gather(*(queue.claim() for _ in range(8)))
    (claimed,) = [value for value in claims if value is not None]
    assert await queue.finish(claimed, _output(valid=False), valid=False)
    thread = await repository.get("one", SCOPE)
    assert thread.status == "needs_input"
    items = await repository.items_for("one", SCOPE)
    assert items[-1].type == "draft"
    assert items[-1].body.content.model_dump(
        mode="json", exclude_unset=True
    ) == _output(valid=False)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_recovery_finishes_accepted_write_without_generation(disposable_mongo):
    from datamodel_workflow.threads.models import AcceptCommand
    from tests.support.threads import create_reviewable

    scope, document, draft = await create_reviewable(ThreadRepository(disposable_mongo))
    acceptance = AcceptanceService(disposable_mongo, bounded_executor=run_bounded)
    command = AcceptCommand(
        **scope.model_dump(),
        operation_id="op",
        thread_id="t1",
        draft_item_id=draft.item_id,
        draft_revision=1,
        expected_accepted_revision=0,
        document=document,
    )

    def crash(step):
        if step == "prepared":
            raise injected_failure

    injected_failure = RuntimeError("crash")
    with pytest.raises(RuntimeError) as failure:
        await acceptance.accept(command, after_step=crash)
    assert failure.value is injected_failure

    async def execute(_, _owner_id):
        pytest.fail("recovery cannot call provider")

    worker = ThreadWorker(
        ThreadQueue(acceptance.repository),
        execute,
        policy=POLICY,
        acceptance=acceptance,
    )
    await worker.recover()
    assert (await acceptance.repository.get("t1", scope)).status == "accepted"
