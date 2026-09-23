"""Worker mappings reach HTTP consumers without importing optional provider pipelines."""

from __future__ import annotations

import asyncio
import builtins
import importlib
import sys
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from bson import BSON
from fastapi import FastAPI, HTTPException
from MongoDBAPI.annotated import AnnotatedRegestInDB, AnnotationEntity

from src.datamodel_workflow import background_workers, branch_storage, generation_retry
from src.datamodel_workflow.auth import get_authorized_user
from src.datamodel_workflow.routes import e2e, ner

REGEST_ID = "10100003"
VERSION = "1.0.0"
GENERATED = {
    "header": {"entities": [{"type": "Person", "value": "Test person"}]},
    "subentries": {
        "subentry_1": {"entities": [{"type": "Ort", "value": "Test place"}]}
    },
}


@pytest.fixture
def app():
    application = FastAPI()
    application.include_router(ner.create_ner_router())
    application.include_router(e2e.create_e2e_router())
    application.dependency_overrides[get_authorized_user] = lambda: {"_id": "reader"}
    return application


@pytest.fixture
def annotation_storage(monkeypatch):
    context = branch_storage.build_branch_context("main")
    monkeypatch.setattr(
        branch_storage, "resolve_branch_context", AsyncMock(return_value=context)
    )
    monkeypatch.setattr(
        branch_storage,
        "get_annotated_regest_by_id_and_version",
        AsyncMock(return_value=None),
    )
    monkeypatch.setattr(
        branch_storage, "add_annotated_regest", AsyncMock(return_value="annotation-id")
    )
    update = AsyncMock(return_value=True)
    delete = AsyncMock(return_value=True)
    monkeypatch.setattr(branch_storage, "update_annotated_regest", update)
    monkeypatch.setattr(branch_storage, "delete_annotated_regest", delete)
    raw = AsyncMock(return_value=SimpleNamespace(header="Test person", subentries=["Test place"]))
    monkeypatch.setattr(ner.rg_raw, "get_regest_raw_by_regest_id", raw)
    monkeypatch.setattr(e2e.rg_raw, "get_regest_raw_by_regest_id", raw)
    return SimpleNamespace(context=context, update=update, delete=delete)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "worker_payload,success,rollback",
    [
        ({"success": True, "processed_data": {REGEST_ID: GENERATED}}, True, False),
        (
            {
                "success": False,
                "message": "Worker rejected output",
                "errors": ["Invalid label"],
            },
            False,
            False,
        ),
        ({"success": True, "processed_data": None, "errors": None}, False, False),
        (
            {"success": True, "processed_data": {"other-document": GENERATED}},
            False,
            True,
        ),
    ],
    ids=["success", "worker-error", "empty-output", "wrong-document"],
)
async def test_ner_worker_mapping_reaches_terminal_http_result(
    app, annotation_storage, monkeypatch, worker_payload, success, rollback
):
    tasks = []

    def schedule(coroutine):
        task = asyncio.create_task(coroutine)
        tasks.append(task)
        return task

    # Capture only this router's background task; do not replace global asyncio APIs.
    monkeypatch.setattr(
        ner,
        "asyncio",
        SimpleNamespace(
            create_task=schedule,
            wait_for=asyncio.wait_for,
            TimeoutError=asyncio.TimeoutError,
        ),
    )
    worker = AsyncMock(return_value=worker_payload)
    finalize = AsyncMock()
    monkeypatch.setattr(ner, "submit_ner_generation", worker)
    monkeypatch.setattr(ner, "create_progress_session_with_start_event", AsyncMock())
    monkeypatch.setattr(ner, "finalize_progress_and_emit_event", finalize)
    monkeypatch.setattr(
        ner, "warn_if_terminal_event_missing_for_completed_progress", AsyncMock()
    )

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        start = await client.post(
            "/api/ner/generate",
            json={
                "regest_ids": [REGEST_ID],
                "guideline_version": VERSION,
                "model": ner.ANNOTATION_TEST_MODEL_NAME,
            },
        )
        assert start.status_code == 200
        assert start.json()["success"] is True
        assert len(tasks) == 1
        await asyncio.gather(*tasks)
        finalize.assert_awaited_once()
        terminal = finalize.await_args.kwargs
        session_id = start.json()["session_id"]
        assert terminal["session_id"] == session_id
        assert terminal["owner_user_id"] == "reader"
        monkeypatch.setattr(
            ner,
            "get_progress",
            AsyncMock(
                return_value={
                    "step": terminal["step"],
                    "percent": 1.0,
                    "result": terminal["result_payload"],
                }
            ),
        )
        response = await client.get(f"/api/ner/progress/{session_id}")

    assert response.status_code == 200
    result = response.json()["result"]
    assert result["success"] is success
    assert result["processed_count"] == (1 if success else 0)
    if success:
        assert result["errors"] == []
        annotation_storage.update.assert_awaited_once()
        context, document_id, version, updates = (
            annotation_storage.update.await_args.args
        )
        assert (context, document_id, version) == (
            annotation_storage.context,
            REGEST_ID,
            VERSION,
        )
        assert updates["header_entities"] == GENERATED["header"]["entities"]
        assert updates["subentry_entities"] == [
            {"type": "Ort", "value": "Test place", "subentry_index": 1}
        ]
    else:
        annotation_storage.update.assert_not_awaited()
        assert result["message"]
        assert result["errors"]
        if worker_payload.get("message"):
            assert result["message"] == worker_payload["message"]
            assert result["errors"] == worker_payload["errors"]
        if not rollback:
            assert result["review_available"] is True
            assert result["review_version"] == VERSION
    if rollback:
        annotation_storage.delete.assert_awaited_once_with(
            annotation_storage.context, REGEST_ID, VERSION
        )
    else:
        annotation_storage.delete.assert_not_awaited()
    worker.assert_awaited_once()
    assert worker.await_args.args[0]["owner_user_id"] == "reader"
    assert worker.await_args.args[0]["regest_ids"] == [REGEST_ID]
    assert worker.await_args.args[0]["provider"] == "test"
    assert worker.await_args.args[0]["synthetic_raw_texts"] == {
        REGEST_ID: {"header": "Test person", "subentries": ["Test place"]},
    }


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "worker_payload",
    [
        {
            "success": False,
            "message": "Worker rejected output",
            "errors": ["Invalid label"],
        },
        {"success": True, "processed_data": None},
        {"success": True, "processed_data": {"other-document": GENERATED}},
    ],
    ids=["worker-error", "empty-output", "wrong-document"],
)
async def test_e2e_annotation_worker_failure_is_502_and_rolls_back_before_ontology(
    app, annotation_storage, monkeypatch, worker_payload
):
    monkeypatch.setattr(
        e2e.rg_raw,
        "get_regest_raw_by_regest_id",
        AsyncMock(return_value=SimpleNamespace(header="Test person", subentries=[])),
    )
    monkeypatch.setattr(
        branch_storage, "get_ontology_by_id_and_version", AsyncMock(return_value=None)
    )
    monkeypatch.setattr(e2e, "create_progress_session", AsyncMock())
    worker = AsyncMock(return_value=worker_payload)
    ontology_worker = AsyncMock()
    monkeypatch.setattr(e2e, "submit_ner_generation", worker)
    monkeypatch.setattr(e2e, "submit_ontology_generation", ontology_worker)

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/api/workflow/e2e/run",
            json={
                "regest_id": REGEST_ID,
                "annotation": {
                    "model": ner.ANNOTATION_TEST_MODEL_NAME,
                    "guideline_version": VERSION,
                },
                "ontology": {
                    "version": VERSION,
                    "ontology_version": VERSION,
                    "user_input": "Test extraction",
                },
                "persist_debug_output": False,
            },
        )

    assert response.status_code == 502
    assert response.json()["detail"]
    worker.assert_awaited_once()
    assert worker.await_args.args[0]["provider"] == "test"
    annotation_storage.update.assert_not_awaited()
    annotation_storage.delete.assert_awaited_once_with(
        annotation_storage.context, REGEST_ID, VERSION
    )
    ontology_worker.assert_not_awaited()


