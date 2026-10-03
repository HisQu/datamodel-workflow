"""Neutral branch HTTP with current project grants and actual isolated local Git."""

import asyncio

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from datamodel_workflow.core.errors import StateConflict
from datamodel_workflow.datamodel.sources.branches import (
    CreateProjectBranch,
    ImportProjectBranch,
    branch_request_sha256,
)
from datamodel_workflow.projects.administration import ProjectMember
from datamodel_workflow.projects.permissions import ProjectRole
from datamodel_workflow.routes.project_branches import create_project_branches_router
from datamodel_workflow.runtime.demo_sources.git import (
    LocalGitPublisher,
    initialized_demo_commit,
    initialize_demo_repository,
)
from datamodel_workflow.runtime.project_branches import ProjectBranches
from tests.support.project_branches import Registry
from tests.support.project_settings import command, service

REPOSITORY = "HisQu/test"


@pytest.fixture
def branches(tmp_path):
    initial = initialize_demo_repository(
        tmp_path, {"core.ttl": b"Original frozen bytes"}, repository=REPOSITORY
    )
    git = LocalGitPublisher(tmp_path, REPOSITORY)
    backend = ProjectBranches(Registry(), service(), repository=REPOSITORY, git=git)
    return backend, git, initial


def imported(head, branch="main", operation="import-main"):
    return ImportProjectBranch(
        branch_id=branch, name=branch, expected_head_sha=head, operation_id=operation
    )


def created(head, operation="fork", branch="review"):
    return CreateProjectBranch(
        branch_id=branch,
        name="Review",
        base_branch="main",
        expected_base_head_sha=head,
        operation_id=operation,
    )


def test_mount_real_git_auth_scope_registration_and_receipt_replay(branches):
    backend, git, head = branches
    actor = {"_id": "root"}

    async def factory():
        return backend

    async def authenticated():
        return actor

    app = FastAPI()
    app.include_router(
        create_project_branches_router(
            service_factory=factory, authenticated=authenticated
        )
    )
    with TestClient(app) as client:
        path = "/api/projects/rg/branches"
        assert client.get(path).json() == []
        assert (
            backend.registry.rows == {}
        )  # Reads never create main or old collections.
        assert client.get("/api/projects/foreign/branches").status_code == 404
        registered = client.post(
            path + "/import", json=imported(head).model_dump(mode="json")
        )
        assert registered.status_code == 200, registered.text
        assert registered.json()["registered_head_sha"] == head
        request = created(head).model_dump(mode="json")
        response = client.post(path, json=request)
        assert response.status_code == 200, response.text
        receipt = response.json()
        assert git.head(REPOSITORY, "review") == head
        assert git.git.read_file(head, "core.ttl").content == b"Original frozen bytes"
        assert client.post(path, json=request).json() == receipt
        changed = client.post(path, json={**request, "name": "Different"})
        assert changed.status_code == 409
        assert changed.json()["detail"]["code"] == "project.branch.operation_conflict"
        assert (
            client.post(
                path, json={**request, "operation_id": "adopt-existing"}
            ).status_code
            == 409
        )
        assert (
            client.post(
                path + "/import",
                json=imported("b" * 40, "other", "missing").model_dump(mode="json"),
            ).status_code
            == 404
        )
        stale = client.post(
            path, json=created("b" * 40, "stale", "stale").model_dump(mode="json")
        )
        assert stale.status_code == 409
        assert stale.json()["detail"]["code"] == "project.branch.head_conflict"
        views = client.get(path).json()
        assert [row["branch_id"] for row in views] == ["main", "review"]
        assert all(row["latest_release"] is None for row in views)
        assert all("actor_id" not in row and "operation_id" not in row for row in views)
        assert [
            row["branch_id"]
            for row in client.get(path, params={"after": "main", "limit": 1}).json()
        ] == ["review"]

        async def make_reader():
            await backend.projects.mutate(
                "rg",
                "root",
                command(),
                "member",
                ProjectMember(user_id="bob", role=ProjectRole.READER),
            )

        client.portal.call(make_reader)
        actor["_id"] = "bob"
        assert client.get(path).status_code == 200
        assert (
            client.post(
                path + "/import",
                json=imported(head, "main", "reader").model_dump(mode="json"),
            ).status_code
            == 403
        )
        actor["_id"] = "root"
        git.create_branch(REPOSITORY, "external", head)
        registered = client.post(
            path + "/import",
            json=imported(head, "external", "external").model_dump(mode="json"),
        )
        assert registered.status_code == 200
        assert git.head(REPOSITORY, "external") == head


