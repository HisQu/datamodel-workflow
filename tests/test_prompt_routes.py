"""Personal Git prompt ownership, team reads, and blob revision checks."""

from __future__ import annotations

import pytest
from fastapi import FastAPI, Header
from httpx import ASGITransport, AsyncClient

from src.datamodel_workflow.auth import get_authorized_user
from src.datamodel_workflow.datamodel_snapshots.models import git_blob_sha
from src.datamodel_workflow.generation.prompts import (
    BranchPrompt,
    PromptWriteReceipt,
    bundled_annotation_prompt,
)
from src.datamodel_workflow.routes.prompts import create_prompt_router


def app_with_git(reader, writer, *, write_branch="main"):
    app = FastAPI()

    async def authorized(x_test_owner: str = Header(default="alice")):
        return {"_id": x_test_owner}

    app.dependency_overrides[get_authorized_user] = authorized
    app.include_router(
        create_prompt_router(
            repository="HisQu/Prompts",
            default_commit_sha="a" * 40,
            default_path="prompts/default.yaml",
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
