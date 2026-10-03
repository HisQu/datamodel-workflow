"""Project CAS/history/idempotence on the disposable Mongo replica set."""

import asyncio
import pytest
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.projects.administration import (
    ProjectMember,
    ProjectConflict,
    ProjectAccessDenied,
)
from datamodel_workflow.projects.permissions import ProjectRole, Permission
from datamodel_workflow.runtime.project_settings import (
    MongoProjectStore,
    build_project_service,
    effective_application_settings,
    load_current_project,
    require_project_permission,
)
from datamodel_workflow.runtime.settings.application import ApplicationSettings
from datamodel_workflow.runtime.pipeline import build_pipeline_runtime
from datamodel_workflow.runtime.settings.deployment import load_database_settings
from tests.support.project_settings import command

pytest_plugins = ("tests.support.mongo",)
pytestmark = [pytest.mark.integration, pytest.mark.asyncio]


async def test_durable_configuration_and_concurrent_admin_demotions(disposable_mongo):
    settings = ApplicationSettings()
    users = disposable_mongo[load_database_settings().users_collection]
    await users.insert_many(
        [
            {"_id": "root", "username": "Root", "permission_level": 2},
            {"_id": "alice", "username": "Alice", "permission_level": 1},
            {"_id": "bob", "username": "Bob", "permission_level": 1},
        ]
    )
    await MongoProjectStore(disposable_mongo).ensure_indexes()
    service = build_project_service(settings, disposable_mongo)
    first = await service.mutate(
        "rg", "root", command(), "configuration", settings.project
    )
    assert (
        await service.mutate("rg", "root", command(), "configuration", settings.project)
        == first
    )
    second = await service.mutate(
        "rg",
        "root",
        command(1, "alice-admin"),
        "member",
        ProjectMember(user_id="alice", role=ProjectRole.ADMIN),
    )
    changed = second.state.config.model_copy(
        update={
            "corpus_policy": second.state.config.corpus_policy.model_copy(
                update={"max_characters": 1000}
            )
        }
    )
    third = await service.mutate(
        "rg", "alice", command(2, "smaller"), "configuration", changed
    )
    assert (
        await effective_application_settings(settings, disposable_mongo)
    ).project == changed
    runtime = await build_pipeline_runtime(settings, disposable_mongo)
    assert runtime.settings.project == changed
    assert runtime.settings.installation is settings
    assert (
        await build_project_service(settings, disposable_mongo).read("rg", "bob")
        == third
    )
    await users.update_one({"_id": "root"}, {"$set": {"permission_level": 1}})
    results = await asyncio.gather(
        service.mutate(
            "rg",
            "root",
            command(3, "demote-root"),
            "member",
            ProjectMember(user_id="root", role=ProjectRole.READER),
        ),
        service.mutate(
            "rg",
            "alice",
            command(3, "demote-alice"),
            "member",
            ProjectMember(user_id="alice", role=ProjectRole.READER),
        ),
        return_exceptions=True,
    )
    assert sum(not isinstance(result, Exception) for result in results) == 1
    assert any(isinstance(result, ProjectConflict) for result in results)
    history = await MongoProjectStore(disposable_mongo).history("rg", 0, 100)
    assert len(history) == 4 and history[0] == first
    assert (
        sum(member.role == ProjectRole.ADMIN for member in history[-1].state.members)
        == 1
    )
    assert (await users.find_one({"_id": "alice"}))["permission_level"] == 1
    await users.update_one({"_id": "bob"}, {"$set": {"permission_level": 0}})
    with pytest.raises(ProjectAccessDenied) as denied:
        await require_project_permission(
            settings, disposable_mongo, "bob", Permission.WORKFLOW_RUN
        )

    assert denied.value.code == "project.access_denied"


async def test_tightened_installation_blocks_effective_policy_but_allows_repair_read(
    disposable_mongo,
):
    settings = ApplicationSettings()
    users = disposable_mongo[load_database_settings().users_collection]
    await users.insert_one({"_id": "root", "username": "Root", "permission_level": 2})
    await MongoProjectStore(disposable_mongo).ensure_indexes()
    service = build_project_service(settings, disposable_mongo)
    first = await service.mutate(
        "rg", "root", command(), "configuration", settings.project
    )
    tighter = ApplicationSettings(
        project=settings.project.model_copy(
            update={
                "corpus_policy": settings.project.corpus_policy.model_copy(
                    update={"max_characters": 1000}
                )
            }
        )
    )
    with pytest.raises(InvalidRequest) as invalid:
        await load_current_project(tighter, disposable_mongo)
    assert invalid.value.code == "project.config.corpus_limit"
    assert (
        await build_project_service(tighter, disposable_mongo).read("rg", "root")
        == first
    )


async def test_bootstrap_account_selection_is_filtered_and_bounded(disposable_mongo):
    from datamodel_workflow.projects.config import ProjectConfig
    from datamodel_workflow.corpus.config import CorpusPolicy
    from datamodel_workflow.projects.administration import ProjectAdministrationPolicy

    settings = ApplicationSettings(
        project=ProjectConfig(
            corpus_policy=CorpusPolicy(read_user_ids=("alice",), edit_user_ids=())
        ),
        project_administration=ProjectAdministrationPolicy(max_members=2),
    )
    users = disposable_mongo[load_database_settings().users_collection]
    await users.insert_many(
        [
            {"_id": "root", "permission_level": 2},
            {"_id": "alice", "permission_level": 1},
            *[{"_id": f"unrelated-{i}", "permission_level": 1} for i in range(5)],
        ]
    )
    await MongoProjectStore(disposable_mongo).ensure_indexes()
    revision = await build_project_service(settings, disposable_mongo).mutate(
        "rg", "root", command(), "configuration", settings.project
    )
    assert {member.user_id for member in revision.state.members} == {"root", "alice"}
