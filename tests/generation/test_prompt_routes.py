"""Personal Git prompt ownership, team reads, and blob revision checks."""

from __future__ import annotations

import pytest
import yaml
from fastapi import FastAPI, Header
from httpx import ASGITransport, AsyncClient

from src.datamodel_workflow.auth import get_authorized_user
from src.datamodel_workflow.content_hash import utf8_sha256
from src.datamodel_workflow.datamodel_snapshots.models import git_blob_sha
from src.datamodel_workflow.datamodel_snapshots.models import SourceRequest
from src.datamodel_workflow.generation.prompts import (
    BranchPrompt,
    PromptWriteReceipt,
    bundled_annotation_prompt,
    bundled_modelling_prompt,
)
from src.datamodel_workflow.routes.prompts import create_prompt_router


def app_with_git(reader, writer, *, write_branch="main"):
    app = FastAPI()

    async def authorized(x_test_owner: str = Header(default="alice")):
        return {"_id": x_test_owner}

    app.dependency_overrides[get_authorized_user] = authorized
    app.include_router(
        create_prompt_router(
            default_source=SourceRequest(
                "HisQu/Prompts", "commit", "a" * 40, "prompts/default.yaml",
            ),
            modelling_source=SourceRequest(
                "HisQu/Models", "commit", "c" * 40, "prompts/modelling.yaml",
            ),
            write_branch=write_branch,
            reader=reader,
            writer=writer,
        )
    )
    return app


@pytest.mark.asyncio
async def test_team_read_and_owner_write_use_server_path_and_blob_cas(monkeypatch):
    content = bundled_annotation_prompt()
    reads = []
    writes = []

    def reader(repository, branch, path):
        reads.append((repository, branch, path))
        return BranchPrompt(commit_sha="a" * 40, content=content, blob_sha="b" * 40)

    def writer(repository, branch, path, text, blob):
        writes.append((repository, branch, path, text, blob))
        return PromptWriteReceipt(
            commit_sha="e" * 40, blob_sha=git_blob_sha(text.encode("utf-8"))
        )

    monkeypatch.setattr(
        "src.datamodel_workflow.routes.prompts.read_pinned_prompt",
        lambda source: content,
    )
    async with AsyncClient(
        transport=ASGITransport(app=app_with_git(reader, writer)),
        base_url="http://test",
    ) as client:
        default = await client.get("/api/prompt-sets/default")
        assert default.status_code == 200, default.text
        assert default.json()["source"]["scope"] == "default"
        team = await client.get(
            "/api/prompt-sets/personal/alice/rg_annotation_v1",
            headers={"x-test-owner": "bob"},
        )
        assert team.status_code == 200, team.text
        assert team.json()["source"]["commit_sha"] == "a" * 40
        assert team.json()["blob_sha"] == "b" * 40
        assert team.json()["can_write"] is False
        assert team.json()["can_create_copy"] is True
        path = "prompts/personal/alice/rg_annotation_v1.yaml"
        assert reads[-1] == ("HisQu/Prompts", "main", path)
        stale = await client.put(
            "/api/prompt-sets/personal/rg_annotation_v1",
            json={"content": content, "expected_blob_sha": "c" * 40},
        )
        assert stale.status_code == 409
        assert writes == []
        saved = await client.put(
            "/api/prompt-sets/personal/rg_annotation_v1",
            json={"content": content, "expected_blob_sha": "b" * 40},
        )
        assert saved.status_code == 200, saved.text
        assert saved.json()["path"] == path
        assert saved.json()["source"]["commit_sha"] == "e" * 40
        assert saved.json()["blob_sha"] == git_blob_sha(content.encode("utf-8"))
        assert writes == [("HisQu/Prompts", "main", path, content, "b" * 40)]


