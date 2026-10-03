"""A verified release read supplies the exact canonical run input identity."""

import json
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from datamodel_workflow.core.artifacts import ArtifactRef
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.generation.prompts import PromptSource
from datamodel_workflow.pipeline.context import verify_prepared
from datamodel_workflow.pipeline.recipes import load_recipe
from datamodel_workflow.routes.extraction_releases import (
    create_extraction_release_router,
)
from datamodel_workflow.routes.pipeline import create_pipeline_router
from datamodel_workflow.runtime import pipeline, pipeline_context
from datamodel_workflow.runtime.inputs import CurrentCorpusAccess
from datamodel_workflow.runtime.pipeline_storage import PipelineStore
from datamodel_workflow.runtime.settings.application import ApplicationSettings
from datamodel_workflow.steps.kinds.installed import REGISTRY
from tests.pipeline.fixtures import Database
from tests.support.extraction import extraction_source
from tests.support.extraction_release import release_fixture


@pytest.mark.asyncio
async def test_release_get_reference_is_consumed_by_canonical_run_without_rehashing(
    monkeypatch,
):
    release = release_fixture()
    source = extraction_source()
    scope = ThreadScope(project_id=release.project_id, owner_id=release.owner_id)
    database = Database()
    store = PipelineStore(database)
    runtime = pipeline.PipelineRuntime(
        store, ApplicationSettings(project={"project_id": release.project_id}), REGISTRY
    )
    runtime.authorize = AsyncMock()
    branch = AsyncMock()
    monkeypatch.setattr(pipeline, "resolve_branch_context", branch)
    monkeypatch.setattr(
        pipeline, "load_current_project_revision", AsyncMock(return_value=None)
    )
    source_access = AsyncMock()
    monkeypatch.setattr(CurrentCorpusAccess, "require_frozen_sources", source_access)
    monkeypatch.setattr(
        pipeline,
        "load_thread_documents",
        AsyncMock(return_value=((source.document, source),)),
    )
    monkeypatch.setattr(pipeline, "source_document", lambda _reference, value: value)
    monkeypatch.setattr(pipeline_context, "get_snapshot_source", lambda: None)
    monkeypatch.setattr(pipeline_context, "snapshot_resolver", lambda _source: None)
    forbidden = Mock(
        side_effect=AssertionError("Resource preparation must not execute a model")
    )
    monkeypatch.setattr(pipeline, "build_provider_execution", forbidden)
    pinned = release.recipe_source
    assert pinned is not None
    recipe = load_recipe(
        pinned.content.decode(),
        PromptSource(
            repository=pinned.repository,
            commit_sha=pinned.commit_sha,
            path=pinned.path,
            scope="default",
        ),
    )
    await runtime.create(
        "released-run",
        scope,
        branch="main",
        recipe_id=recipe.id,
        document_ids=(source.document.document_id,),
        intent="Use the reviewed release",
    )
    encoded = REGISTRY.codec("release").encode(
        "released_model", release, StageReport(valid=True)
    )
    await database["extraction_releases"].insert_one(
        {
            "_id": "release",
            **scope.model_dump(),
            "branch": "main",
            "release_sha256": release.release_sha256,
            "result_sha256": encoded.reference.sha256,
            "envelope": release.model_dump_json(),
        }
    )

    async def factory():
        return runtime

    async def release_factory():
        return runtime.release

    async def owner():
        return scope

    app = FastAPI()
    app.include_router(create_pipeline_router(service_factory=factory, scope=owner))
    app.include_router(
        create_extraction_release_router(
            scope=owner, service_factory=release_factory, check_branch=branch
        ),
        prefix="/api/threads",
    )
    client = TestClient(app)
    response = client.get(f"/api/threads/extraction-releases/{release.release_sha256}")
    assert response.status_code == 200, response.text
    branch.assert_awaited_once_with("main")
    assert (await store.get("released-run", scope)).status == "draft"
    reference = response.json()["result_reference"]
    assert ArtifactRef.model_validate_json(json.dumps(reference)) == encoded.reference
    assert reference["sha256"] != response.json()["release"]["release_sha256"]
    body = {
        "thread_id": "released-run",
        "expected_revision": 1,
        "recipe_id": recipe.id,
        "document_ids": [source.document.document_id],
        "selection": {
            "provider": "openai",
            "model": "fixture",
            "connection_id": "personal",
        },
        "automation": {"automatic_acceptance": False},
        "input_references": {"model": reference},
    }
    rejected = client.post(
        "/api/runs/preview",
        json={
            **body,
            "input_references": {
                "model": {**reference, "sha256": release.release_sha256}
            },
        },
    )
    assert rejected.status_code == 404, rejected.text
    accepted = client.post("/api/runs", json=body)
    assert accepted.status_code == 202, accepted.text
    thread = await store.get("released-run", scope)
    prepared = await store.prepared_for(thread)
    verify_prepared(prepared)
    assert prepared.bound_inputs["external.model"].reference == encoded.reference
    assert (
        REGISTRY.codec("release").decode(prepared.bound_inputs["external.model"])
        == release
    )
    assert prepared.recipe == recipe
    assert thread.status == "queued"
    assert prepared.limits == release.candidate.execution_policy.limits
    assert source_access.await_count >= 1
    assert all(
        call.args
        == (scope.owner_id, tuple(member.source for member in release.pilot_members))
        for call in source_access.call_args_list
    )
    forbidden.assert_not_called()
    app.dependency_overrides[owner] = lambda: ThreadScope(
        project_id=scope.project_id, owner_id="another-owner"
    )
    hidden = client.get(f"/api/threads/extraction-releases/{release.release_sha256}")
    assert hidden.status_code == 404, hidden.text