@pytest.mark.asyncio
async def test_e2e_acceptance_serializes_real_annotation_entities_before_storage(
    app, annotation_storage, monkeypatch
):
    stored_annotation = AnnotatedRegestInDB(
        _id="annotation-id",
        regest_id=REGEST_ID,
        version=VERSION,
        header_entities=[AnnotationEntity(type="Person", value="Test person")],
        subentry_entities=[],
    )
    branch_storage.get_annotated_regest_by_id_and_version.side_effect = [
        None,
        stored_annotation,
    ]
    monkeypatch.setattr(branch_storage, "get_ontology_by_id_and_version", AsyncMock(return_value=None))
    monkeypatch.setattr(e2e, "create_progress_session", AsyncMock())
    monkeypatch.setattr(
        e2e,
        "submit_ner_generation",
        AsyncMock(return_value={"success": True, "processed_data": {REGEST_ID: GENERATED}}),
    )
    monkeypatch.setattr(
        e2e,
        "resolve_tag_ontology_identity",
        AsyncMock(side_effect=HTTPException(status_code=418, detail="stop after annotation")),
    )

    async def bson_checked_update(_context, _regest_id, _version, updates):
        BSON.encode(updates)
        return True

    annotation_storage.update.side_effect = bson_checked_update
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/api/workflow/e2e/run",
            json={
                "regest_id": REGEST_ID,
                "annotation": {
                    "model": ner.ANNOTATION_TEST_MODEL_NAME,
                    "guideline_version": VERSION,
                },
                "ontology": {
                    "version": VERSION,
                    "ontology_version": VERSION,
                    "user_input": "Test extraction",
                },
                "persist_debug_output": False,
            },
        )

    assert response.status_code == 418
    assert annotation_storage.update.await_count == 2
    accepted = annotation_storage.update.await_args_list[1].args[3]
    assert accepted["header_entities"] == [
        {"type": "Person", "value": "Test person", "start": None, "end": None}
    ]


