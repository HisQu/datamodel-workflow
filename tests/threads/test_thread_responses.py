"""Public thread views preserve their wire contract and exclude private additions."""

from copy import deepcopy
from datetime import UTC, datetime

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.encoders import jsonable_encoder

from datamodel_workflow.errors import IntegrityViolation
from datamodel_workflow.routes.thread_contracts import thread_errors
from datamodel_workflow.routes.thread_responses import PublicThreadItemView, PublicThreadView, public_item, public_thread
from datamodel_workflow.routes.threads import create_thread_router
from datamodel_workflow.text_references import document_reference
from datamodel_workflow.threads.models import ThreadCreate
from datamodel_workflow.threads.records import stored_item, stored_thread
from datamodel_workflow.threads.repository import ThreadConflict, ThreadRepository
from tests.support.modelling_actions import start_model_thread

pytest_plugins = ("tests.support.mongo", "tests.support.modelling_routes")


@pytest.mark.parametrize("timezone", [UTC, None])
def test_public_item_projects_only_its_envelope_and_preserves_the_opaque_body(timezone):
    at = datetime(2026, 9, 30, 10, tzinfo=timezone)
    raw = ThreadRepository.item_document("thread", "message", 1, "user_message", {"text": "Owner note"}, at)
    raw["future_private_metadata"] = "PRIVATE"
    item = stored_item(raw)
    projected = public_item(item)
    assert set(projected) == {"_id", "item_id", "thread_id", "sequence", "type", "body", "created_at"}
    assert "PRIVATE" not in str(projected)
    wire = PublicThreadItemView.model_validate(projected).model_dump(mode="json", by_alias=True)
    assert wire == jsonable_encoder(projected)
    assert wire["created_at"] == at.isoformat()
    assert item.body == {"text": "Owner note"}


@pytest.mark.parametrize("missing", [True, False])
def test_historical_item_without_recorded_time_has_no_fabricated_timestamp(missing):
    raw = ThreadRepository.item_document("thread", "message", 1, "user_message", {"text": "Owner note"},
                                         datetime(2026, 9, 30, 10, tzinfo=UTC))
    if missing:
        raw.pop("created_at")
    else:
        raw["created_at"] = None
    item = stored_item(raw)
    assert item.created_at is None
    projected = public_item(item)
    assert projected["created_at"] is None
    assert PublicThreadItemView.model_validate(projected).model_dump(mode="json", by_alias=True)["created_at"] is None


def _thread():
    reference = document_reference(project_id="rg", corpus_id="corpus", document_id="source",
                                   revision="v1", text="Private source text")
    thread, _ = ThreadRepository.initial_documents(ThreadCreate(
        project_id="rg", owner_id="alice", thread_id="thread", task="datamodel",
        branch="main", documents=(reference,), initial_message="Research intent",
    ), datetime(2026, 9, 30, 10, tzinfo=UTC))
    thread.update({
        "private_future_field": "PRIVATE",
        "work": {"prepared": {"credential": "PRIVATE"},
                 "last_error": "connection_unavailable", "not_before": thread["created_at"],
                 "deadline": thread["created_at"], "deferrals": 0, "ready": True, "token": None},
        "current_draft": {"item_id": "draft", "revision": 2, "private": "PRIVATE"},
        "model_draft": {"model_thread_id": "model", "draft_item_id": "model-draft",
                        "draft_revision": 1, "private": "PRIVATE"},
        "continuation_source": {"thread_id": "previous", "revision": 4, "private": "PRIVATE"},
        "pending_stage_review": {"attempt_id": "attempt", "stage_id": "plan",
                                 "checkpoint_item_id": "checkpoint", "checkpoint_sha256": "a" * 64,
                                 "private": "PRIVATE"},
        "continuation_pending": {"private": "PRIVATE"},
    })
    thread["documents"][0]["private"] = "PRIVATE"
    return thread


def test_unknown_top_level_and_nested_fields_are_private_without_mutating_storage():
    thread = _thread()
    before = deepcopy(thread)
    result = public_thread(stored_thread(thread))
    assert thread == before
    assert "PRIVATE" not in str(result)
    assert result["_id"] == "thread" and "thread_id" not in result
    assert result["current_draft"] == {"item_id": "draft", "revision": 2}
    assert result["model_draft"] == {"model_thread_id": "model", "draft_item_id": "model-draft", "draft_revision": 1}
    assert result["continuation_source"] == {"thread_id": "previous", "revision": 4}
    assert result["pending_stage_review"] == {
        "attempt_id": "attempt", "stage_id": "plan", "checkpoint_item_id": "checkpoint",
        "checkpoint_sha256": "a" * 64,
    }
    assert result["continuation_incomplete"] is True
    assert result["retry_at"] == thread["created_at"]
    assert result["last_error"] == "connection_unavailable"
    assert "message_preview" not in result and "accepted_revision" not in result
    assert public_thread(None) is None


