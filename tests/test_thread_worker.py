"""Real Mongo checks at the scheduling, cancellation and recovery boundaries."""

import asyncio
from datetime import timedelta

import pytest
from gta.completion.errors import RateLimitedError

from src.datamodel_workflow.projects.context import DatamodelSnapshotRef
from src.datamodel_workflow.text_references import document_reference
from src.datamodel_workflow.threads.acceptance import AcceptanceService
from src.datamodel_workflow.threads.models import (
    ArtifactRevision,
    Attempt,
    ThreadCreate,
    ThreadScope,
)
from src.datamodel_workflow.threads.queue import ThreadQueue, WorkerPolicy, now_utc
from src.datamodel_workflow.threads.repository import ThreadRepository
from src.datamodel_workflow.threads.worker import ThreadWorker, singleton_lock

pytest_plugins = ("tests.wp5_fixtures",)
POLICY = WorkerPolicy(poll_seconds=0.01, rate_limit_delay_seconds=1.0)
SCOPE = ThreadScope(project_id="rg", owner_id="reviewer")


async def enqueue(database, key, lane="interactive", branch="main"):
    repository = ThreadRepository(database)
    document = document_reference(
        project_id="rg", corpus_id="rg", document_id=key, revision="1", text="Test"
    )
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
        Attempt(
            attempt_id=key + "-attempt",
            intent_item_ids=(key + ":initial",),
            documents=(document,),
            snapshot=DatamodelSnapshotRef(commit_sha="a" * 40, closure_sha256="b" * 64),
            prompt=ArtifactRevision(artifact_id="p", revision="1"),
            connection_id="test",
            model_id="test",
        ),
        {"key": key},
        thread["revision"],
        policy=POLICY,
    )
    return repository


def test_worker_lock_rejects_overlap_and_releases(tmp_path):
    path = tmp_path / "worker.lock"
    with singleton_lock(path):
        with pytest.raises(RuntimeError, match="Another worker"):
            with singleton_lock(path):
                pytest.fail("overlapping worker")
    with singleton_lock(path):
        pass


@pytest.mark.integration
@pytest.mark.asyncio
async def test_twenty_jobs_bounded_concurrency_and_both_lanes(disposable_wp5_db):
    for index in range(20):
        repository = await enqueue(
            disposable_wp5_db,
            f"job-{index:02}",
            lane="interactive" if index < 15 else "batch",
        )
    queue = ThreadQueue(repository)
    running = peak = 0
    order = []
    first_wave = asyncio.Event()

    async def execute(payload):
        nonlocal running, peak
        running += 1
        peak = max(peak, running)
        order.append(payload["key"])
        if len(order) == 4:
            first_wave.set()
        if len(order) <= 4:
            await asyncio.wait_for(first_wave.wait(), 3)
        await asyncio.sleep(0.02)
        running -= 1
        return {"result": payload["key"]}, True

    worker = ThreadWorker(queue, execute, policy=POLICY)
    await worker.recover()
    await worker.run(stop=asyncio.Event(), until_idle=True)
    assert peak == 4
    assert len(order) == len(set(order)) == 20
    assert order[4].startswith(
        "job-15"
    )  # batch gets service after four interactive claims
    assert await repository.threads.count_documents({"status": "needs_review"}) == 20
    assert await disposable_wp5_db.accepted_results.count_documents({}) == 0


@pytest.mark.integration
@pytest.mark.asyncio
async def test_api_restart_preserves_queue_worker_restart_fails_claims(
    disposable_wp5_db,
):
    repository = await enqueue(disposable_wp5_db, "queued")
    await enqueue(disposable_wp5_db, "running")
    queue = ThreadQueue(repository)
    claimed = await queue.claim()
    assert claimed
    # An API repository instance has no startup action on the worker's queue.
    fresh = ThreadRepository(disposable_wp5_db)
    assert (await fresh.get(claimed["_id"], SCOPE))["status"] == "running"
    assert await ThreadQueue(fresh).recover_interrupted() == 1
    assert (await fresh.get(claimed["_id"], SCOPE))["status"] == "failed"
    assert await fresh.threads.count_documents({"status": "queued"}) == 1


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cancel_rejects_late_completion_and_cannot_accept(disposable_wp5_db):
    repository = await enqueue(disposable_wp5_db, "cancelled")
    queue = ThreadQueue(repository)
    claimed = await queue.claim()
    await repository.transition(
        claimed["_id"], SCOPE, "cancelled", claimed["revision"], reason="owner_cancel"
    )
    assert not await queue.finish(claimed, {"result": "too late"}, valid=True)
    assert not await queue.fail(claimed, "too late")
    assert await repository.items.count_documents({"type": "draft"}) == 0


@pytest.mark.integration
@pytest.mark.asyncio
async def test_rate_limit_defers_without_busy_loop_and_honours_deadline(
    disposable_wp5_db,
):
    repository = await enqueue(disposable_wp5_db, "limited")
    queue = ThreadQueue(repository)
    count = 0

    async def execute(_):
        nonlocal count
        count += 1
        raise RateLimitedError(retry_after=60.0)

    worker = ThreadWorker(queue, execute, policy=POLICY)
    await worker.run(stop=asyncio.Event(), until_idle=True)
    assert count == 1
    thread = await repository.get("limited", SCOPE)
    assert thread["status"] == "queued" and thread["work"]["deferrals"] == 1
    assert await queue.claim() is None
    claimed = await queue.claim(at=now_utc() + timedelta(seconds=61))
    assert claimed is not None
    assert await queue.defer(claimed, policy=POLICY, retry_after=86400.0)
    assert (await repository.get("limited", SCOPE))["status"] == "failed"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_atomic_claims_and_validation_needed_state(disposable_wp5_db):
    repository = await enqueue(disposable_wp5_db, "one")
    queue = ThreadQueue(repository)
    claims = await asyncio.gather(*(queue.claim() for _ in range(8)))
    (claimed,) = [value for value in claims if value is not None]
    assert await queue.finish(claimed, {"invalid_output": "retained"}, valid=False)
    thread = await repository.get("one", SCOPE)
    assert thread["status"] == "needs_input"
    items = await repository.items_for("one", SCOPE)
    assert items[-1]["type"] == "draft"
    assert items[-1]["body"]["content"] == {"invalid_output": "retained"}


@pytest.mark.integration
@pytest.mark.asyncio
async def test_recovery_finishes_accepted_write_without_generation(disposable_wp5_db):
    from src.datamodel_workflow.threads.models import AcceptCommand
    from tests.test_thread_repository import create_reviewable

    scope, document, draft = await create_reviewable(
        ThreadRepository(disposable_wp5_db)
    )
    acceptance = AcceptanceService(disposable_wp5_db)
    command = AcceptCommand(
        **scope.model_dump(),
        operation_id="op",
        thread_id="t1",
        draft_item_id=draft["item_id"],
        draft_revision=1,
        expected_accepted_revision=0,
        document=document,
    )

    def crash(step):
        if step == "prepared":
            raise RuntimeError("crash")

    with pytest.raises(RuntimeError, match="crash"):
        await acceptance.accept(command, after_step=crash)

    async def execute(_):
        pytest.fail("recovery cannot call provider")

    worker = ThreadWorker(
        ThreadQueue(acceptance.repository),
        execute,
        policy=POLICY,
        acceptance=acceptance,
    )
    await worker.recover()
    assert (await acceptance.repository.get("t1", scope))["status"] == "accepted"
