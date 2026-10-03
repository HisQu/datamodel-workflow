"""Project aggregate application contracts with shared durable test storage."""

import asyncio
import pytest
from datamodel_workflow.core.errors import InvalidRequest, ResourceNotFound
from datamodel_workflow.projects.administration import (
    ProjectMember,
    ProjectConflict,
    ProjectAccessDenied,
)
from datamodel_workflow.projects.config import ProjectConfig
from datamodel_workflow.projects.permissions import ProjectRole, Permission
from datamodel_workflow.projects.service import ProjectService


from tests.support.project_settings import service, command


@pytest.mark.asyncio
async def test_defaults_bootstrap_replay_and_immutable_history():
    app = service()
    assert await app.read("rg", "alice") is None
    with pytest.raises(ProjectAccessDenied) as denied:
        await app.mutate("rg", "alice", command(), "configuration", ProjectConfig())
    assert denied.value.code == "project.access_denied"
    saved = await app.mutate("rg", "root", command(), "configuration", ProjectConfig())
    assert saved.revision == 1
    assert (
        await app.mutate("rg", "root", command(), "configuration", ProjectConfig())
        == saved
    )
    with pytest.raises(ProjectConflict) as conflict:
        await app.mutate(
            "rg",
            "root",
            command(operation="initialize"),
            "member",
            ProjectMember(user_id="bob", role=ProjectRole.READER),
        )
    assert conflict.value.code == "project.operation_conflict"
    restored = ProjectService(app.store, app.accounts, app.installed)
    assert await restored.read("rg", "alice") == saved
    assert await restored.history("rg", "root") == (saved,)
    assert app.accounts.levels == {"root": 2, "alice": 1, "bob": 1, "inactive": 0}


@pytest.mark.asyncio
async def test_scope_ceiling_unknown_member_and_stale_revision():
    app = service()
    with pytest.raises(ResourceNotFound):
        await app.read("other", "root")
    await app.mutate("rg", "root", command(), "configuration", ProjectConfig())
    with pytest.raises(ProjectConflict) as conflict:
        await app.mutate("rg", "root", command(0, "stale"), "remove", "bob")
    assert conflict.value.code == "project.revision_conflict"
    with pytest.raises(ResourceNotFound):
        await app.mutate(
            "rg",
            "root",
            command(1, "unknown"),
            "member",
            ProjectMember(user_id="unknown", role=ProjectRole.READER),
        )
    current = app.store.rows[-1].state.config
    with pytest.raises(InvalidRequest) as invalid:
        await app.mutate(
            "rg",
            "root",
            command(1, "identity"),
            "configuration",
            current.model_copy(update={"project_id": "other"}),
        )
    assert invalid.value.code == "project.config.identity"
    assert len(app.store.rows) == 1


@pytest.mark.asyncio
async def test_admin_race_and_activation_recheck():
    app = service()
    await app.mutate("rg", "root", command(), "configuration", ProjectConfig())
    await app.mutate(
        "rg",
        "root",
        command(1, "admin"),
        "member",
        ProjectMember(user_id="alice", role=ProjectRole.ADMIN),
    )
    results = await asyncio.gather(
        app.mutate(
            "rg",
            "root",
            command(2, "demote-root"),
            "member",
            ProjectMember(user_id="root", role=ProjectRole.READER),
        ),
        app.mutate(
            "rg",
            "alice",
            command(2, "demote-alice"),
            "member",
            ProjectMember(user_id="alice", role=ProjectRole.READER),
        ),
        return_exceptions=True,
    )
    assert sum(not isinstance(result, Exception) for result in results) == 1
    assert len(app.store.rows) == 3
    assert any(
        member.role == ProjectRole.ADMIN for member in app.store.rows[-1].state.members
    )
    app.accounts.levels["bob"] = 0
    with pytest.raises(ProjectAccessDenied) as denied:
        await app.read("rg", "bob", Permission.WORKFLOW_RUN)

    assert denied.value.code == "project.access_denied"
