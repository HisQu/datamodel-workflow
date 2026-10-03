"""Managed runs retain exact configuration bytes while task grants remain live."""

from types import SimpleNamespace
from datetime import UTC, datetime

import pytest
import yaml
from gta.completion import (
    Credentials,
    CompletionRequest,
    CompletionResponse,
    CompletionService,
    MockAdapter,
    Message,
)

from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.pipeline.context import _input_facts, verify_prepared
from datamodel_workflow.pipeline.models import ProjectConfigurationRef
from datamodel_workflow.projects.administration import (
    ProjectAccessDenied,
    ProjectRevision,
    revision_sha256,
    ProjectMember,
    state_with_members,
)
from datamodel_workflow.projects.config import ProjectConfig
from datamodel_workflow.projects.permissions import Permission, ProjectRole
from datamodel_workflow.pipeline.models import PrepareCommand
from datamodel_workflow.runtime import pipeline, project_settings
from datamodel_workflow.runtime.pipeline import (
    AccessCheckedAdapter,
    PipelineExecutor,
    pinned_project_configuration,
)
from datamodel_workflow.runtime.pipeline_storage import PipelineStore
from datamodel_workflow.runtime.connection_usage import (
    ConnectionUsageService,
    MeteredAdapter,
)
from datamodel_workflow.runtime.settings.application import ApplicationSettings
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.threads.pipeline import RecipeThread
from tests.pipeline.fixtures import Collection, Database, SCOPE, prepared
from tests.support.pipeline_access import Access, Connections


async def pinned_run(store):
    config = ProjectConfig(
        project_id=SCOPE.project_id,
        connection_policy={"allowed_routes": ["installation"]},
    )
    address = await store.blobs.put_blob(config.model_dump_json().encode())
    run = (await prepared(REGISTRY)).model_copy(
        update={
            "project_configuration": ProjectConfigurationRef(
                project_id=SCOPE.project_id, revision=1, sha256=address
            )
        }
    )
    return run.model_copy(
        update={"input_sha256": json_sha256(_input_facts(run))}
    ), config


@pytest.mark.asyncio
async def test_configuration_ref_changes_identity_and_survives_roundtrip():
    store = PipelineStore(Database())
    original = await prepared(REGISTRY)
    assert "project_configuration" not in original.model_dump(mode="json")
    verify_prepared(original)
    pinned, config = await pinned_run(store)
    verify_prepared(pinned)
    assert original.input_sha256 != pinned.input_sha256
    thread = await store.enqueue(pinned, branch="main")
    resumed = await store.prepared_for(thread)
    changed = config.model_copy(
        update={"connection_policy": ProjectConfig().connection_policy}
    )
    assert await pinned_project_configuration(resumed, store, changed) == config
    assert resumed.project_configuration == pinned.project_configuration


