"""The draft pilot accepts only saved owner intent and a server candidate."""

from __future__ import annotations

from datamodel_workflow.threads.queue import QueueSchedule

from datamodel_workflow.core.errors import ResourceNotFound

from typing import Any

import pytest
from fastapi import FastAPI, Header, HTTPException
from httpx import ASGITransport, AsyncClient

from datamodel_workflow.auth import get_authorized_user
from datamodel_workflow.connections.models import ConnectionUnavailable
from datamodel_workflow.corpus.config import CorpusPolicy
from datamodel_workflow.extraction.candidate import prepare_candidate
from datamodel_workflow.extraction.prepared import prepare_extraction
from datamodel_workflow.generation.context import CompletionSelection
from datamodel_workflow.routes.thread_contracts import thread_scope_dependency
from datamodel_workflow.routes.thread_extraction import create_extraction_router
from datamodel_workflow.runtime.inputs import source_document
from datamodel_workflow.core.text_references import document_reference
from datamodel_workflow.threads.models import ModellingDraftRef, ThreadCreate
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.threads.pilots import ExtractionPilots
from datamodel_workflow.threads.config import WorkerPolicy
from datamodel_workflow.threads.prepared import make_attempt
from datamodel_workflow.threads.repository import ThreadRepository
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
SELECTION = {"provider": "test", "model": "test"}


@pytest.mark.integration
@pytest.mark.asyncio
async def test_bound_saved_draft_is_used_for_candidate_and_pilot(disposable_mongo):
    repository = ThreadRepository(disposable_mongo)
    service = ThreadService(repository, object(), policy=WorkerPolicy())
    draft = ModellingDraftRef(
        model_thread_id="model-1", draft_item_id="draft-1", draft_revision=1
    )
    source = extraction_source()
    thread = await repository.create(
        ThreadCreate(
            **SCOPE.model_dump(),
            thread_id="saved-pilot",
            task="extraction",
            branch="main",
            documents=(source.document,),
            initial_message="Extract named people.",
            initial_status="needs_input",
            model_draft=draft,
        )
    )
    selected = prepare_candidate(
        prompt_source=SOURCE,
        prompt_text=PROMPT,
        contract=extraction_contract(),
        model_draft=draft,
    )
    calls: list[ModellingDraftRef] = []

    async def saved_candidate(_service, _scope, requested, branch):
        assert branch == "main"
        calls.append(requested)
        return selected

    async def configured_candidate(_scope):
        pytest.fail("bound draft must not fall back to configured candidate")

    async def factory():
        return service

    async def branch(_value):
        return None

    async def prepare_run(
        _scope, candidate, _document_id, intent, selection, *, output_choice=None
    ):
        return prepare_extraction(
            candidate, source=source, intent=intent, selection=selection
        )

    app = FastAPI()
    app.dependency_overrides[get_authorized_user] = lambda: {"_id": "reviewer"}
    app.include_router(
        create_extraction_router(
            scope=thread_scope_dependency(project_id="test"),
            service_factory=factory,
            check_branch=branch,
            candidate_factory=configured_candidate,
            saved_candidate_factory=saved_candidate,
            prepare_run=prepare_run,
        ),
        prefix="/api/threads",
    )
    registration = {
        "pilot_id": "saved-1",
        "expected_revision": thread.revision,
        "candidate_sha256": selected.candidate_sha256,
    }
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        created = await client.post(
            "/api/threads/saved-pilot/pilots", json=registration
        )
        assert created.status_code == 201, created.text
        assert created.json()["model_draft"] == draft.model_dump(mode="json")
        assert (
            await client.post("/api/threads/saved-pilot/pilots", json=registration)
        ).status_code == 201
        wrong = await client.post(
            "/api/threads/saved-pilot/pilots",
            json={
                **registration,
                "model_draft": {**draft.model_dump(mode="json"), "draft_revision": 2},
            },
        )
        assert wrong.status_code == 409
        assert calls == [draft]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_revoked_connection_allows_new_extraction_attempt_without_draft(
    disposable_mongo,
):
    repository = ThreadRepository(disposable_mongo)
    service = ThreadService(repository, object(), policy=WorkerPolicy())
    candidate = prepare_candidate(
        prompt_source=SOURCE,
        prompt_text=PROMPT,
        contract=extraction_contract(),
    )
    source = extraction_source()
    thread = await repository.create(
        ThreadCreate(
            **SCOPE.model_dump(),
            thread_id="revoked-extraction",
            task="extraction",
            branch="main",
            documents=(source.document,),
            initial_message="Extract people.",
            initial_status="needs_input",
        )
    )

    async def prepare_run(
        _scope, selected, _document_id, intent, selection, *, output_choice=None
    ):
        return prepare_extraction(
            selected, source=source, intent=intent, selection=selection
        )

    async def service_factory():
        return service

    async def check_branch(_branch):
        return None

    async def candidate_factory(_scope):
        return candidate

    app = FastAPI()
    app.dependency_overrides[get_authorized_user] = lambda: {"_id": "reviewer"}
    app.include_router(
        create_extraction_router(
            scope=thread_scope_dependency(
                project_id="test",
                corpus_policy=CorpusPolicy(read_user_ids=("reviewer",)),
            ),
            service_factory=service_factory,
            check_branch=check_branch,
            candidate_factory=candidate_factory,
            prepare_run=prepare_run,
        ),
        prefix="/api/threads",
    )
    body = {
        "expected_revision": thread.revision,
        "document_id": "record-1",
        "intent_item_id": "revoked-extraction:initial",
        "candidate_sha256": candidate.candidate_sha256,
        "selection": {
            "provider": "openai",
            "model": "same-model",
            "connection_id": "revoked-key",
        },
    }
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        first = await client.post("/api/threads/revoked-extraction/extract", json=body)
        assert first.status_code == 202, first.text
        old_attempt = first.json()["thread"]["current_attempt_id"]
        claimed = await service.queue.claim()
        assert claimed is not None

        async def unavailable(_payload, _owner):
            raise ConnectionUnavailable(
                "connection_unavailable", code="connection.unavailable"
            )

        await ThreadWorker(service.queue, unavailable, policy=service.policy)._execute(
            claimed
        )
        failed = await repository.get("revoked-extraction", SCOPE)
        assert failed.status == "needs_input" and failed.current_draft is None
        assert failed.work.last_error == "connection_unavailable"
        second = await client.post(
            "/api/threads/revoked-extraction/extract",
            json={
                **body,
                "expected_revision": failed.revision,
                "selection": SELECTION,
            },
        )
        assert second.status_code == 202, second.text
        assert second.json()["thread"]["current_attempt_id"] != old_attempt
    attempts = await disposable_mongo.thread_items.find(
        {
            "thread_id": "revoked-extraction",
            "type": "attempt",
        }
    ).to_list(None)
    assert len(attempts) == 2
    assert {item["body"]["connection_id"] for item in attempts} == {
        "revoked-key",
        "installation",
    }


