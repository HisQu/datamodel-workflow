"""The Mongo store: atomic batch enqueue, fair claims, CAS history and crash recovery."""

import pytest

from datamodel_workflow.runtime.provider import build_provider_execution
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.steps.models import StepServices
from datamodel_workflow.pipeline.runner import RunPorts
from datamodel_workflow.runtime.bounded_execution import run_bounded
from datamodel_workflow.runtime.pipeline_storage import PipelineStore
from datamodel_workflow.threads.pipeline import (
    PipelineConflict,
    PipelineWorker,
    StatusBody,
)
from tests.pipeline.fixtures import (
    accept_result,
    prepared,
    scripted_service,
    source_document,
)

pytest_plugins = ("tests.support.mongo",)


async def runs(count):
    return [
        await prepared(
            REGISTRY, name="annotation", documents=(source_document(f"doc{i}"),)
        )
        for i in range(count)
    ]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_batch_enqueue_is_atomic_and_interactive_work_is_claimed_first(
    disposable_mongo,
):
    store = PipelineStore(disposable_mongo)
    await store.ensure_indexes()
    client = disposable_mongo.client
    batch = await runs(3)
    with pytest.raises(RuntimeError):
        async with (
            client.start_session() as session,
            await session.start_transaction(),
        ):
            await store.enqueue(batch[0], branch="main", batch_id="b", session=session)
            raise RuntimeError("preparation failed for a later member")
    assert await disposable_mongo["threads"].count_documents({}) == 0
    async with (
        client.start_session() as session,
        await session.start_transaction(),
    ):
        for run in batch:
            await store.enqueue(run, branch="main", batch_id="b", session=session)
    (interactive,) = await runs(1)
    await store.enqueue(interactive, branch="main")
    claimed = [await store.claim() for _ in range(4)]
    assert claimed[0].batch_id is None
    assert sorted(thread.thread_id for thread in claimed[1:]) == sorted(
        run.run_id for run in batch
    )
    assert await store.claim() is None
    assert all(thread.status == "running" and thread.claim_token for thread in claimed)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_stale_append_conflicts_and_restart_fails_interrupted_runs(
    disposable_mongo,
):
    store = PipelineStore(disposable_mongo)
    (run,) = await runs(1)
    queued = await store.enqueue(run, branch="main")
    running = await store.claim()
    with pytest.raises(PipelineConflict):
        await store.append(queued, StatusBody(status="cancelled"), actor_id="owner")
    await store.recover_interrupted()
    failed = await store.get(running.thread_id, run.scope)
    assert (failed.status, failed.claim_token) == ("failed", None)
    assert failed.items[-1].body.reason == "worker_interrupted"
    assert failed.items[: len(running.items)] == running.items


@pytest.mark.integration
@pytest.mark.asyncio
async def test_worker_checkpoints_survive_reload_from_the_store(disposable_mongo):
    store = PipelineStore(disposable_mongo)
    (run,) = await runs(1)
    await store.enqueue(run, branch="main")
    claimed = await store.claim()

    async def ports(preparation, current, save):
        return RunPorts(
            REGISTRY,
            build_provider_execution(
                scripted_service(['Header:\nEntities: [Person: "Alice"]\nSubentries:'])
            ),
            StepServices(run_bounded, accept=accept_result),
            save,
        )

    outcome = await PipelineWorker(store, ports).execute(claimed)
    reloaded = await store.get(claimed.thread_id, run.scope)
    assert (outcome.status, reloaded.status, reloaded.pending_step_id) == (
        "paused",
        "paused",
        "review",
    )
    assert await store.checkpoints(reloaded) == outcome.checkpoints
    assert await store.prepared_for(reloaded) == run


@pytest.mark.integration
@pytest.mark.asyncio
async def test_continuing_into_a_new_thread_is_one_atomic_change(disposable_mongo):
    from datamodel_workflow.threads.pipeline import ContinuedBody, PipelineService

    store = PipelineStore(disposable_mongo)
    (run,) = await runs(1)
    source = await store.enqueue(run, branch="main")
    source = await store.append(
        source,
        StatusBody(status="complete"),
        actor_id="dmw",
        changes={"status": "complete"},
    )
    service = PipelineService(store)
    with pytest.raises(PipelineConflict):
        await service.continue_run(
            source.thread_id, run.scope, source.revision - 1, new_thread_id="next"
        )
    parent = await service.continue_run(
        source.thread_id, run.scope, source.revision, new_thread_id="next"
    )
    child = await store.get("next", run.scope)
    assert isinstance(parent.items[-1].body, ContinuedBody)
    assert (child.status, child.documents, child.recipe_id) == (
        "draft",
        source.documents,
        source.recipe_id,
    )
    assert child.items[0].body.source_thread_id == source.thread_id