@pytest.mark.asyncio
async def test_worker_uses_pinned_route_and_rechecks_permission_before_call(
    monkeypatch,
):
    database = Database()
    store = PipelineStore(database)
    run, config = await pinned_run(store)
    access = Access(database)
    access.settings = ApplicationSettings(project=config)
    thread = RecipeThread(
        **SCOPE.model_dump(),
        thread_id="thread",
        branch="main",
        recipe_id=run.recipe.id,
        revision=1,
        status="running",
        items=(),
        claim_token="claim",
    )
    await database["threads"].insert_one(
        {"_id": "thread", **thread.model_dump(mode="json")}
    )

    class Accounts(Collection):
        async def find_one(self, query, projection=None, **kwargs):
            return await super().find_one(query, **kwargs)

    database["users"] = Accounts()
    await database["users"].insert_one({"_id": "owner", "permission_level": 1})

    async def membership(role, ordinal):
        state = state_with_members(
            config,
            (
                ProjectMember(user_id="admin", role=ProjectRole.ADMIN),
                ProjectMember(user_id="owner", role=role),
            ),
        )
        revision = ProjectRevision.model_construct(
            project_id=config.project_id,
            revision=ordinal,
            state=state,
            parent_sha256=None if ordinal == 1 else "a" * 64,
            sha256="",
            operation_id=f"role-{ordinal}",
            request_sha256="b" * 64,
            actor_id="admin",
            reason="Update role",
            created_at=datetime.now(UTC),
        )
        payload = revision.model_copy(
            update={"sha256": revision_sha256(revision)}
        ).model_dump(mode="json")
        await database["project_settings_heads"].insert_one(
            {"_id": config.project_id, "payload": payload}
        )

    await membership(ProjectRole.RESEARCHER, 1)
    adapter = MockAdapter(
        [CompletionResponse(message=Message(role="assistant", content="answer"))]
    )

    def factory(provider, *, wrap):
        return CompletionService(wrap(adapter))

    monkeypatch.setattr(pipeline, "create_api_completion_service", factory)
    executor = PipelineExecutor(
        REGISTRY,
        project=ProjectConfig(project_id=SCOPE.project_id),
        connections=Connections(),
        usage=ConnectionUsageService(database),
        access=access,
        installation={"test": Credentials(api_key="test")},
    )

    async def checkpoint(value):
        pass

    ports = await executor(run, thread, checkpoint)
    # The mutable fallback forbids installation, while the retained run allows it.
    checked = ports.execution.service.service.adapter
    assert isinstance(checked, AccessCheckedAdapter)
    assert isinstance(checked.adapter, MeteredAdapter)
    assert checked.adapter.usage.resource_policy == config.usage_limits
    await membership(ProjectRole.READER, 2)
    with pytest.raises(ProjectAccessDenied) as denied:
        await checked.complete(
            CompletionRequest(
                provider="openai",
                model="model",
                messages=(Message(role="user", content="test"),),
            )
        )
    assert denied.value.code == "project.access_denied"
    assert checked.adapter.usage.resources.rows == {}
    assert checked.adapter.usage.receipts.rows == {}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "role,permission,allowed",
    [
        (ProjectRole.REVIEWER, Permission.RESULT_REVIEW, True),
        (ProjectRole.REVIEWER, Permission.RESULT_ACCEPT, False),
        (ProjectRole.REVIEWER, Permission.WORKFLOW_RUN, False),
        (ProjectRole.RESEARCHER, Permission.WORKFLOW_RUN, True),
        (ProjectRole.RESEARCHER, Permission.RESULT_ACCEPT, False),
        (ProjectRole.CURATOR, Permission.RESULT_ACCEPT, True),
    ],
)
async def test_live_task_grants_are_distinct(monkeypatch, role, permission, allowed):
    settings = ApplicationSettings(project=ProjectConfig(project_id=SCOPE.project_id))
    state = state_with_members(
        settings.project,
        (
            ProjectMember(user_id="admin", role=ProjectRole.ADMIN),
            ProjectMember(user_id="owner", role=role),
        ),
    )

    async def actor(self, user_id):
        return SimpleNamespace(user_id=user_id, permission_level=1)

    async def current(self, project_id):
        return SimpleNamespace(state=state)

    monkeypatch.setattr(project_settings.MongoProjectAccounts, "actor", actor)
    monkeypatch.setattr(project_settings.MongoProjectStore, "current", current)
    if allowed:
        await project_settings.require_project_permission(
            settings, Database(), "owner", permission
        )
    else:
        with pytest.raises(ProjectAccessDenied):
            await project_settings.require_project_permission(
                settings, Database(), "owner", permission
            )


