from __future__ import annotations

from datamodel_workflow.runtime.bounded_execution import run_bounded

from datamodel_workflow.core.errors import ResourceNotFound

import asyncio

import pytest

from datamodel_workflow.core.text_references import document_reference
from datamodel_workflow.threads.acceptance import (
    AcceptanceConflict,
    AcceptanceService,
    CandidateLimitExceeded,
)
from datamodel_workflow.threads.acceptance.service import AcceptedRevisionConflict
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.threads.repository import ThreadConflict
from tests.support.threads import (
    accepted_scope,
    command,
    create_reviewable,
    sample_refs,
)

pytest_plugins = ("tests.support.mongo",)


@pytest.mark.integration
@pytest.mark.asyncio
@pytest.mark.parametrize(
    "crash_step",
    [
        "prepared",
        "claimed",
        "slot_written",
        "audit_written",
        "published",
        "status_accepted",
        "finalizing",
        "slot_finalized",
        "completed",
    ],
)
async def test_recovery_after_each_write(crash_step, disposable_mongo):
    service = AcceptanceService(disposable_mongo, bounded_executor=run_bounded)
    await service.ensure_indexes()
    scope, document, _ = await create_reviewable(service.repository)
    request = command("t1", document, operation_id="accept-once")

    def crash(step):
        if step == crash_step:
            raise injected_failure

    injected_failure = RuntimeError("simulated process crash")
    with pytest.raises(RuntimeError) as failure:
        await service.accept(request, after_step=crash)
    assert failure.value is injected_failure
    slot = await service.accepted_only(accepted_scope(document))
    if crash_step in {"prepared", "claimed", "slot_written", "audit_written"}:
        assert slot is None
        assert (
            await service.eligible_document_refs(
                project_id="rg",
                branch="main",
                task="annotation",
                snapshot_sha256="b" * 64,
                corpus_id="rg",
            )
            == []
        )
    if crash_step == "audit_written":
        assert (await service.repository.get("t1", scope)).status == "needs_review"
    if crash_step == "published":
        assert slot["revision"] == 1
        assert (await service.repository.get("t1", scope)).status == "needs_review"
    result = await service.recover("accept-once", scope)
    assert result["accepted_revision"] == 1
    assert await service.accept(request) == result
    accepted = await service.accepted_only(accepted_scope(document))
    assert accepted["revision"] == 1
    assert accepted["annotation_links"] == ["annotation-a"]
    assert accepted["ontology_links"] == ["ontology-a"]
    assert accepted["provenance"]["intent_item_ids"] == ["t1:initial"]
    items = await service.repository.items_for("t1", scope)
    assert len([item for item in items if item.type == "accepted"]) == 1
    assert (await service.repository.get("t1", scope)).status == "accepted"
    assert (
        await service.accepted_only(accepted_scope(document, snapshot="c" * 64)) is None
    )
    other_text = document_reference(
        project_id="rg",
        corpus_id="rg",
        document_id="1",
        revision="v2",
        text="different",
    )
    assert await service.accepted_only(accepted_scope(other_text)) is None
    assert await service.eligible_document_refs(
        project_id="rg",
        branch="main",
        task="annotation",
        snapshot_sha256="b" * 64,
        corpus_id="rg",
    ) == [document]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_accepted_result_retains_example_and_context_provenance(disposable_mongo):
    service = AcceptanceService(disposable_mongo, bounded_executor=run_bounded)
    first, example, _, _ = sample_refs()
    await create_reviewable(
        service.repository,
        docs=(first,),
        attempt_metadata={
            "context_identity_sha256": "d" * 64,
            "example_documents": (example,),
            "example_selection_reason": None,
        },
    )
    await service.accept(command("t1", first, operation_id="with-context"))
    accepted = await service.accepted_only(accepted_scope(first))
    raw_slot = await service.slots.find_one(
        {"scope.document.document_id": first.document_id}
    )
    assert accepted["content"] == raw_slot["current"]["content"]
    assert accepted["content"]["draft"]["header"][0]["type"] == "Person"
    assert accepted["provenance"]["context_identity_sha256"] == "d" * 64
    assert accepted["provenance"]["example_documents"] == [
        example.model_dump(mode="json")
    ]
    assert accepted["provenance"]["snapshot"]["closure_sha256"] == "b" * 64


