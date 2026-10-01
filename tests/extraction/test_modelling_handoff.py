"""An extraction exception forks a pinned, reviewable Mode A thread."""

from __future__ import annotations

from tests.support.modelling import (
    modelling_evidence,
    modelling_instruction,
    modelling_scope,
)

from datamodel_workflow.threads.repository import AuditItem
from datamodel_workflow.threads.modelling import ModellingTurnSelection
from datamodel_workflow.threads.queue import QueueSchedule

from collections.abc import AsyncIterator

import pytest
import pytest_asyncio
from fastapi import FastAPI, Header, HTTPException
from httpx import ASGITransport, AsyncClient

from datamodel_workflow.auth import get_authorized_user
from datamodel_workflow.extraction.candidate import prepare_candidate
from datamodel_workflow.extraction.prepared import prepare_extraction
from datamodel_workflow.generation.context import CompletionSelection
from datamodel_workflow.core.errors import IntegrityViolation
from datamodel_workflow.generation.modelling import prepare_modelling
from datamodel_workflow.generation.prompts import bundled_modelling_prompt
from datamodel_workflow.routes.thread_continuation import create_continuation_router
from datamodel_workflow.routes.thread_contracts import thread_scope_dependency
from datamodel_workflow.threads.models import ThreadCreate
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.threads.extraction_handoff import extraction_exception_context
from datamodel_workflow.threads.extraction import review_extraction
from datamodel_workflow.threads.pilots import ExtractionPilots
from datamodel_workflow.threads.modelling import (
    bind_modelling_turn,
    enqueue_modelling,
    modelling_context,
)
from datamodel_workflow.threads.prepared import make_attempt
from datamodel_workflow.threads.config import WorkerPolicy
from datamodel_workflow.threads.repository import ThreadRepository
from datamodel_workflow.threads.records import ThreadRecord, stored_item
from datamodel_workflow.threads.service import ThreadService
from tests.support.extraction import (
    PROMPT,
    SOURCE,
    extraction_contract,
    extraction_source,
)
from tests.support.modelling import SOURCE as MODEL_SOURCE, modelling_inputs

pytest_plugins = ("tests.support.mongo",)

SCOPE = ThreadScope(project_id="test", owner_id="reviewer")
EVIDENCE = {
    "subject_iri": "https://example.test/alice",
    "predicate_iri": "http://www.w3.org/1999/02/22-rdf-syntax-ns#type",
    "object": {"kind": "uri", "value": "https://example.test/Person"},
    "source_id": "record-1",
    "segment_id": "whole",
    "start": 0,
    "end": 5,
    "quote": "Alice",
    "basis": "explicit",
}


async def _replace_saved_output(repository, source, content):
    """Record a complete current output and its exact blob/hash for a rule fixture."""
    original = await repository.item_for(source, source.current_draft.item_id)
    document = original.storage_document()
    document["body"] = {**original.body.model_dump(mode="json"), "content": content}
    frozen = await repository.storage.freeze(stored_item(document))
    await repository.items.replace_one({"_id": original.storage_id}, frozen)