@pytest.mark.integration
@pytest.mark.asyncio
async def test_extraction_route_pins_owner_candidate_and_reviews_only_draft(
    disposable_mongo,
):
    repository = ThreadRepository(disposable_mongo)
    service = ThreadService(repository, object(), policy=WorkerPolicy())
    candidate = prepare_candidate(
        prompt_source=SOURCE,
        prompt_text=PROMPT,
        contract=extraction_contract(),
    )
    source = extraction_source()
    thread = await repository.create(
        ThreadCreate(
            **SCOPE.model_dump(),
            thread_id="pilot",
            task="extraction",
            branch="main",
            documents=(source.document,),
            initial_message="Extract named people.",
            initial_status="needs_input",
        )
    )
    calls: list[str] = []
    changed_source = False

    async def identity(x_test_owner: str = Header("reviewer")) -> dict[str, Any]:
        return {"_id": x_test_owner}

    async def candidate_factory(_scope: ThreadScope):
        calls.append("candidate")
        return candidate

    async def prepare_run(
        _scope: ThreadScope,
        selected,
        document_id: str,
        intent: str,
        selection: CompletionSelection,
        *,
        output_choice=None,
    ):
        nonlocal changed_source
        assert document_id == source.document.document_id
        assert selected is candidate
        selected_source = source
        if changed_source:
            revised = document_reference(
                project_id="test",
                corpus_id="records",
                document_id="record-1",
                revision="2",
                text=source.text,
            )
            selected_source = source_document(revised, (source.text,))
        return prepare_extraction(
            selected,
            source=selected_source,
            intent=intent,
            selection=selection,
        )

    async def service_factory() -> ThreadService:
        calls.append("service")
        return service

    async def check_branch(branch: str) -> None:
        assert branch == "main"

    app = FastAPI()
    app.dependency_overrides[get_authorized_user] = identity
    app.include_router(
        create_extraction_router(
            scope=thread_scope_dependency(
                project_id="test",
                corpus_policy=CorpusPolicy(read_user_ids=("reviewer",)),
            ),
            service_factory=service_factory,
            check_branch=check_branch,
            candidate_factory=candidate_factory,
            prepare_run=prepare_run,
        ),
        prefix="/api/threads",
    )
    body = {
        "expected_revision": thread.revision,
        "document_id": "record-1",
        "intent_item_id": "pilot:initial",
        "candidate_sha256": candidate.candidate_sha256,
        "selection": SELECTION,
    }
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        denied = await client.get(
            "/api/threads/extraction-candidate", headers={"x-test-owner": "stranger"}
        )
        assert denied.status_code == 403 and calls == []
        summary = await client.get("/api/threads/extraction-candidate")
        assert summary.status_code == 200
        assert summary.json()["candidate_sha256"] == candidate.candidate_sha256
        assert summary.json()["authority"] == "draft"
        assert summary.json()["cq_count"] == 1
        registration = {
            "pilot_id": "pilot-round-1",
            "expected_revision": thread.revision,
            "candidate_sha256": candidate.candidate_sha256,
        }
        assert (
            await client.post(
                "/api/threads/pilot/pilots",
                json={
                    **registration,
                    "candidate_sha256": "0" * 64,
                },
            )
        ).status_code == 409
        enrolled = await client.post("/api/threads/pilot/pilots", json=registration)
        assert enrolled.status_code == 201, enrolled.text
        assert enrolled.json()["total"] == 1
        assert enrolled.json()["members"][0]["status"] == "missing"
        assert enrolled.json()["counts"] == {"missing": 1}
        assert enrolled.json()["created_at"].endswith("+00:00")
        assert enrolled.json()["release_authorized"] is False
        assert (await client.get("/api/threads/pilot/pilots")).json()["items"][0][
            "pilot_id"
        ] == "pilot-round-1"
        assert (
            await client.get(
                "/api/threads/pilot/pilots/pilot-round-1",
                headers={"x-test-owner": "stranger"},
            )
        ).status_code == 403
        forged = await client.post(
            "/api/threads/pilot/extract",
            json={
                **body,
                "candidate_sha256": "0" * 64,
            },
        )
        assert forged.status_code == 409
        foreign = await client.post(
            "/api/threads/pilot/extract",
            json=body,
            headers={"x-test-owner": "stranger"},
        )
        assert foreign.status_code == 403
        changed_source = True
        assert (
            await client.post("/api/threads/pilot/extract", json=body)
        ).status_code == 409
        changed_source = False
        queued = await client.post("/api/threads/pilot/extract", json=body)
        assert queued.status_code == 202, queued.text
        assert queued.json()["thread"]["status"] == "queued"
        assert queued.json()["release_authorized"] is False
        assert (
            await client.post("/api/threads/pilot/extract", json=body)
        ).status_code == 409

        stored = await repository.get("pilot", SCOPE)
        attempt = await repository.items.find_one(
            {
                "thread_id": "pilot",
                "item_id": stored.current_attempt_id,
            }
        )
        assert attempt["body"]["intent_item_ids"] == ["pilot:initial"]
        assert attempt["body"]["documents"] == [source.document.model_dump(mode="json")]
        claimed = await service.queue.claim()
        assert claimed is not None
        assert await service.queue.finish(
            claimed,
            {
                "kind": "extraction",
                "candidate_sha256": candidate.candidate_sha256,
                "run_input_sha256": (
                    await repository.prepared_for(claimed)
                ).input_sha256,
                "report": {"valid": True},
                "schema_version": 1,
                "status": "proposed",
                "proposal": None,
                "checker_report": None,
                "unassessed_cqs": [],
                "interpretation_present": False,
                "turns": [],
            },
            valid=True,
        )
        pending = await repository.get("pilot", SCOPE)
        review = {
            "expected_revision": pending.revision,
            "draft_item_id": pending.current_draft.item_id,
            "draft_revision": 1,
            "decision": "changes_requested",
        }
        reviewed = await client.post(
            "/api/threads/pilot/extraction-review", json=review
        )
        assert reviewed.status_code == 200, reviewed.text
        assert reviewed.json()["thread"]["status"] == "needs_input"
        assert reviewed.json()["authority"] == "draft"
        assert reviewed.json()["release_authorized"] is False
        assert (
            await client.post("/api/threads/pilot/extraction-review", json=review)
        ).status_code == 409
        old_draft_id = review["draft_item_id"]
        rejection = await client.post(
            "/api/threads/pilot/extract",
            json={
                **body,
                "expected_revision": reviewed.json()["thread"]["revision"],
            },
        )
        assert rejection.status_code == 422, rejection.text
        assert (
            rejection.json()["detail"]["code"]
            == "thread.extraction.new_instruction_required"
        )
        correction = await repository.add_message(
            "pilot",
            SCOPE,
            "Extract people and their roles.",
            reviewed.json()["thread"]["revision"],
            item_id="correction-1",
        )
        current = await repository.get("pilot", SCOPE)
        next_run = await client.post(
            "/api/threads/pilot/extract",
            json={
                **body,
                "expected_revision": current.revision,
                "intent_item_id": correction.item_id,
            },
        )
        assert next_run.status_code == 202, next_run.text
        next_thread = next_run.json()["thread"]
        assert next_thread["current_attempt_id"] != stored.current_attempt_id
        old_draft = await repository.items.find_one(
            {"thread_id": "pilot", "item_id": old_draft_id}
        )
        assert (await repository.decode_item(old_draft)).body.content.model_dump(
            mode="json"
        )["candidate_sha256"] == candidate.candidate_sha256
        next_attempt = await repository.items.find_one(
            {
                "thread_id": "pilot",
                "item_id": next_thread["current_attempt_id"],
            }
        )
        assert next_attempt["body"]["intent_item_ids"] == ["correction-1"]
        assert (
            await repository.prepared_for(await repository.get("pilot", SCOPE))
        ).intent == "Extract people and their roles."
        claimed = await service.queue.claim()
        assert claimed is not None
        assert await service.queue.finish(
            claimed,
            {
                "kind": "extraction",
                "candidate_sha256": candidate.candidate_sha256,
                "run_input_sha256": (
                    await repository.prepared_for(claimed)
                ).input_sha256,
                "report": {"valid": True},
                "schema_version": 1,
                "status": "proposed",
                "proposal": None,
                "checker_report": None,
                "unassessed_cqs": [],
                "interpretation_present": False,
                "turns": [],
            },
            valid=True,
        )
        revised = await repository.get("pilot", SCOPE)
        final_review = await client.post(
            "/api/threads/pilot/extraction-review",
            json={
                "expected_revision": revised.revision,
                "draft_item_id": revised.current_draft.item_id,
                "draft_revision": 1,
                "decision": "reviewed",
            },
        )
        assert final_review.status_code == 200, final_review.text
        assert final_review.json()["thread"]["status"] == "accepted"
        facts = (await client.get("/api/threads/pilot/pilots/pilot-round-1")).json()
        assert facts["members"][0]["status"] == "reviewed"
        assert facts["counts"] == {"reviewed": 1}
        assert facts["members"][0]["review_item_id"]
        assert facts["release_authorized"] is False
        # A lost registration response replays the original frozen plan after
        # the thread has advanced; a new ID may register a new candidate later.
        assert (
            await client.post("/api/threads/pilot/pilots", json=registration)
        ).json() == facts

        later = await repository.create(
            ThreadCreate(
                **SCOPE.model_dump(),
                thread_id="pilot-later",
                task="extraction",
                branch="main",
                documents=(source.document,),
                initial_message="Try again.",
                initial_status="needs_input",
            )
        )
        later_prepared = prepare_extraction(
            candidate,
            source=source,
            intent="Try again.",
            selection=CompletionSelection.model_validate(SELECTION),
        )
        await service.queue.enqueue(
            "pilot-later",
            SCOPE,
            make_attempt(later_prepared, ("pilot-later:initial",)),
            later_prepared,
            later.revision,
            schedule=QueueSchedule(policy=service.policy),
        )
        later_claim = await service.queue.claim()
        assert later_claim is not None
        assert await service.queue.fail(later_claim, "provider_unavailable")
        superseded = (
            await client.get("/api/threads/pilot/pilots/pilot-round-1")
        ).json()
        assert superseded["members"][0]["status"] == "failed"
        assert superseded["counts"] == {"failed": 1}
        assert superseded["members"][0]["thread_id"] == "pilot-later"
    receipt = await repository.items.find_one(
        {"thread_id": "pilot", "type": "extraction_review"}
    )
    assert receipt["body"]["release_authorized"] is False
    assert await disposable_mongo.accepted_results.count_documents({}) == 0