@pytest.mark.asyncio
async def test_new_personal_file_requires_absent_sha_and_matching_yaml_id():
    writes = []

    def reader(repository, branch, path):
        return BranchPrompt(commit_sha="a" * 40, content=None, blob_sha=None)

    def writer(*args):
        writes.append(args)
        return PromptWriteReceipt(
            commit_sha="e" * 40, blob_sha=git_blob_sha(args[3].encode("utf-8"))
        )

    async with AsyncClient(
        transport=ASGITransport(app=app_with_git(reader, writer)),
        base_url="http://test",
    ) as client:
        missing = await client.get("/api/prompt-sets/personal/alice/rg_annotation_v1")
        assert missing.status_code == 404
        wrong = await client.put(
            "/api/prompt-sets/personal/another_set",
            json={"content": bundled_annotation_prompt()},
        )
        assert wrong.status_code == 422
        assert writes == []
        created = await client.put(
            "/api/prompt-sets/personal/rg_annotation_v1",
            json={"content": bundled_annotation_prompt()},
        )
        assert created.status_code == 200, created.text
        assert writes[0][-1] is None
        assert created.json()["source"]["commit_sha"] == "e" * 40


@pytest.mark.asyncio
async def test_unconfigured_write_branch_never_reads_or_writes():
    def forbidden(*args):
        raise AssertionError("no Git request without an explicit branch")

    async with AsyncClient(
        transport=ASGITransport(
            app=app_with_git(forbidden, forbidden, write_branch=None)
        ),
        base_url="http://test",
    ) as client:
        response = await client.put(
            "/api/prompt-sets/personal/rg_annotation_v1",
            json={"content": bundled_annotation_prompt()},
        )
        assert response.status_code == 409
        assert (
            await client.get("/api/prompt-sets/personal/alice/rg_annotation_v1")
        ).status_code == 409


@pytest.mark.asyncio
async def test_invalid_stored_yaml_returns_conflict_instead_of_server_error(
    monkeypatch,
):
    def reader(*args):
        return BranchPrompt(commit_sha="a" * 40, content="stages: [", blob_sha="b" * 40)

    monkeypatch.setattr(
        "src.datamodel_workflow.routes.prompts.read_pinned_prompt",
        lambda source: "stages: [",
    )
    async with AsyncClient(
        transport=ASGITransport(app=app_with_git(reader, lambda *args: None)),
        base_url="http://test",
    ) as client:
        default = await client.get("/api/prompt-sets/default")
        personal = await client.get("/api/prompt-sets/personal/alice/rg_annotation_v1")
    assert default.status_code == 409
    assert personal.status_code == 409


@pytest.mark.asyncio
async def test_modelling_preview_and_personal_revision_use_modelling_repository(monkeypatch):
    content = bundled_modelling_prompt()
    calls = []

    def reader(repository, branch, path):
        calls.append((repository, branch, path))
        return BranchPrompt("c" * 40, content, "b" * 40)

    writes = []

    def writer(repository, branch, path, text, blob):
        writes.append((repository, branch, path, blob))
        return PromptWriteReceipt("e" * 40, git_blob_sha(text.encode("utf-8")))

    monkeypatch.setattr(
        "src.datamodel_workflow.routes.prompts.read_pinned_prompt",
        lambda source: content if source.repository == "HisQu/Models" else None,
    )
    async with AsyncClient(
        transport=ASGITransport(app=app_with_git(reader, writer)),
        base_url="http://test",
    ) as client:
        default = await client.get("/api/prompt-sets/default?task=datamodel")
        assert default.status_code == 200, default.text
        assert default.json()["source"]["repository"] == "HisQu/Models"
        assert default.json()["can_write"] is True
        preview = await client.post(
            "/api/prompt-sets/preview", json={"task": "datamodel", "content": content},
        )
        assert preview.status_code == 200, preview.text
        assert [stage["id"] for stage in preview.json()["prompt_set"]["stages"]] == [
            "plan", "turtle",
        ]
        assert preview.json()["prompt_sha256"] == utf8_sha256(content)
        assert preview.json()["prompt_set"]["id"] == "rg_modelling_v1"
        wrong_task = await client.post(
            "/api/prompt-sets/preview", json={"task": "annotation", "content": content},
        )
        assert wrong_task.status_code == 422
        saved = await client.put(
            "/api/prompt-sets/personal/rg_modelling_v1?task=datamodel",
            json={"content": content, "expected_blob_sha": "b" * 40},
        )
        assert saved.status_code == 200, saved.text
        assert saved.json()["source"]["repository"] == "HisQu/Models"
        invalid = await client.put(
            "/api/prompt-sets/personal/rg_modelling_v1?task=datamodel",
            json={"content": bundled_annotation_prompt(), "expected_blob_sha": "b" * 40},
        )
        assert invalid.status_code == 422
    assert calls[-1] == ("HisQu/Models", "main", "prompts/personal/alice/rg_modelling_v1.yaml")
    assert writes == [("HisQu/Models", "main", "prompts/personal/alice/rg_modelling_v1.yaml", "b" * 40)]