@pytest_asyncio.fixture
async def handoff(
    disposable_mongo,
) -> AsyncIterator[tuple[AsyncClient, ThreadService, object, ThreadRecord]]:
    repository = ThreadRepository(disposable_mongo)
    service = ThreadService(repository, object(), policy=WorkerPolicy())
    source = extraction_source()
    candidate = prepare_candidate(
        prompt_source=SOURCE,
        prompt_text=PROMPT,
        contract=extraction_contract(),
    )
    prepared = prepare_extraction(
        candidate,
        source=source,
        intent="Extract named people.",
        selection=CompletionSelection(provider="test", model="test"),
    )
    created = await repository.create(
        ThreadCreate(
            **SCOPE.model_dump(),
            thread_id="extract-source",
            task="extraction",
            branch="main",
            documents=(source.document,),
            initial_message=prepared.intent,
            initial_status="needs_input",
        )
    )
    await service.queue.enqueue(
        "extract-source",
        SCOPE,
        make_attempt(prepared, ("extract-source:initial",)),
        prepared,
        created.revision,
        schedule=QueueSchedule(policy=service.policy),
    )
    claimed = await service.queue.claim()
    assert claimed is not None
    content = {
        "kind": "extraction",
        "schema_version": 1,
        "status": "proposed",
        "candidate_sha256": candidate.candidate_sha256,
        "run_input_sha256": prepared.input_sha256,
        "proposal": {
            "summary": "Alice is identified as a person.",
            "abox": "<https://example.test/alice> a <https://example.test/Person> .",
            "evidence": [EVIDENCE],
        },
        "report": {"valid": True, "issues": []},
        "checker_report": None,
        "unassessed_cqs": [],
        "interpretation_present": False,
        "turns": [],
    }
    assert await service.queue.finish(claimed, content, valid=True)
    current = await repository.get("extract-source", SCOPE)

    async def factory():
        return service

    async def check_branch(branch: str):
        if branch != "main":
            raise HTTPException(403, "branch access denied")

    async def identity(x_test_owner: str = Header("reviewer")):
        return {"_id": x_test_owner}

    app = FastAPI()
    app.dependency_overrides[get_authorized_user] = identity
    app.include_router(
        create_continuation_router(
            scope=thread_scope_dependency(project_id="test"),
            service_factory=factory,
            check_branch=check_branch,
        ),
        prefix="/api/threads",
    )
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        yield client, service, disposable_mongo, current


def request(source: ThreadRecord, **changes: object) -> dict:
    return {
        "expected_revision": source.revision,
        "new_thread_id": "model-target",
        "draft_item_id": source.current_draft.item_id,
        "draft_revision": source.current_draft.revision,
        "evidence_index": 0,
        "reason": "The source calls Alice a person; review whether Person belongs in the model.",
        **changes,
    }