@pytest.mark.integration
@pytest.mark.asyncio
async def test_competing_accepts_revision_conflict_and_diff(disposable_mongo):
    service = AcceptanceService(disposable_mongo, bounded_executor=run_bounded)
    await service.ensure_indexes()
    scope, document, _ = await create_reviewable(service.repository, thread_id="t1")
    await create_reviewable(service.repository, thread_id="t2")
    first, second = await asyncio.gather(
        service.accept(command("t1", document, operation_id="op1")),
        service.accept(command("t2", document, operation_id="op2")),
        return_exceptions=True,
    )
    winners = [result for result in (first, second) if isinstance(result, dict)]
    losers = [
        result for result in (first, second) if isinstance(result, AcceptanceConflict)
    ]
    assert len(winners) == len(losers) == 1
    assert isinstance(losers[0], AcceptedRevisionConflict)
    assert losers[0].state.current_revision == 1
    assert losers[0].current is None
    assert set(type(losers[0].state).model_fields) == {
        "current_revision",
        "pending_operation",
    }
    assert (await service.accepted_only(accepted_scope(document)))["revision"] == 1
    threads = await asyncio.gather(
        *(service.repository.get(t, scope) for t in ("t1", "t2"))
    )
    assert sum(thread.status == "accepted" for thread in threads) == 1