@pytest.mark.parametrize("timezone", [UTC, None])
def test_timestamp_and_reference_wire_shape_is_preserved(timezone):
    thread = _thread()
    at = datetime(2026, 9, 30, 10, tzinfo=timezone)
    thread.update(created_at=at, updated_at=at)
    thread["work"]["not_before"] = at
    projected = public_thread(stored_thread(thread))
    wire = PublicThreadView.model_validate(projected).model_dump(mode="json", by_alias=True, exclude_unset=True)
    assert wire == jsonable_encoder(projected)
    assert wire["created_at"] == at.isoformat()
    assert "thread_id" not in wire
    thread["status"] = "running"
    thread["work"]["token"] = "claim"
    thread["current_attempt_id"] = "attempt"
    assert public_thread(stored_thread(thread))["retry_at"] is None


def test_conflict_current_uses_the_same_allow_list_projection():
    with pytest.raises(HTTPException) as caught:
        with thread_errors():
            raise ThreadConflict("stale thread revision", stored_thread(_thread()))
    assert caught.value.status_code == 409
    current = caught.value.detail["current"]
    assert "PRIVATE" not in str(current)
    assert current["revision"] == 1
    assert current["current_draft"]["revision"] == 2


@pytest.mark.parametrize("field,value", [("revision", "PRIVATE"), ("work", "PRIVATE")])
def test_malformed_stored_state_is_an_integrity_failure(field, value):
    thread = _thread()
    thread[field] = value
    with pytest.raises(IntegrityViolation) as caught:
        public_thread(stored_thread(thread))
    assert "PRIVATE" not in str(caught.value)


def test_real_route_openapi_exposes_concrete_thread_and_nested_response_schemas():
    async def unavailable(*args, **kwargs):
        raise AssertionError("OpenAPI generation must not load services")

    app = FastAPI()
    app.include_router(create_thread_router(
        project_id="rg", service_factory=unavailable, prepare=unavailable,
        check_branch=unavailable, prepare_model=unavailable,
        extraction_candidate=unavailable, prepare_extraction=unavailable,
    ))
    schema = app.openapi()
    thread_schema = schema["components"]["schemas"]["PublicThreadView"]
    assert "_id" in thread_schema["properties"]
    assert "work" not in thread_schema["properties"]
    assert "pending_item" not in thread_schema["properties"]
    assert thread_schema["properties"]["documents"]["items"]["$ref"].endswith("/DocumentRef")
    for path, method, status, model in (
        ("/api/threads", "get", "200", "PublicThreadView"),
        ("/api/threads/intents", "post", "201", "PublicThreadView"),
        ("/api/threads/{thread_id}", "get", "200", "PublicThreadView"),
        ("/api/threads/{thread_id}/model", "post", "202", "PublicThreadView"),
        ("/api/threads/{thread_id}/continue-in-new-thread", "post", "201", "PublicThreadView"),
        ("/api/threads/{thread_id}/events", "get", "200", "ThreadEventsView"),
        ("/api/threads/{thread_id}/extract", "post", "202", "DraftExtractionThreadView"),
    ):
        response = schema["paths"][path][method]["responses"][status]["content"]["application/json"]["schema"]
        assert f"/schemas/{model}" in str(response)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_http_detail_listing_events_and_conflict_keep_new_storage_fields_private(model_http):
    client, _service, database, _state = model_http
    created = await start_model_thread(client, "private-view")
    assert created["_id"] == "private-view"
    assert created["current_draft"] is None and created["current_attempt_id"] is None
    await database.threads.update_one({"_id": "private-view"}, {"$set": {
        "private_future_field": "PRIVATE",
        "documents.0.private": "PRIVATE",
        "continuation_source": {"thread_id": "earlier", "revision": 1, "private": "PRIVATE"},
    }})
    detail = await client.get("/api/threads/private-view")
    listing = await client.get("/api/threads")
    events = await client.get("/api/threads/private-view/events")
    conflict = await client.post("/api/threads/private-view/messages", json={
        "expected_revision": created["revision"] + 1,
        "message_id": "stale", "text": "A stale correction",
    })
    for response in (detail, listing, events, conflict):
        assert response.status_code in {200, 409}, response.text
        assert "PRIVATE" not in response.text
    assert conflict.status_code == 409
    assert conflict.json()["detail"]["current"]["_id"] == "private-view"
    assert detail.json()["continuation_source"] == {"thread_id": "earlier", "revision": 1}
    assert events.json()["thread"] == detail.json()
    assert listing.json()[0]["_id"] == "private-view"
    denied = await client.get("/api/threads/private-view", headers={"x-test-owner": "bob"})
    assert denied.status_code == 404