@pytest.mark.asyncio
async def test_recovery_and_concurrent_same_operation_use_one_receipt(branches):
    backend, git, head = branches
    await backend.register("rg", "root", imported(head))
    backend.registry.activation_failure = RuntimeError(
        "injected Mongo failure after Git effect"
    )
    request = created(head)
    with pytest.raises(RuntimeError):
        await backend.register("rg", "root", request)
    assert git.head(REPOSITORY, "review") == head
    assert len(await backend.list("rg", "root")) == 1
    backend.registry.activation_failure = None
    first, second = await asyncio.gather(
        *(backend.register("rg", "root", request) for _ in range(2))
    )
    assert first == second
    assert len(backend.registry.rows) == 2
    # Replay returns the creation evidence even after a later legitimate Git change.
    next_head = git.git.commit_files(
        {"core.ttl": b"Later"},
        parent=head,
        message="Later",
        commit_time="2026-01-02T00:00:00Z",
    )
    git.advance(REPOSITORY, "review", next_head)
    git.advance(REPOSITORY, "main", next_head)
    assert (
        initialized_demo_commit(git.git.git_dir.parent, repository=REPOSITORY) == head
    )
    assert (
        await backend.register("rg", "root", imported(head))
        == (await backend.registry.operation("rg", "import-main")).registration
    )
    assert await backend.register("rg", "root", request) == first
    view = next(
        row for row in await backend.list("rg", "root") if row.branch_id == "review"
    )
    assert view.head_sha == next_head and view.registered_head_sha == head


@pytest.mark.asyncio
async def test_pending_retry_cannot_adopt_different_head_and_grants_are_rechecked(
    branches,
):
    backend, git, head = branches
    await backend.register("rg", "root", imported(head))
    backend.registry.activation_failure = RuntimeError("injected")
    with pytest.raises(RuntimeError):
        await backend.register("rg", "alice", created(head))
    backend.registry.activation_failure = None
    await backend.projects.mutate(
        "rg",
        "root",
        command(),
        "member",
        ProjectMember(user_id="alice", role=ProjectRole.READER),
    )
    from datamodel_workflow.projects.administration import ProjectAccessDenied

    with pytest.raises(ProjectAccessDenied):
        await backend.register("rg", "alice", created(head))
    moved = git.git.commit_files(
        {"new": b"New"},
        parent=head,
        message="External",
        commit_time="2026-01-02T00:00:00Z",
    )
    git.advance(REPOSITORY, "review", moved)
    # Root cannot steal Alice's operation either.
    with pytest.raises(StateConflict) as conflict:
        await backend.register("rg", "root", created(head))
    assert conflict.value.code == "project.branch.operation_conflict"

    backend.registry.activation_failure = RuntimeError("injected")
    other_request = created(head, "other-op", "other")
    with pytest.raises(RuntimeError):
        await backend.register("rg", "root", other_request)
    backend.registry.activation_failure = None
    git.advance(REPOSITORY, "other", moved)
    with pytest.raises(StateConflict) as conflict:
        await backend.register("rg", "root", other_request)
    assert conflict.value.code == "project.branch.head_conflict"


def test_pure_identity_and_no_caller_repository_or_source_retarget():
    request = created("a" * 40)
    assert branch_request_sha256(
        "rg", REPOSITORY, "alice", request
    ) != branch_request_sha256("rg", REPOSITORY, "bob", request)
    from pydantic import ValidationError

    for changes in (
        {"branch_id": "../unsafe"},
        {"name": " "},
        {"repository": "Other/repo"},
        {"source": "latest"},
    ):
        with pytest.raises(ValidationError):
            CreateProjectBranch.model_validate({**request.model_dump(), **changes})
