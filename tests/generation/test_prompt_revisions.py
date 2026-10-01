"""A saved workflow resolves its exact Git revision after later personal edits."""

from importlib import resources

import pytest
import requests
from httpx import ASGITransport, AsyncClient

from datamodel_workflow.datamodel_snapshots.models import git_blob_sha
from datamodel_workflow.datamodel_snapshots.source import SnapshotSourceError
from tests.support.prompt_routes import app_with_git


def forbidden(*args):
    raise AssertionError("an exact revision must not read or change a branch head")


@pytest.mark.asyncio
async def test_saved_personal_revision_uses_verified_bytes_not_branch_head(monkeypatch):
    reads = []
    content = (
        resources.files("datamodel_workflow.generation")
        .joinpath("prompt_sets/annotation_recipe.yaml")
        .read_text(encoding="utf-8")
    )

    def pinned(source):
        reads.append(source)
        return content

    monkeypatch.setattr("datamodel_workflow.routes.prompts.read_pinned_prompt", pinned)
    app = app_with_git(forbidden, forbidden)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get(
            "/api/prompt-sets/personal/alice/annotation",
            params={"commit_sha": "d" * 40},
            headers={"x-test-owner": "bob"},
        )
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["content"] == content
    assert result["source"]["commit_sha"] == "d" * 40
    assert result["source"]["owner_id"] == "alice"
    assert result["blob_sha"] == git_blob_sha(content.encode("utf-8"))
    assert result["can_write"] is False
    assert [
        (source.repository, source.path, source.commit_sha) for source in reads
    ] == [
        ("HisQu/Prompts", "prompts/personal/alice/annotation.yaml", "d" * 40),
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize("commit", ["main", "d" * 39, "D" * 40, "../secret"])
async def test_revision_parameter_requires_an_exact_commit(commit):
    async with AsyncClient(
        transport=ASGITransport(app=app_with_git(forbidden, forbidden)),
        base_url="http://test",
    ) as client:
        response = await client.get(
            "/api/prompt-sets/personal/alice/annotation",
            params={"commit_sha": commit},
        )
    assert response.status_code == 422


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "failure, expected_status", [(404, 404), (403, 503), ("integrity", 503)]
)
async def test_unavailable_revision_never_falls_back_to_current_prompt(
    monkeypatch, failure, expected_status
):
    def unavailable(source):
        if failure == "integrity":
            raise SnapshotSourceError(
                "private upstream diagnostic",
                code="snapshot.source.file_response_invalid",
            )
        response = requests.Response()
        response.status_code = failure
        raise requests.HTTPError("private upstream diagnostic", response=response)

    monkeypatch.setattr(
        "datamodel_workflow.routes.prompts.read_pinned_prompt", unavailable
    )
    async with AsyncClient(
        transport=ASGITransport(app=app_with_git(forbidden, forbidden)),
        base_url="http://test",
    ) as client:
        response = await client.get(
            "/api/prompt-sets/personal/alice/annotation",
            params={"commit_sha": "d" * 40},
        )
    assert response.status_code == expected_status
    assert "private upstream diagnostic" not in response.text
