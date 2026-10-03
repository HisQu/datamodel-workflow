"""Initial recipe identity remains exact across moving defaults and operation replay."""

from importlib import resources
from unittest.mock import AsyncMock, Mock

import pytest

from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.generation.prompts import PromptSource
from datamodel_workflow.pipeline.models import PrepareCommand
from datamodel_workflow.runtime import pipeline
from datamodel_workflow.runtime.pipeline_storage import PipelineStore
from datamodel_workflow.runtime.settings.application import ApplicationSettings
from datamodel_workflow.steps.kinds.installed import REGISTRY
from tests.pipeline.fixtures import Database, SCOPE


SOURCE = PromptSource(
    repository="owner/model", commit_sha="a" * 40, path="recipe.yaml", scope="default"
)
CONTENT = (
    resources.files("datamodel_workflow.generation")
    .joinpath("prompt_sets/annotation_recipe.yaml")
    .read_text(encoding="utf-8")
)


def runtime(monkeypatch):
    settings = ApplicationSettings(
        workflow={
            "prompt_source": {
                "repository": SOURCE.repository,
                "ref_type": "branch",
                "ref_name": "moving",
                "path": SOURCE.path,
            }
        }
    )
    service = pipeline.PipelineRuntime(PipelineStore(Database()), settings, REGISTRY)
    monkeypatch.setattr(service, "_require", AsyncMock())
    reader = Mock(return_value=CONTENT)
    monkeypatch.setattr(pipeline, "read_pinned_prompt", reader)
    return service, reader


@pytest.mark.asyncio
async def test_initial_source_survives_storage_replay_and_moving_configured_default(
    monkeypatch,
):
    service, reader = runtime(monkeypatch)
    select = Mock(
        side_effect=AssertionError(
            "Initial selection must not resolve the moving branch"
        )
    )
    monkeypatch.setattr(service, "recipe_source_for", select)
    thread = await service.create(
        "selected",
        SCOPE,
        branch="main",
        recipe_id="annotation",
        recipe_source=SOURCE,
        document_ids=(),
        intent="",
    )
    stored = await service.store.get(thread.thread_id, SCOPE)
    assert stored.recipe_source == stored.items[0].body.recipe_source == SOURCE
    assert stored.intent == stored.items[0].body.intent == ""
    resolved = await service._pinned_recipe(
        stored, PrepareCommand(recipe_id="annotation"), service.settings
    )
    assert resolved.source == SOURCE
    assert all(call.args == (SOURCE,) for call in reader.call_args_list)
    changed = SOURCE.model_copy(update={"commit_sha": "b" * 40})
    resolved = await service._pinned_recipe(
        stored,
        PrepareCommand(recipe_id="annotation", recipe_source=changed),
        service.settings,
    )
    assert resolved.source == changed
    first = await service.add_message("selected", SCOPE, 1, "note", "Correction")
    await service.add_message("selected", SCOPE, 2, "later", "Later correction")
    replayed = await service.add_message("selected", SCOPE, 1, "note", "Correction")
    assert replayed == first and replayed.recipe_source == SOURCE
    assert replayed.items[0].body == thread.items[0].body
    select.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "source,code",
    [
        (
            SOURCE.model_copy(
                update={
                    "scope": "personal",
                    "owner_id": "other",
                    "path": "prompts/personal/other/annotation.yaml",
                }
            ),
            "recipe.owner",
        ),
        (
            SOURCE.model_copy(
                update={"path": "prompts/personal/other/annotation.yaml"}
            ),
            "recipe.owner",
        ),
        (
            SOURCE.model_copy(update={"repository": "foreign/repository"}),
            "recipe.repository_unavailable",
        ),
        (
            SOURCE.model_copy(update={"path": "uninstalled.yaml"}),
            "recipe.source_unconfigured",
        ),
        (
            SOURCE.model_copy(
                update={
                    "scope": "personal",
                    "owner_id": SCOPE.owner_id,
                    "path": "prompts/personal/owner/nested/annotation.yaml",
                }
            ),
            "prompt.personal_path_invalid",
        ),
    ],
)
async def test_initial_source_is_authorized_before_git_or_document_reads(
    monkeypatch, source, code
):
    service, reader = runtime(monkeypatch)
    documents = AsyncMock(
        side_effect=AssertionError("Denied selection must not read documents")
    )
    monkeypatch.setattr(pipeline, "load_thread_documents", documents)
    with pytest.raises(InvalidRequest) as failure:
        await service.create(
            "denied",
            SCOPE,
            branch="main",
            recipe_id="annotation",
            recipe_source=source,
            document_ids=("literal/id",),
            intent="",
        )
    assert failure.value.code == code
    reader.assert_not_called()
    documents.assert_not_awaited()
    assert not service.store.database["threads"].rows


@pytest.mark.asyncio
async def test_personal_initial_source_is_retained_and_other_recipe_bytes_are_denied(
    monkeypatch,
):
    service, reader = runtime(monkeypatch)
    personal = SOURCE.model_copy(
        update={
            "scope": "personal",
            "owner_id": SCOPE.owner_id,
            "path": "prompts/personal/owner/annotation.yaml",
        }
    )
    thread = await service.create(
        "personal",
        SCOPE,
        branch="main",
        recipe_id="annotation",
        recipe_source=personal,
        document_ids=(),
        intent="",
    )
    assert thread.recipe_source == personal
    reader.return_value = CONTENT.replace("id: annotation", "id: different", 1)
    with pytest.raises(InvalidRequest) as failure:
        await service._pinned_recipe(
            thread,
            PrepareCommand(recipe_id="annotation", recipe_source=SOURCE),
            service.settings,
        )
    assert failure.value.code == "thread.recipe_identity"


@pytest.mark.asyncio
async def test_omitted_initial_source_preserves_creation_and_current_default_selection(
    monkeypatch,
):
    service, reader = runtime(monkeypatch)
    thread = await service.create(
        "legacy",
        SCOPE,
        branch="main",
        recipe_id="annotation",
        document_ids=(),
        intent="",
    )
    assert thread.recipe_source is None and "recipe_source" not in thread.model_dump()
    assert "recipe_source" not in thread.items[0].body.model_dump()
    reader.assert_not_called()
    changed = SOURCE.model_copy(update={"commit_sha": "b" * 40})
    select = Mock(return_value=changed)
    monkeypatch.setattr(service, "recipe_source_for", select)
    resolved = await service._pinned_recipe(
        thread, PrepareCommand(recipe_id="annotation"), service.settings
    )
    assert resolved.source == changed
    select.assert_called_once()