@pytest.mark.asyncio
async def test_preview_and_default_read_work_without_write_branch(monkeypatch):
    content = bundled_modelling_prompt()
    monkeypatch.setattr(
        "src.datamodel_workflow.routes.prompts.read_pinned_prompt", lambda source: content,
    )

    def forbidden(*args):
        raise AssertionError("no branch operation")

    async with AsyncClient(
        transport=ASGITransport(app=app_with_git(forbidden, forbidden, write_branch=None)),
        base_url="http://test",
    ) as client:
        default = await client.get("/api/prompt-sets/default?task=datamodel")
        preview = await client.post(
            "/api/prompt-sets/preview", json={"task": "datamodel", "content": content},
        )
    assert default.status_code == 200
    assert default.json()["can_write"] is False
    assert default.json()["write_reason"]
    assert preview.status_code == 200


@pytest.mark.asyncio
async def test_composed_annotation_then_model_recipe_previews_through_existing_route(monkeypatch):
    monkeypatch.setattr(
        "src.datamodel_workflow.routes.prompts.read_pinned_prompt",
        lambda source: bundled_annotation_prompt() if source.repository == "HisQu/Prompts"
        else bundled_modelling_prompt(),
    )

    def forbidden(*args):
        raise AssertionError("preview must not write to Git")

    async with AsyncClient(
        transport=ASGITransport(app=app_with_git(forbidden, forbidden, write_branch=None)),
        base_url="http://test",
    ) as client:
        annotation = await client.get("/api/prompt-sets/default?task=annotation")
        modelling = await client.get("/api/prompt-sets/default?task=datamodel")
        assert annotation.status_code == modelling.status_code == 200
        composed = yaml.safe_load(modelling.json()["content"])
        stage = yaml.safe_load(annotation.json()["content"])["stages"][0]
        composed["stages"].insert(0, stage)
        plan = composed["stages"][1]
        plan["depends_on"] = [stage["id"]]
        plan["messages"][-1]["template"] += (
            "\n\nSelected source annotations:\n{stage.annotate.output}"
        )
        preview = await client.post("/api/prompt-sets/preview", json={
            "task": "datamodel", "content": yaml.safe_dump(composed),
        })
        assert preview.status_code == 200, preview.text
        assert [item["parser"] for item in preview.json()["prompt_set"]["stages"]] == [
            "annotation", "plan", "model",
        ]


@pytest.mark.asyncio
async def test_unconfigured_annotation_default_returns_conflict():
    app = FastAPI()

    async def authorized():
        return {"_id": "alice"}

    app.dependency_overrides[get_authorized_user] = authorized
    app.include_router(create_prompt_router(
        default_source=None, modelling_source=None, write_branch=None,
    ))
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test",
    ) as client:
        response = await client.get("/api/prompt-sets/default?task=annotation")
    assert response.status_code == 409


@pytest.mark.asyncio
async def test_unauthenticated_preview_and_save_do_not_touch_git():
    def forbidden(*args):
        raise AssertionError("unauthenticated call reached Git")

    app = FastAPI()
    app.include_router(create_prompt_router(
        default_source=SourceRequest(
            "HisQu/Prompts", "commit", "a" * 40, "prompts/default.yaml",
        ),
        modelling_source=None, write_branch="main", reader=forbidden, writer=forbidden,
    ))
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test",
    ) as client:
        preview = await client.post(
            "/api/prompt-sets/preview",
            json={"task": "annotation", "content": bundled_annotation_prompt()},
        )
        saved = await client.put(
            "/api/prompt-sets/personal/rg_annotation_v1",
            json={"content": bundled_annotation_prompt()},
        )
    assert preview.status_code == 401
    assert saved.status_code == 401