@pytest.mark.asyncio
async def test_unconfigured_candidate_is_actionable_conflict():
    async def candidate_factory(_scope: ThreadScope):
        raise HTTPException(409, "Configure the Core snapshot and extraction prompt")

    app = FastAPI()
    app.include_router(
        create_extraction_router(
            scope=lambda: SCOPE,
            service_factory=lambda: None,
            check_branch=lambda _branch: None,
            candidate_factory=candidate_factory,
            prepare_run=lambda *_args: None,
        ),
        prefix="/api/threads",
    )
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get("/api/threads/extraction-candidate")
    assert response.status_code == 409


@pytest.mark.integration
@pytest.mark.asyncio
async def test_pilot_membership_survives_link_refresh_and_is_owner_scoped(
    disposable_mongo,
):
    repository = ThreadRepository(disposable_mongo)
    source = extraction_source().document
    second = document_reference(
        project_id="test",
        corpus_id="records",
        document_id="record-2",
        revision="1",
        text="Second source",
    )
    created = await repository.create(
        ThreadCreate(
            **SCOPE.model_dump(),
            thread_id="membership",
            task="extraction",
            branch="main",
            documents=(source, second),
            initial_message="Pilot source.",
            initial_status="needs_input",
        )
    )
    pilots = ExtractionPilots(disposable_mongo)
    candidate = prepare_candidate(
        prompt_source=SOURCE, prompt_text=PROMPT, contract=extraction_contract()
    )
    candidate_hash = candidate.candidate_sha256
    first = await pilots.register(
        "membership",
        SCOPE,
        pilot_id="membership-1",
        expected_revision=created.revision,
        candidate_sha256=candidate_hash,
    )
    changed = document_reference(
        project_id="test",
        corpus_id="records",
        document_id="record-1",
        revision="2",
        text="Revised source text",
    )
    refreshed = await repository.replace_documents(
        "membership",
        SCOPE,
        (changed,),
        created.revision,
    )
    prepared = prepare_extraction(
        candidate,
        source=source_document(changed, ("Revised source text",)),
        intent="Pilot source.",
        selection=CompletionSelection.model_validate(SELECTION),
    )
    service = ThreadService(repository, object(), policy=WorkerPolicy())
    await service.queue.enqueue(
        "membership",
        SCOPE,
        make_attempt(prepared, ("membership:initial",)),
        prepared,
        refreshed.revision,
        schedule=QueueSchedule(policy=service.policy),
    )
    claimed = await service.queue.claim()
    assert claimed is not None and await service.queue.fail(
        claimed, "provider_unavailable"
    )
    replay = await pilots.register(
        "membership",
        SCOPE,
        pilot_id="membership-1",
        expected_revision=created.revision,
        candidate_sha256=candidate_hash,
    )
    assert replay == first
    assert replay["total"] == 2 and replay["counts"] == {"missing": 2}
    assert replay["members"][0]["source"] == source.model_dump(mode="json")
    assert replay["members"][1]["source"] == second.model_dump(mode="json")
    assert replay["members"][0]["status"] == "missing"
    with pytest.raises(ResourceNotFound):
        await pilots.get(
            "membership",
            "membership-1",
            ThreadScope(project_id="test", owner_id="other"),
        )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_pilot_pages_use_scoped_cursor_and_exhaustion(disposable_mongo):
    repository = ThreadRepository(disposable_mongo)
    source = extraction_source().document
    created = await repository.create(
        ThreadCreate(
            **SCOPE.model_dump(),
            thread_id="pages",
            task="extraction",
            branch="main",
            documents=(source,),
            initial_message="Pilot pages.",
            initial_status="needs_input",
        )
    )
    pilots = ExtractionPilots(disposable_mongo)
    for pilot_id in ("page-1", "page-2", "page-3"):
        await pilots.register(
            "pages",
            SCOPE,
            pilot_id=pilot_id,
            expected_revision=created.revision,
            candidate_sha256="a" * 64,
        )
    first = await pilots.list("pages", SCOPE, limit=2)
    assert (
        len(first["items"]) == 2
        and first["next_after"] == first["items"][-1]["pilot_id"]
    )
    second = await pilots.list("pages", SCOPE, after=first["next_after"], limit=2)
    assert len(second["items"]) == 1 and second["next_after"] is None
    assert {item["pilot_id"] for item in first["items"] + second["items"]} == {
        "page-1",
        "page-2",
        "page-3",
    }
    with pytest.raises(ResourceNotFound):
        await pilots.list("pages", SCOPE, after="another-owner-cursor", limit=2)
    with pytest.raises(ResourceNotFound):
        await pilots.list(
            "pages",
            ThreadScope(project_id="test", owner_id="other"),
            after=first["next_after"],
            limit=2,
        )