@pytest.mark.integration
@pytest.mark.asyncio
async def test_exception_forks_pinned_source_and_survives_retry_after_edits(handoff):
    client, service, db, source = handoff
    body = request(source)
    created = await client.post(
        "/api/threads/extract-source/modelling-exception", json=body
    )
    assert created.status_code == 201, created.text
    target = created.json()
    assert target["task"] == "datamodel"
    assert target["status"] == "needs_input"
    assert target["branch"] == "main"
    assert target["owner_id"] == "reviewer"
    assert target["documents"] == [
        doc.model_dump(mode="json") for doc in source.documents
    ]
    assert target["continuation_incomplete"] is False
    assert target["current_attempt_id"] is None
    assert target["current_draft"] is None
    assert target.get("work") is None

    carry = await db.thread_items.find_one(
        {"thread_id": "model-target", "type": "carry_forward"}
    )
    assert carry is not None
    context = carry["body"]["context"]
    exception = context["extraction_exception"]
    assert body["reason"] in str(exception)
    assert EVIDENCE["quote"] in str(exception)
    assert source.current_attempt_id in str(exception)
    assert source.current_draft.item_id in str(exception)
    assert source.documents[0].revision in str(exception)
    saved_draft = await service.repository.item_for(
        source, source.current_draft.item_id
    )
    assert exception["candidate_sha256"] == saved_draft.body.content.candidate_sha256
    assert exception["observed_report"]["valid"] is True
    assert exception["authority"] == "draft"
    assert exception["release_authorized"] is False
    assert context["source_refs"] == [
        doc.model_dump(mode="json") for doc in source.documents
    ]
    assert await db.accepted_results.count_documents({}) == 0

    turn = await modelling_context(
        service,
        "model-target",
        SCOPE,
        ModellingTurnSelection(
            expected_revision=target["revision"],
            intent_item_id="model-target:initial",
            prior_draft_item_id=None,
        ),
    )
    assert turn.intent == body["reason"]
    assert turn.prior is None
    assert turn.correction is not None
    assert EVIDENCE["quote"] in turn.correction
    assert '"validation"' in turn.correction
    assert '"valid": true' in turn.correction

    before = await client.get("/api/threads/model-target/continuation-preview")
    assert before.status_code == 200
    compact = await client.post(
        "/api/threads/model-target/compact",
        json={
            "expected_revision": target["revision"],
            "operation_id": "model-target-compact",
        },
    )
    assert compact.status_code == 200, compact.text
    assert (
        await client.get("/api/threads/model-target/continuation-preview")
    ).json() == before.json()
    target = compact.json()

    # The exact completed operation replays after either thread has moved on.
    repository = service.repository
    await repository.record_item(
        "extract-source",
        SCOPE,
        expected_revision=source.revision,
        item=AuditItem(
            item_id="later-source-note",
            kind="user_message",
            body={"text": "A later observation."},
        ),
    )
    await repository.record_item(
        "model-target",
        SCOPE,
        expected_revision=target["revision"],
        item=AuditItem(
            item_id="later-target-note",
            kind="user_message",
            body={"text": "Add dates."},
        ),
    )
    replay = await client.post(
        "/api/threads/extract-source/modelling-exception", json=body
    )
    assert replay.status_code == 201, replay.text
    assert replay.json()["revision"] == target["revision"] + 1
    assert (
        await db.thread_items.count_documents(
            {"thread_id": "model-target", "type": "carry_forward"}
        )
        == 1
    )
    assert (
        await client.post(
            "/api/threads/extract-source/modelling-exception",
            json={
                **body,
                "reason": "A different reason",
            },
        )
    ).status_code == 409

    prepared = prepare_modelling(
        modelling_inputs(
            scope=modelling_scope(project_id="test", branch="main"),
            evidence=modelling_evidence(sources=(extraction_source(),)),
            instruction=modelling_instruction(intent=turn.intent),
        ),
        prompt_yaml=bundled_modelling_prompt(),
        source=MODEL_SOURCE,
    )
    queued = await enqueue_modelling(
        service,
        "model-target",
        SCOPE,
        prepared=bind_modelling_turn(
            prepared, correction=turn.correction, prior=turn.prior
        ),
        expected_revision=replay.json()["revision"],
        intent_item_id="model-target:initial",
    )
    assert (
        await repository.prepared_for(queued)
    ).inputs.instruction.correction == turn.correction
    assert queued.status == "queued"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_exception_rejects_stale_and_cross_scope_inputs(handoff):
    client, _service, db, source = handoff
    body = request(source)
    assert (
        await client.post(
            "/api/threads/extract-source/modelling-exception",
            json={
                **body,
                "expected_revision": source.revision - 1,
            },
        )
    ).status_code == 409
    assert (
        await client.post(
            "/api/threads/extract-source/modelling-exception",
            json=body,
            headers={"x-test-owner": "other"},
        )
    ).status_code == 404
    for change in (
        {"draft_item_id": "wrong"},
        {"draft_revision": 2},
        {"evidence_index": 1},
    ):
        response = await client.post(
            "/api/threads/extract-source/modelling-exception", json={**body, **change}
        )
        assert response.status_code in {409, 422}, response.text
    assert await db.threads.count_documents({"task": "datamodel"}) == 0


@pytest.mark.integration
@pytest.mark.asyncio
async def test_exception_requires_project_and_branch_access(handoff):
    client, service, db, source = handoff

    async def factory():
        return service

    async def branch(_branch: str):
        return None

    app = FastAPI()
    app.dependency_overrides[get_authorized_user] = lambda: {"_id": "reviewer"}
    app.include_router(
        create_continuation_router(
            scope=thread_scope_dependency(project_id="other-project"),
            service_factory=factory,
            check_branch=branch,
        ),
        prefix="/api/threads",
    )
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as other:
        response = await other.post(
            "/api/threads/extract-source/modelling-exception", json=request(source)
        )
    assert response.status_code == 404

    await db.threads.update_one(
        {"_id": "extract-source"}, {"$set": {"branch": "restricted"}}
    )
    denied = await client.post(
        "/api/threads/extract-source/modelling-exception", json=request(source)
    )
    assert denied.status_code == 403
    assert await db.threads.count_documents({"task": "datamodel"}) == 0