def test_human_registry_declares_distinct_task_permissions():
    assert REGISTRY.get("review").task_permission == Permission.RESULT_REVIEW
    assert REGISTRY.get("accept").task_permission == Permission.RESULT_ACCEPT


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "managed", (True, False), ids=("managed", "installed-baseline")
)
async def test_preparation_pins_configuration_bytes_across_configuration_change(
    monkeypatch,
    managed,
):
    baseline = await prepared(REGISTRY, name="annotation")
    installed = ProjectConfig(
        project_id=SCOPE.project_id,
        connection_policy={"allowed_routes": ["installation", "personal"]},
    )
    current = SimpleNamespace(revision=1, state=SimpleNamespace(config=installed))
    store = PipelineStore(Database())
    source = baseline.recipe.source
    runtime = pipeline.PipelineRuntime(
        store,
        ApplicationSettings(
            project=installed,
            workflow={
                "prompt_source": {
                    "repository": source.repository,
                    "ref_type": "commit",
                    "ref_name": source.commit_sha,
                    "path": source.path,
                }
            },
        ),
        REGISTRY,
    )

    async def permitted(*args):
        pass

    runtime.authorize = permitted

    async def revision(*args):
        return current if managed else None

    async def context(*args, **kwargs):
        def for_name(name):
            async def value(request):
                return (
                    kwargs["instruction"].model_dump(mode="json")
                    if name == "instruction"
                    else baseline.steps[0].context[name]
                )

            return value

        return baseline.snapshot, {
            name: for_name(name) for name in baseline.steps[0].context
        }

    monkeypatch.setattr(pipeline, "require_project_permission", permitted)
    monkeypatch.setattr(pipeline, "resolve_branch_context", permitted)
    monkeypatch.setattr(pipeline, "load_current_project_revision", revision)

    def read_recipe(selected):
        assert selected == source
        return yaml.safe_dump(
            baseline.recipe.model_dump(mode="json", exclude={"source"})
        )

    monkeypatch.setattr(pipeline, "read_pinned_prompt", read_recipe)
    monkeypatch.setattr(
        "datamodel_workflow.runtime.pipeline_context.build_context", context
    )
    thread = RecipeThread(
        **SCOPE.model_dump(),
        thread_id="thread",
        branch="main",
        recipe_id=baseline.recipe.id,
        revision=1,
        status="draft",
        items=(),
    )
    command = PrepareCommand(
        recipe_id=baseline.recipe.id,
        recipe_source=baseline.recipe.source,
        selection=baseline.selection,
    )
    first = await runtime._prepare_for(thread, command, baseline.documents)
    current = SimpleNamespace(
        revision=2,
        state=SimpleNamespace(
            config=installed.model_copy(
                update={
                    "connection_policy": installed.connection_policy.model_copy(
                        update={"allowed_routes": ("personal",)}
                    )
                }
            )
        ),
    )
    command = command.model_copy(
        update={
            "automation": baseline.automation.model_copy(
                update={"human_steps": ("annotate",)}
            )
        }
    )
    if not managed:
        runtime.settings = ApplicationSettings(
            project=current.state.config, workflow=runtime.settings.workflow
        )
    second = await runtime._prepare_for(thread, command, baseline.documents)
    assert first.recipe.source == second.recipe.source == source
    assert first.project_configuration.revision == (1 if managed else 0)
    assert second.project_configuration.revision == (2 if managed else 0)
    assert first.project_configuration.sha256 != second.project_configuration.sha256
    assert await store.blobs.get_blob(first.project_configuration.sha256) == (
        installed.model_dump_json().encode()
    )
    retained = await store.enqueue(first, branch="main")
    resumed = await store.prepared_for(retained)
    assert (
        await pinned_project_configuration(resumed, store, current.state.config)
        == installed
    )


@pytest.mark.asyncio
async def test_owner_can_cancel_after_workflow_permission_is_revoked():
    from datamodel_workflow.threads.pipeline import PipelineService

    state = state_with_members(
        ProjectConfig(project_id=SCOPE.project_id),
        (
            ProjectMember(user_id="admin", role=ProjectRole.ADMIN),
            ProjectMember(user_id=SCOPE.owner_id, role=ProjectRole.READER),
        ),
    )
    from datamodel_workflow.projects.administration import (
        ProjectActor,
        require_permission,
    )

    async def authorize(owner_id, permission):
        require_permission(
            state,
            state.config,
            ProjectActor(user_id=owner_id, permission_level=1),
            permission,
        )

    store = PipelineStore(Database())
    runtime = PipelineService(store, authorize=authorize)
    run = await prepared(REGISTRY)
    thread = await store.enqueue(run, branch="main")
    with pytest.raises(ProjectAccessDenied):
        await runtime.add_message(
            thread.thread_id, SCOPE, thread.revision, "message", "More work"
        )
    cancelled = await runtime.cancel(
        thread.thread_id, SCOPE, thread.revision, "Stop this run"
    )
    assert cancelled.status == "cancelled"
    assert cancelled.items[-1].actor_id == SCOPE.owner_id


def test_installed_baseline_configuration_reference_has_revision_zero():
    reference = ProjectConfigurationRef(
        project_id="project", revision=0, sha256="a" * 64
    )
    assert (
        ProjectConfigurationRef.model_validate_json(reference.model_dump_json())
        == reference
    )