@pytest.mark.asyncio
async def test_retry_module_and_injected_generator_work_without_opa_import(monkeypatch):
    original_import = builtins.__import__

    def no_opa(name, *args, **kwargs):
        if name == "opa" or name.startswith("opa."):
            raise AssertionError("Injected generation must not import OPA")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", no_opa)
    importlib.reload(generation_retry)
    generator = AsyncMock(
        return_value={"explanation": "injected", "tbox": "T", "abox": "A"}
    )
    (
        generated,
        error,
    ) = await generation_retry.run_generate_ontology_with_unavailable_retries(
        request_data={"regID": REGEST_ID},
        model_name="test-only",
        provider="google",
        generator=generator,
    )
    assert error is None
    assert generated["explanation"] == "injected"
    generator.assert_awaited_once_with(
        data={"regID": REGEST_ID}, model_name="test-only",
        provider="google", progress_callback=None,
    )


@pytest.mark.asyncio
async def test_default_generator_resolves_opa_at_call_time(monkeypatch):
    opa = ModuleType("opa")
    methods = ModuleType("opa.generation_methods")
    monkeypatch.setitem(sys.modules, "opa", opa)
    monkeypatch.setitem(sys.modules, "opa.generation_methods", methods)
    for explanation in ("first default", "replacement default"):
        generator = AsyncMock(
            return_value={"explanation": explanation, "tbox": "T", "abox": "A"}
        )
        monkeypatch.setattr(
            methods, "generate_ontology_snippet", generator, raising=False
        )
        (
            generated,
            error,
        ) = await generation_retry.run_generate_ontology_with_unavailable_retries(
            request_data={"regID": REGEST_ID},
            model_name="test-only",
            provider="google",
        )
        assert error is None
        assert generated["explanation"] == explanation
        generator.assert_awaited_once_with(
            data={"regID": REGEST_ID}, model_name="test-only",
            provider="google", progress_callback=None,
        )


@pytest.mark.asyncio
async def test_ontology_worker_forwards_provider_to_generator_boundary(monkeypatch):
    retry = AsyncMock(return_value=({"tbox": "T", "abox": "A"}, None))
    monkeypatch.setattr(generation_retry, "run_generate_ontology_with_unavailable_retries", retry)
    monkeypatch.setattr(background_workers, "install_all_upstream_compat_patches", lambda: None)
    result = await background_workers._run_ontology_generation_async({
        "session_id": "session", "owner_user_id": "reader", "request_data": {"regID": REGEST_ID},
        "model_name": "shared-id", "provider": "google", "locale": "en",
    })
    assert result["pipeline_error"] is None
    assert retry.await_args.kwargs["model_name"] == "shared-id"
    assert retry.await_args.kwargs["provider"] == "google"


@pytest.mark.asyncio
async def test_ner_worker_forwards_provider_to_pipeline_boundary(monkeypatch):
    pipeline = ModuleType("ner.scripts.ner_pipeline")
    runner = AsyncMock(return_value=SimpleNamespace(
        success=True, processed_data={REGEST_ID: GENERATED}, message="", errors=[],
    ))
    pipeline.run_ner_pipeline = runner
    monkeypatch.setitem(sys.modules, "ner.scripts.ner_pipeline", pipeline)
    monkeypatch.setattr(background_workers, "_schedule_progress_update_from_worker", lambda **_: None)
    result = await background_workers._run_ner_generation_async({
        "session_id": "session", "owner_user_id": "reader", "model": "shared-id",
        "provider": "kisski", "guideline_version": VERSION,
        "guideline_content": "Guidelines", "regest_ids": [REGEST_ID],
    })
    assert result["success"] is True
    assert runner.await_args.kwargs["model"] == "shared-id"
    assert runner.await_args.kwargs["provider"] == "kisski"