@pytest.mark.integration
@pytest.mark.asyncio
async def test_prepared_intent_cannot_accept_edited_or_cancelled_draft(
    disposable_mongo,
):
    service = AcceptanceService(disposable_mongo, bounded_executor=run_bounded)
    scope, document, _ = await create_reviewable(service.repository)
    request = command("t1", document, operation_id="cancel-op")

    def stop_after_prepare(step):
        if step == "prepared":
            raise RuntimeError("stop")

    with pytest.raises(RuntimeError):
        await service.accept(request, after_step=stop_after_prepare)
    thread = await service.repository.get("t1", scope)
    await service.repository.transition(
        "t1", scope, "cancelled", thread.revision, reason="user cancelled"
    )
    with pytest.raises(AcceptanceConflict):
        await service.recover("cancel-op", scope)
    assert (await service.operations.find_one({"_id": "cancel-op"}))[
        "state"
    ] == "conflict"
    assert await service.recover_pending(scope) == []
    assert await service.accepted_only(accepted_scope(document)) is None

    await create_reviewable(service.repository, thread_id="t2")
    edit_request = command("t2", document, operation_id="edit-op")
    with pytest.raises(RuntimeError):
        await service.accept(edit_request, after_step=stop_after_prepare)
    from datamodel_workflow.threads.models import Draft

    thread = await service.repository.get("t2", scope)
    await service.repository.add_draft(
        "t2",
        scope,
        Draft(
            attempt_id="t2:attempt",
            revision=2,
            content={
                "draft": {
                    "header": [{"type": "Place", "value": "one", "start": 0, "end": 3}],
                    "subentries": [],
                },
                "report": {"valid": True, "issues": []},
                "section_spans": [[0, 3]],
            },
        ),
        thread.revision,
        item_id="t2:draft:2",
    )
    with pytest.raises(AcceptanceConflict):
        await service.recover("edit-op", scope)
    assert (await service.operations.find_one({"_id": "edit-op"}))[
        "state"
    ] == "conflict"
    assert await service.recover_pending(scope) == []
    assert await service.accepted_only(accepted_scope(document)) is None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_owner_project_and_operation_identity_are_enforced(disposable_mongo):
    service = AcceptanceService(disposable_mongo, bounded_executor=run_bounded)
    scope, document, _ = await create_reviewable(service.repository)
    request = command("t1", document, operation_id="secure-op")
    with pytest.raises(RuntimeError):
        await service.accept(
            request,
            after_step=lambda step: (
                (_ for _ in ()).throw(RuntimeError("stop"))
                if step == "claimed"
                else None
            ),
        )
    with pytest.raises(ResourceNotFound):
        await service.recover("secure-op", ThreadScope(project_id="rg", owner_id="bob"))
    with pytest.raises(ResourceNotFound):
        await service.recover(
            "secure-op", ThreadScope(project_id="other", owner_id="alice")
        )
    thread = await service.repository.get("t1", scope)
    with pytest.raises(ThreadConflict):
        await service.repository.transition(
            "t1", scope, "cancelled", thread.revision, reason="too late"
        )
    with pytest.raises(AcceptanceConflict):
        await service.accept(request.model_copy(update={"draft_revision": 2}))
    await service.recover("secure-op", scope)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_replacement_keeps_old_revision_visible_until_audit(disposable_mongo):
    service = AcceptanceService(disposable_mongo, bounded_executor=run_bounded)
    scope, document, _ = await create_reviewable(service.repository, thread_id="t1")
    first = await service.accept(command("t1", document, operation_id="first"))
    assert first["accepted_revision"] == 1
    await create_reviewable(service.repository, thread_id="t2")
    thread = await service.repository.get("t2", scope)
    from datamodel_workflow.threads.models import Draft

    await service.repository.add_draft(
        "t2",
        scope,
        Draft(
            attempt_id="t2:attempt",
            revision=2,
            content={
                "draft": {
                    "header": [{"type": "Place", "value": "one", "start": 0, "end": 3}],
                    "subentries": [],
                },
                "report": {"valid": True, "issues": []},
                "section_spans": [[0, 3]],
            },
            annotation_links=("annotation-b",),
            ontology_links=("ontology-b",),
        ),
        thread.revision,
        item_id="t2:draft:2",
    )
    request = command(
        "t2",
        document,
        operation_id="second",
        expected=1,
        draft_revision=2,
        draft_item_id="t2:draft:2",
    )

    def crash_after_slot(step):
        if step == "slot_written":
            raise RuntimeError("stop")

    with pytest.raises(RuntimeError):
        await service.accept(request, after_step=crash_after_slot)
    previous = await service.accepted_only(accepted_scope(document))
    assert previous["revision"] == 1
    assert previous["annotation_links"] == ["annotation-a"]
    assert await service.eligible_document_refs(
        project_id="rg",
        branch="main",
        task="annotation",
        snapshot_sha256="b" * 64,
        corpus_id="rg",
    ) == [document]
    await service.recover("second", scope)
    current = await service.accepted_only(accepted_scope(document))
    assert current["revision"] == 2
    assert current["annotation_links"] == ["annotation-b"]
    assert current["ontology_links"] == ["ontology-b"]
    assert await service.eligible_document_refs(
        project_id="rg",
        branch="main",
        task="annotation",
        snapshot_sha256="b" * 64,
        corpus_id="rg",
    ) == [document]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_concurrent_retry_of_same_operation_is_idempotent(disposable_mongo):
    service = AcceptanceService(disposable_mongo, bounded_executor=run_bounded)
    scope, document, _ = await create_reviewable(service.repository)
    request = command("t1", document, operation_id="one-command")
    results = await asyncio.gather(
        service.accept(request), service.accept(request), return_exceptions=True
    )
    assert all(isinstance(result, dict) for result in results), results
    assert results[0] == results[1]
    assert (
        len(
            [
                item
                for item in await service.repository.items_for("t1", scope)
                if item.type == "accepted"
            ]
        )
        == 1
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_concurrent_finalization_after_audit_is_idempotent(
    disposable_mongo,
    monkeypatch,
):
    service = AcceptanceService(disposable_mongo, bounded_executor=run_bounded)
    scope, document, _ = await create_reviewable(service.repository)
    request = command("t1", document, operation_id="same-finalization")

    def stop_after_audit(step):
        if step == "audit_written":
            raise injected_failure

    injected_failure = RuntimeError("pause after durable audit")
    with pytest.raises(RuntimeError) as failure:
        await service.accept(request, after_step=stop_after_audit)
    assert failure.value is injected_failure

    original_update = service.repository.threads.update_one
    both_ready = asyncio.Event()
    arrivals = 0

    async def synchronize_status_change(query, update, *args, **kwargs):
        nonlocal arrivals
        if (
            query.get("status") == "needs_review"
            and update.get("$set", {}).get("status") == "accepted"
        ):
            arrivals += 1
            if arrivals == 2:
                both_ready.set()
            await asyncio.wait_for(both_ready.wait(), timeout=5)
        return await original_update(query, update, *args, **kwargs)

    monkeypatch.setattr(
        service.repository.threads, "update_one", synchronize_status_change
    )
    results = await asyncio.gather(
        service.recover(request.operation_id, scope),
        service.recover(request.operation_id, scope),
    )
    assert arrivals == 2
    assert results[0] == results[1]
    assert (await service.repository.get("t1", scope)).status == "accepted"
    assert (await service.operations.find_one({"_id": request.operation_id}))[
        "state"
    ] == "complete"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_identical_retry_survives_stale_first_operation_read(
    disposable_mongo,
    monkeypatch,
):
    service = AcceptanceService(disposable_mongo, bounded_executor=run_bounded)
    _, document, _ = await create_reviewable(service.repository)
    request = command("t1", document, operation_id="stale-first-read")
    expected = await service.accept(request)
    original_find = service.operations.find_one
    calls = 0

    async def miss_once(query, *args, **kwargs):
        nonlocal calls
        calls += 1
        if calls == 1:
            return None
        return await original_find(query, *args, **kwargs)

    monkeypatch.setattr(service.operations, "find_one", miss_once)
    assert await service.accept(request) == expected
    assert calls >= 2


@pytest.mark.integration
@pytest.mark.asyncio
async def test_candidate_cap_is_explicit_and_scope_is_exact(disposable_mongo):
    service = AcceptanceService(disposable_mongo, bounded_executor=run_bounded)
    first, second, _, _ = sample_refs()
    await create_reviewable(service.repository, thread_id="t1", docs=(first,))
    await create_reviewable(service.repository, thread_id="t2", docs=(second,))
    await service.accept(command("t1", first, operation_id="accept-1"))
    await service.accept(command("t2", second, operation_id="accept-2"))
    with pytest.raises(CandidateLimitExceeded) as rejection:
        await service.eligible_document_refs(
            project_id="rg",
            branch="main",
            task="annotation",
            snapshot_sha256="b" * 64,
            corpus_id="rg",
            limit=1,
        )
    assert rejection.value.code == "thread.acceptance.candidates_exceeded"
    assert set(
        await service.eligible_document_refs(
            project_id="rg",
            branch="main",
            task="annotation",
            snapshot_sha256="b" * 64,
            corpus_id="rg",
            limit=2,
        )
    ) == {first, second}
    assert (
        await service.eligible_document_refs(
            project_id="other",
            branch="main",
            task="annotation",
            snapshot_sha256="b" * 64,
            corpus_id="rg",
            limit=2,
        )
        == []
    )


@pytest.mark.integration
@pytest.mark.asyncio
@pytest.mark.parametrize("damage", ["deleted", "wrong_provenance"])
async def test_recovery_detects_missing_or_corrupt_slot_after_status(
    disposable_mongo,
    damage,
):
    service = AcceptanceService(disposable_mongo, bounded_executor=run_bounded)
    scope, document, _ = await create_reviewable(service.repository)
    request = command("t1", document, operation_id="verify-slot")

    def crash(step):
        if step == "status_accepted":
            raise RuntimeError("stop")

    with pytest.raises(RuntimeError):
        await service.accept(request, after_step=crash)
    slot = await service.slots.find_one({})
    if damage == "deleted":
        await service.slots.delete_one({"_id": slot["_id"]})
    else:
        await service.slots.update_one(
            {"_id": slot["_id"]},
            {
                "$set": {
                    "current.provenance.operation_id": "different-operation",
                }
            },
        )
    with pytest.raises(AcceptanceConflict):
        await service.recover("verify-slot", scope)
    assert (await service.operations.find_one({"_id": "verify-slot"}))[
        "state"
    ] == "prepared"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_recovery_and_item_reads_are_bounded(disposable_mongo):
    service = AcceptanceService(disposable_mongo, bounded_executor=run_bounded)
    scope, first, _ = await create_reviewable(service.repository, thread_id="t1")
    _, second, _, _ = sample_refs()
    await create_reviewable(service.repository, thread_id="t2", docs=(second,))

    def stop(step):
        if step == "prepared":
            raise RuntimeError("stop")

    for thread_id, document in (("t1", first), ("t2", second)):
        with pytest.raises(RuntimeError):
            await service.accept(
                command(thread_id, document, operation_id=f"op-{thread_id}"),
                after_step=stop,
            )
    assert len(await service.recover_pending(scope, limit=1)) == 1
    assert len(await service.recover_pending(scope, limit=1)) == 1
    assert await service.recover_pending(scope, limit=1) == []
    page = await service.repository.items_for("t1", scope, limit=2)
    assert len(page) == 2
    next_page = await service.repository.items_for(
        "t1", scope, after_sequence=page[-1].sequence, limit=2
    )
    assert len(next_page) == 2