@pytest.mark.integration
@pytest.mark.asyncio
@pytest.mark.parametrize(
    "damage",
    [
        "missing_proposal",
        "provider_failure",
        "invalid_span",
        "candidate",
        "run",
        "attempt",
        "draft_kind",
        "attempt_kind",
    ],
)
async def test_exception_requires_a_consistent_saved_proposal(handoff, damage):
    client, service, db, source = handoff
    draft_filter = {
        "thread_id": "extract-source",
        "item_id": source.current_draft.item_id,
    }
    draft = await service.repository.item_for(source, source.current_draft.item_id)
    content = draft.body.content.model_dump(mode="json")
    if damage == "missing_proposal":
        content["proposal"] = None
        update = {}
    elif damage == "provider_failure":
        content["proposal"] = None
        content["report"]["valid"] = False
        update = {}
    elif damage == "invalid_span":
        content["proposal"]["evidence"][0]["quote"] = "Bob"
        update = {}
    elif damage == "candidate":
        content["candidate_sha256"] = "0" * 64
        update = {}
    elif damage == "run":
        content["run_input_sha256"] = "0" * 64
        update = {}
    elif damage == "attempt":
        update = {"body.attempt_id": "wrong"}
    elif damage == "draft_kind":
        update = {"type": "status"}
    else:
        await db.thread_items.update_one(
            {
                "thread_id": "extract-source",
                "item_id": source.current_attempt_id,
            },
            {"$set": {"type": "status"}},
        )
        update = {}
    if update:
        await db.thread_items.update_one(draft_filter, {"$set": update})
    elif damage in {
        "missing_proposal",
        "provider_failure",
        "invalid_span",
        "candidate",
        "run",
    }:
        await _replace_saved_output(service.repository, source, content)
    response = await client.post(
        "/api/threads/extract-source/modelling-exception", json=request(source)
    )
    expected = 422 if damage in {"missing_proposal", "provider_failure"} else 500
    assert response.status_code == expected, response.text
    if expected == 500:
        assert response.json()["detail"]["code"] == "integrity_violation"
    else:
        assert (
            response.json()["detail"]["code"]
            == "thread.extraction.handoff_evidence_invalid"
        )
    assert await db.threads.count_documents({"task": "datamodel"}) == 0