@pytest.mark.integration
@pytest.mark.asyncio
@pytest.mark.parametrize("explicit_source", [False, True])
async def test_an_exact_result_goes_back_to_design_without_changing_its_source(
    disposable_mongo,
    monkeypatch,
    explicit_source,
):
    from types import SimpleNamespace

    from datamodel_workflow.core.artifacts import SavedArtifactOrigin
    from datamodel_workflow.core.errors import InvalidRequest
    from datamodel_workflow.runtime.pipeline import PipelineRuntime
    from datamodel_workflow.runtime.settings.application import ApplicationSettings
    from datamodel_workflow.generation.prompts import PromptSource
    from datamodel_workflow.threads.pipeline import SentToDesignBody

    store = PipelineStore(disposable_mongo)
    (run,) = await runs(1)
    await store.enqueue(run, branch="main")
    claimed = await store.claim()

    async def ports(preparation, current, save):
        return RunPorts(
            REGISTRY,
            build_provider_execution(
                scripted_service(['Header:\nEntities: [Person: "Alice"]\nSubentries:'])
            ),
            StepServices(run_bounded, accept=accept_result),
            save,
            origin=lambda step, sha256: SavedArtifactOrigin(
                thread_id=current.thread_id,
                attempt_id=preparation.run_id,
                item_id=f"{preparation.run_id}:{step.id}",
                stage_id=step.id,
                sha256=sha256,
                draft_revision=1,
            ),
        )

    outcome = await PipelineWorker(store, ports).execute(claimed)
    source = await store.get(claimed.thread_id, run.scope)

    async def permitted(*args):
        pass

    monkeypatch.setattr(
        "datamodel_workflow.runtime.pipeline.require_project_permission", permitted
    )
    runtime = PipelineRuntime(store, SimpleNamespace(), REGISTRY)
    selected_source = None
    if explicit_source:
        from importlib import resources
        from unittest.mock import Mock

        selected_source = PromptSource(
            repository="owner/model",
            commit_sha="b" * 40,
            path="recipes/ner_opa.yaml",
            scope="default",
        )
        runtime.settings = ApplicationSettings(
            workflow={
                "modelling": {
                    "target_module_id": "core",
                    "prompt_source": {
                        "repository": selected_source.repository,
                        "ref_type": "branch",
                        "ref_name": "moving",
                        "path": selected_source.path,
                    },
                }
            }
        )
        reader = Mock(
            return_value=resources.files("datamodel_workflow.generation")
            .joinpath("prompt_sets/ner_opa_recipe.yaml")
            .read_text(encoding="utf-8")
        )
        monkeypatch.setattr(
            "datamodel_workflow.runtime.pipeline.read_pinned_prompt", reader
        )
        denied_source = selected_source.model_copy(
            update={
                "scope": "personal",
                "owner_id": "other",
                "path": "prompts/personal/other/ner_opa.yaml",
            }
        )
        with pytest.raises(InvalidRequest) as denied:
            await runtime.send_selected_to_design(
                source.thread_id,
                run.scope,
                source.revision,
                draft_item_id=f"{run.run_id}:annotate",
                draft_revision=1,
                reason="Denied owner",
                new_thread_id="denied-design",
                recipe_id="ner_opa",
                recipe_source=denied_source,
            )
        assert denied.value.code == "recipe.owner"
        reader.assert_not_called()
        assert (await store.get(source.thread_id, run.scope)) == source
    with pytest.raises(InvalidRequest):
        await runtime.send_selected_to_design(
            source.thread_id,
            run.scope,
            source.revision,
            draft_item_id=f"{run.run_id}:annotate",
            draft_revision=2,
            reason="Wrong revision",
            new_thread_id="design",
            recipe_id="ner_opa",
        )
    await runtime.send_selected_to_design(
        source.thread_id,
        run.scope,
        source.revision,
        draft_item_id=f"{run.run_id}:annotate",
        draft_revision=1,
        reason="  The span names a place, not a person.  ",
        new_thread_id="design",
        recipe_id="ner_opa",
        recipe_source=selected_source,
    )
    design = await store.get("design", run.scope)
    after = await store.get(source.thread_id, run.scope)
    link = design.items[0].body
    assert isinstance(link, SentToDesignBody)
    assert link.result == outcome.checkpoints[0].result.reference
    assert design.recipe_source == link.recipe_source == selected_source
    assert (design.recipe_id, design.status, design.intent) == (
        "ner_opa",
        "draft",
        "The span names a place, not a person.",
    )
    assert design.documents == source.documents
    assert after.items[: len(source.items)] == source.items
    assert after.items[-1].body == link
    assert await store.checkpoints(after) == outcome.checkpoints


@pytest.mark.integration
@pytest.mark.asyncio
async def test_compacted_new_thread_carries_frozen_context_without_rewriting_history(
    disposable_mongo,
):
    from datamodel_workflow.core.scopes import ThreadScope
    from datamodel_workflow.threads.pipeline import PipelineService

    store = PipelineStore(disposable_mongo)
    service = PipelineService(store)
    scope = ThreadScope(project_id="project", owner_id="owner")
    original = await service.create(
        "source",
        scope,
        branch="main",
        recipe_id="recipe",
        document_ids=(),
        intent="Original\n\nOriginal",
    )
    child = await service.continue_run(
        "source", scope, original.revision, new_thread_id="child", compact=True
    )
    assert child.items[0].body.context.intent == "Original"
    parent = await store.get("source", scope)
    assert parent.items[:-1] == original.items
    assert parent.items[-1].body == child.items[0].body
