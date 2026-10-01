"""Current prompt URLs use one authored recipe contract and the step registry."""

import pytest
from httpx import ASGITransport, AsyncClient

from datamodel_workflow.core.content_hash import utf8_sha256
from datamodel_workflow.datamodel_snapshots.models import git_blob_sha
from datamodel_workflow.pipeline.kinds.installed import REGISTRY
from datamodel_workflow.runtime.prompt_repository import (
    BranchPrompt,
    PersonalPromptPage,
    PromptWriteReceipt,
)
from tests.support.prompt_routes import app_with_git

RECIPE = "id: custom\nexternal_inputs: {saved: annotations}\nsteps:\n- id: review\n  kind: review\n  inputs: {target: external.saved}\n"


@pytest.mark.asyncio
async def test_preview_and_default_validate_same_authored_recipe(monkeypatch):
    monkeypatch.setattr(
        "datamodel_workflow.routes.prompts.read_pinned_prompt", lambda source: RECIPE
    )
    app = app_with_git(lambda *_: None, lambda *_: None, write_branch=None)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        preview = await client.post(
            "/api/prompt-sets/preview", json={"task": "datamodel", "content": RECIPE}
        )
        default = await client.get("/api/prompt-sets/default?task=datamodel")
    assert preview.status_code == default.status_code == 200
    assert preview.json()["prompt_set"] == default.json()["prompt_set"]
    assert preview.json()["prompt_sha256"] == utf8_sha256(RECIPE)
    assert default.json()["can_write"] is False


@pytest.mark.asyncio
async def test_personal_save_uses_owner_path_and_compare_and_set():
    writes = []

    def writer(repo, branch, path, content, expected):
        writes.append((repo, branch, path, content, expected))
        return PromptWriteReceipt("b" * 40, git_blob_sha(content.encode()))

    app = app_with_git(lambda *_: BranchPrompt("a" * 40, None, None), writer)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        mismatch = await client.put(
            "/api/prompt-sets/personal/wrong", json={"content": RECIPE}
        )
        saved = await client.put(
            "/api/prompt-sets/personal/custom", json={"content": RECIPE}
        )
    assert mismatch.status_code == 422
    assert mismatch.json()["detail"]["code"] == "prompt.personal_path_mismatch"
    assert saved.status_code == 200
    assert writes == [
        ("HisQu/Prompts", "main", "prompts/personal/alice/custom.yaml", RECIPE, None)
    ]


@pytest.mark.asyncio
async def test_personal_catalogue_filters_invalid_recipes_and_pins_actual_source():
    page = PersonalPromptPage(
        (
            ("custom", BranchPrompt("b" * 40, RECIPE, git_blob_sha(RECIPE.encode()))),
            ("bad", BranchPrompt("b" * 40, "not yaml", "d" * 40)),
        ),
        None,
    )
    app = app_with_git(lambda *_: None, lambda *_: None, lister=lambda *_: page)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get("/api/prompt-sets/personal")
    assert response.status_code == 200
    assert [item["set_id"] for item in response.json()["items"]] == ["custom"]
    assert response.json()["items"][0]["source"]["commit_sha"] == "b" * 40


@pytest.mark.asyncio
async def test_stage_catalogue_is_generated_from_all_registered_kinds():
    app = app_with_git(lambda *_: None, lambda *_: None)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get("/api/prompt-sets/stage-types?task=datamodel")
    assert response.status_code == 200
    assert {item["type"] for item in response.json()["items"]} == set(REGISTRY.specs)
    assert (
        next(item for item in response.json()["items"] if item["type"] == "review")[
            "execution_mode"
        ]
        == "human"
    )


@pytest.mark.asyncio
async def test_starters_are_exact_configured_git_recipes(monkeypatch):
    monkeypatch.setattr(
        "datamodel_workflow.routes.prompts.read_pinned_prompt", lambda source: RECIPE
    )
    app = app_with_git(
        lambda *_: None,
        lambda *_: None,
        date_reader=lambda source: "2026-10-01T10:00:00Z",
    )
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get("/api/prompt-sets/starters")
    assert response.status_code == 200
    assert all(
        item["id"] == "custom" and item["modified_status"] == "verified"
        for item in response.json()["items"]
    )
    assert {
        item["prompt_set"]["source"]["repository"] for item in response.json()["items"]
    } == {"HisQu/Prompts", "HisQu/Models"}
