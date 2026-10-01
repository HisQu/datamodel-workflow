"""HTTP distinguishes caller mistakes, conflicts, stored corruption and faults."""

from uuid import UUID

import httpx
import pytest
from fastapi import FastAPI
from pydantic import BaseModel, ValidationError

from datamodel_workflow.corpus.models import CorpusReadAccessDenied
from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
)
from datamodel_workflow.routes.thread_contracts import thread_errors
import datamodel_workflow.routes.thread_contracts as contracts
from datamodel_workflow.threads.prepared import prepared_run
from datamodel_workflow.threads.repository import ThreadConflict, ThreadRevisionConflict
from datamodel_workflow.threads.acceptance.service import AcceptedRevisionConflict


class _StoredRecord(BaseModel):
    count: int


@pytest.mark.asyncio
async def test_accepted_slot_conflict_projects_only_its_typed_revision_state():
    app = FastAPI()

    @app.get("/accepted")
    async def accepted():
        with thread_errors():
            raise AcceptedRevisionConflict(
                {
                    "current_revision": 2,
                    "pending_operation": True,
                    "added": ["private stored fields"],
                    "credentials": "private token",
                }
            )

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get("/accepted")
    assert response.status_code == 409
    assert response.json()["detail"] == {
        "code": "accepted_revision_conflict",
        "message": "Accepted example changed; refresh its revision and retry.",
        "current": {
            "kind": "accepted_slot",
            "current_revision": 2,
            "pending_operation": True,
        },
    }
    assert "private" not in response.text


def _stored_validation_error() -> ValidationError:
    with pytest.raises(ValidationError) as caught:
        _StoredRecord.model_validate({"count": "private source text and credentials"})
    return caught.value


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("error", "status", "code"),
    [
        (
            InvalidRequest(
                "Select a successful stage from the chosen recipe.",
                code="thread.saved_artifact.stage_invalid",
            ),
            422,
            "thread.saved_artifact.stage_invalid",
        ),
        (ResourceNotFound("private scoped identifier"), 404, "not_found"),
        (ThreadConflict("private internal state"), 409, "state_conflict"),
        (ThreadRevisionConflict("private revision detail"), 409, "stale_revision"),
        (
            CorpusReadAccessDenied("private corpus identifier"),
            403,
            "corpus_read_denied",
        ),
        (
            IntegrityViolation("private stored hash and source text"),
            500,
            "integrity_violation",
        ),
        (ValueError("private unexpected error"), 500, "internal_error"),
        (KeyError("private missing internal field"), 500, "internal_error"),
        (IndexError("private missing list entry"), 500, "internal_error"),
        (RuntimeError("private credentials"), 500, "internal_error"),
        (_stored_validation_error(), 500, "internal_error"),
    ],
)
async def test_typed_http_contract_never_renders_internal_exception_text(
    error, status, code, caplog
):
    app = FastAPI()

    @app.get("/operation")
    async def operation():
        with thread_errors():
            raise error

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get("/operation")
    assert response.status_code == status
    detail = response.json()["detail"]
    assert detail["code"] == code
    assert "private" not in response.text
    assert "private" not in caplog.text
    if status == 500:
        assert UUID(detail["error_id"]).hex == detail["error_id"]
        assert detail["error_id"] in caplog.text
        assert code in caplog.text
    if status == 422:
        assert detail["message"] == "Select a successful stage from the chosen recipe."


@pytest.mark.asyncio
async def test_invalid_persisted_preparation_is_integrity_failure_not_request_validation(
    caplog,
):
    app = FastAPI()

    @app.get("/history")
    async def history():
        with thread_errors():
            return prepared_run(
                {"kind": "datamodel", "inputs": {"private": "source text"}}
            )

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get("/history")
    assert response.status_code == 500
    assert response.json()["detail"]["code"] == "integrity_violation"
    assert "source text" not in response.text + caplog.text
    assert "ValidationError" not in response.text


@pytest.mark.asyncio
async def test_request_model_validation_remains_framework_422():
    app = FastAPI()

    @app.post("/request")
    async def operation(body: _StoredRecord):
        return body

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post("/request", json={"count": "invalid"})
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "count"]


@pytest.mark.asyncio
async def test_corrupt_conflict_projection_uses_same_safe_server_boundary(
    monkeypatch, caplog
):
    def corrupt_projection(_current):
        raise IntegrityViolation("private malformed stored thread")

    monkeypatch.setattr(contracts, "public_thread", corrupt_projection)
    app = FastAPI()

    @app.get("/conflict")
    async def conflict():
        with thread_errors():
            raise ThreadConflict("stale", {"private": "persisted data"})

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get("/conflict")
    assert response.status_code == 500
    assert response.json()["detail"]["code"] == "integrity_violation"
    assert response.json()["detail"]["error_id"] in caplog.text
    assert "private" not in response.text + caplog.text


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "failure, status, code",
    [
        (ValueError("private pipeline implementation failure"), 500, "internal_error"),
        (
            InvalidRequest(
                "Select a supported recipe task.",
                code="recipe.composition_task_unsupported",
            ),
            422,
            "recipe.composition_task_unsupported",
        ),
    ],
)
async def test_prompt_parser_boundary_does_not_relabel_pipeline_failures(
    monkeypatch,
    caplog,
    failure,
    status,
    code,
):
    from datamodel_workflow.auth import get_authorized_user
    from datamodel_workflow.datamodel_snapshots.models import SourceRequest
    from datamodel_workflow.generation.prompts import bundled_modelling_prompt
    from datamodel_workflow.routes.prompts import create_prompt_router
    import datamodel_workflow.routes.prompts as prompts

    source = SourceRequest(
        repository="owner/repository",
        ref_type="commit",
        ref_name="a" * 40,
        path="prompts/model.yaml",
    )
    app = FastAPI()
    app.dependency_overrides[get_authorized_user] = lambda: {"_id": "alice"}
    app.include_router(
        create_prompt_router(
            default_source=None,
            modelling_source=source,
            write_branch=None,
        )
    )
    monkeypatch.setattr(
        prompts, "resolve_prompt_blocks", lambda recipe, *_args, **_kwargs: recipe
    )

    def reject_pipeline(*_args):
        raise failure

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        body = {"task": "datamodel", "content": bundled_modelling_prompt()}
        valid = await client.post("/api/prompt-sets/preview", json=body)
        assert valid.status_code == 200, valid.text
        syntax = await client.post(
            "/api/prompt-sets/preview", json={**body, "content": "stages: ["}
        )
        assert syntax.status_code == 422
        assert syntax.json()["detail"]["code"] == "prompt.recipe.syntax"
        monkeypatch.setattr(prompts, "resolve_installed_pipeline", reject_pipeline)
        rejected = await client.post("/api/prompt-sets/preview", json=body)
    assert rejected.status_code == status
    assert rejected.json()["detail"]["code"] == code
    assert "private" not in rejected.text + caplog.text