@pytest.mark.integration
@pytest.mark.asyncio
async def test_pilot_does_not_invent_a_decision_for_a_corrupted_review(handoff):
    _, service, db, source = handoff
    draft = await service.repository.item_for(source, source.current_draft.item_id)
    candidate_sha256 = draft.body.content.candidate_sha256
    pilots = ExtractionPilots(db)
    initial = await pilots.register(
        source.thread_id,
        SCOPE,
        pilot_id="review-facts",
        expected_revision=source.revision,
        candidate_sha256=candidate_sha256,
    )
    assert initial["counts"] == {"needs_review": 1}
    reviewed = await review_extraction(
        service,
        source.thread_id,
        SCOPE,
        expected_revision=source.revision,
        draft_item_id=source.current_draft.item_id,
        draft_revision=source.current_draft.revision,
        decision="reviewed",
    )
    facts = await pilots.get(source.thread_id, "review-facts", SCOPE)
    assert facts["counts"] == {"reviewed": 1}
    assert facts["release_authorized"] is False
    receipt = await service.repository.extraction_review_item(
        reviewed,
        source.current_draft.item_id,
    )
    await db.thread_items.update_one(
        {"_id": receipt.storage_id},
        {"$set": {"body.decision": "pending"}},
    )
    with pytest.raises(IntegrityViolation) as rejected:
        await pilots.get(source.thread_id, "review-facts", SCOPE)
    assert rejected.value.code == "integrity_violation"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_exception_recovers_reservation_without_recomputing_source(
    handoff, monkeypatch
):
    client, service, db, source = handoff
    body = request(source)
    original = service.repository.record_item
    interrupted = False

    async def crash_once(thread_id, scope, *, item, **kwargs):
        nonlocal interrupted
        if item.kind == "carry_forward" and not interrupted:
            interrupted = True
            raise RuntimeError("lost response after target reservation")
        return await original(thread_id, scope, item=item, **kwargs)

    monkeypatch.setattr(service.repository, "record_item", crash_once)
    failed = await client.post(
        "/api/threads/extract-source/modelling-exception", json=body
    )
    assert failed.status_code == 500, failed.text
    assert failed.json()["detail"]["code"] == "internal_error"
    assert "lost response" not in failed.text
    pending = await db.threads.find_one({"_id": "model-target"})
    assert pending["continuation_pending"]["extraction_exception"]
    assert pending["status"] == "queued"
    await original(
        "extract-source",
        SCOPE,
        item=AuditItem(
            item_id="post-reservation-note",
            kind="user_message",
            body={"text": "New source note after reservation."},
        ),
        expected_revision=source.revision,
    )
    monkeypatch.setattr(service.repository, "record_item", original)
    replay = await client.post(
        "/api/threads/extract-source/modelling-exception", json=body
    )
    assert replay.status_code == 201, replay.text
    assert replay.json()["status"] == "needs_input"
    assert (await db.threads.find_one({"_id": "model-target"})).get(
        "continuation_pending"
    ) is None
    assert (
        await db.thread_items.count_documents(
            {"thread_id": "model-target", "type": "carry_forward"}
        )
        == 1
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_exception_recovers_after_audit_before_pending_clear(
    handoff, monkeypatch
):
    client, service, db, source = handoff
    body = request(source)
    collection = service.repository.threads
    original = collection.update_one
    interrupted = False

    async def crash_once(filter_, update, *args, **kwargs):
        nonlocal interrupted
        if (
            "$unset" in update
            and "continuation_pending" in update["$unset"]
            and not interrupted
        ):
            interrupted = True
            raise RuntimeError("lost response after carry audit")
        return await original(filter_, update, *args, **kwargs)

    monkeypatch.setattr(collection, "update_one", crash_once)
    failed = await client.post(
        "/api/threads/extract-source/modelling-exception", json=body
    )
    assert failed.status_code == 500, failed.text
    assert failed.json()["detail"]["code"] == "internal_error"
    assert "lost response" not in failed.text
    assert (
        await db.thread_items.count_documents(
            {"thread_id": "model-target", "type": "carry_forward"}
        )
        == 1
    )
    assert (await db.threads.find_one({"_id": "model-target"}))["continuation_pending"]
    monkeypatch.setattr(collection, "update_one", original)
    replay = await client.post(
        "/api/threads/extract-source/modelling-exception", json=body
    )
    assert replay.status_code == 201, replay.text
    assert replay.json()["continuation_incomplete"] is False
    assert (await db.threads.find_one({"_id": "model-target"})).get(
        "continuation_pending"
    ) is None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_racing_target_reservation_checks_selected_evidence(handoff, monkeypatch):
    client, service, db, source = handoff
    second = {**EVIDENCE, "start": 11, "end": 17, "quote": "person"}
    draft = await service.repository.item_for(source, source.current_draft.item_id)
    content = draft.body.content.model_dump(mode="json")
    content["proposal"]["evidence"].append(second)
    await _replace_saved_output(service.repository, source, content)
    repository = service.repository
    original = repository.create
    raced = False

    async def create_racing_target(requested, *, continuation=None):
        nonlocal raced
        if continuation is not None and not raced:
            raced = True
            alternate, alternate_context = await extraction_exception_context(
                repository,
                source,
                SCOPE,
                new_thread_id="model-target",
                draft_item_id=source.current_draft.item_id,
                draft_revision=1,
                evidence_index=1,
                reason=request(source)["reason"],
            )
            await original(
                alternate,
                continuation=(
                    "extract-source",
                    source.revision,
                    alternate_context,
                ),
            )
        return await original(requested, continuation=continuation)

    monkeypatch.setattr(repository, "create", create_racing_target)
    response = await client.post(
        "/api/threads/extract-source/modelling-exception", json=request(source)
    )
    assert response.status_code == 409, response.text
    pending = await db.threads.find_one({"_id": "model-target"})
    assert (
        pending["continuation_pending"]["extraction_exception"]["evidence_index"] == 1
    )
    assert (
        await db.thread_items.count_documents(
            {"thread_id": "model-target", "type": "carry_forward"}
        )
        == 0
    )
