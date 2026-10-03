"""Current prompt URLs use one authored recipe contract and the step registry."""

import pytest
from httpx import ASGITransport, AsyncClient

from datamodel_workflow.core.content_hash import utf8_sha256
from datamodel_workflow.datamodel_snapshots.models import git_blob_sha
from datamodel_workflow.datamodel_snapshots.models import SourceRequest
from datamodel_workflow.generation.prompts import PromptSource
from datamodel_workflow.steps.kinds.installed import REGISTRY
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
async def test_personal_save_with_default_id_cannot_overwrite_default(monkeypatch):
    default = RECIPE.replace("id: custom", "id: default")
    replacement = default.replace("id: review", "id: revised")
    files = {"prompts/default.yaml": default}

    def writer(repo, branch, path, content, expected):
        assert repo == "HisQu/Prompts" and branch == "main"
        assert path == "prompts/personal/alice/default.yaml"
        assert expected is None
        files[path] = content
        return PromptWriteReceipt("b" * 40, git_blob_sha(content.encode()))

    monkeypatch.setattr(
        "datamodel_workflow.routes.prompts.read_pinned_prompt",
        lambda source: files[source.path],
    )
    app = app_with_git(lambda *_: BranchPrompt("a" * 40, None, None), writer)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        saved = await client.put(
            "/api/prompt-sets/personal/default", json={"content": replacement}
        )
        selected = await client.get("/api/prompt-sets/default")
    assert saved.status_code == selected.status_code == 200
    assert files["prompts/default.yaml"] == default
    assert selected.json()["content"] == default
    assert saved.json()["source"]["path"] == "prompts/personal/alice/default.yaml"


def test_configured_default_cannot_alias_personal_save_path():
    from pydantic_core import PydanticCustomError
    from datamodel_workflow.datamodel_snapshots.models import SourceRequest
    from datamodel_workflow.routes.prompts import create_prompt_router

    with pytest.raises(PydanticCustomError):
        create_prompt_router(
            default_source=SourceRequest(
                "HisQu/Prompts",
                "commit",
                "a" * 40,
                "prompts/personal/alice/default.yaml",
            ),
            modelling_source=None,
            write_branch="main",
        )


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


@pytest.mark.asyncio
async def test_canonical_starters_include_every_installed_source_and_authored_blocks(
    monkeypatch,
):
    extra = SourceRequest("HisQu/Extraction", "commit", "e" * 40, "recipe.yaml")
    content = (
        "schema_version: 3\nid: extraction-run\n"
        "blocks: {instruction: 'Keep exact evidence'}\n"
        "external_inputs: {model: release}\n"
        "steps:\n- id: extract\n  kind: extract\n  inputs: {model: external.model}\n"
        "  messages:\n  - role: user\n    template: '{block.instruction}'\n"
    )
    reads = []
    dates = []

    def read(source):
        reads.append(source)
        return content if source.repository == extra.repository else RECIPE

    def date(source):
        dates.append(source)
        return "2026-10-03T12:00:00Z"

    monkeypatch.setattr("datamodel_workflow.routes.prompts.read_pinned_prompt", read)
    app = app_with_git(
        lambda *_: None,
        lambda *_: None,
        installed_sources=(extra, extra),
        date_reader=date,
    )
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get("/api/pipelines/starters")
        legacy = await client.get("/api/prompt-sets/starters?task=datamodel")
    assert response.status_code == legacy.status_code == 200
    assert response.json() == legacy.json()
    items = response.json()["items"]
    assert len(items) == 3
    selected = next(item for item in items if item["recipe_id"] == "extraction-run")
    assert selected["name"] == selected["id"] == "extraction-run"
    assert selected["source"]["commit_sha"] == "e" * 40
    assert PromptSource.model_validate(
        selected["source"]
    ) == PromptSource.model_validate(selected["prompt_set"]["source"])
    assert selected["result_types"] == ["extraction"]
    assert selected["prompt_set"]["blocks"] == {"instruction": "Keep exact evidence"}
    assert selected["components"][0]["prompt_sha256"] == utf8_sha256(content)
    assert selected["last_changed_at"] == "2026-10-03T12:00:00Z"
    assert reads == dates and len(reads) == 6
    parameters = app.openapi()["paths"]["/api/pipelines/starters"]["get"].get(
        "parameters", []
    )
    assert all(item["name"] != "task" for item in parameters)


@pytest.mark.asyncio
async def test_canonical_personal_save_selects_installed_repository_before_io():
    reads, writes = [], []
    extra = SourceRequest("HisQu/Extraction", "commit", "e" * 40, "recipe.yaml")

    def reader(repo, branch, path):
        reads.append((repo, branch, path))
        return BranchPrompt("a" * 40, None, None)

    def writer(repo, branch, path, content, expected):
        writes.append((repo, branch, path, content, expected))
        return PromptWriteReceipt("b" * 40, git_blob_sha(content.encode()))

    app = app_with_git(reader, writer, installed_sources=(extra,))
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        denied = await client.put(
            "/api/pipelines/personal/custom?repository=Other/Repo",
            json={"content": RECIPE},
        )
        assert denied.status_code == 422
        assert denied.json()["detail"]["code"] == "recipe.repository_unavailable"
        assert reads == writes == []
        saved = await client.put(
            "/api/pipelines/personal/custom?repository=HisQu/Extraction",
            json={"content": RECIPE},
        )
    assert saved.status_code == 200
    assert saved.json()["source"]["repository"] == extra.repository
    assert saved.json()["source"]["commit_sha"] == "b" * 40
    assert reads == [(extra.repository, "main", "prompts/personal/alice/custom.yaml")]
    assert writes == [(*reads[0], RECIPE, None)]


@pytest.mark.asyncio
async def test_canonical_personal_save_preserves_blob_cas_and_write_ceiling():
    reads, writes = [], []

    def reader(*args):
        reads.append(args)
        return BranchPrompt("a" * 40, RECIPE, git_blob_sha(RECIPE.encode()))

    def writer(*args):
        writes.append(args)
        return PromptWriteReceipt("b" * 40, git_blob_sha(RECIPE.encode()))

    for branch in (None, "main"):
        app = app_with_git(reader, writer, write_branch=branch)
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.put(
                "/api/pipelines/personal/custom?repository=HisQu/Models",
                json={"content": RECIPE, "expected_blob_sha": "d" * 40},
            )
        assert response.status_code == 409
    assert reads == [("HisQu/Models", "main", "prompts/personal/alice/custom.yaml")]
    assert writes == []
