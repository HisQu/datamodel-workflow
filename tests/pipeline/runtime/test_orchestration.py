"""Owner scope, CAS and append-only durable pipeline contracts."""

from types import SimpleNamespace

import pytest

from datamodel_workflow.core.errors import InvalidRequest, ResourceNotFound
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.runtime.pipeline_storage import PipelineStore
from tests.pipeline.fixtures import Database
from datamodel_workflow.threads.pipeline import (
    PipelineConflict,
    PipelineService,
    RecipeThread,
    StatusBody,
)


@pytest.mark.asyncio
async def test_private_scope_and_revision_cas_keep_history():
    store = PipelineStore(Database())
    owner = ThreadScope(project_id="project", owner_id="owner")
    thread = RecipeThread(
        **owner.model_dump(),
        thread_id="thread",
        branch="main",
        recipe_id="recipe",
        revision=1,
        status="draft",
        items=(),
    )
    await store.create(thread)
    with pytest.raises(ResourceNotFound):
        await store.get("thread", ThreadScope(project_id="project", owner_id="other"))
    updated = await store.append(
        thread,
        StatusBody(status="cancelled", reason="Changed intent"),
        actor_id="owner",
        changes={"status": "cancelled"},
    )
    assert updated.revision == 2
    assert updated.items[0].sequence == 1
    with pytest.raises(PipelineConflict):
        await store.append(thread, StatusBody(status="queued"), actor_id="owner")
    assert (await store.get("thread", owner)).items == updated.items


@pytest.mark.asyncio
async def test_cancel_and_message_are_scoped_audited_commands():
    store = PipelineStore(Database())
    service = PipelineService(store)
    scope = ThreadScope(project_id="project", owner_id="owner")
    await service.create(
        "thread",
        scope,
        branch="main",
        recipe_id="recipe",
        document_ids=("document",),
        intent="Initial",
    )
    thread = await service.add_message("thread", scope, 1, "message", "Correction")
    assert thread.intent == "Initial\n\nCorrection"
    cancelled = await service.cancel("thread", scope, 2, "Stop")
    assert cancelled.status == "cancelled"
    assert cancelled.items[0] == thread.items[0]
    assert cancelled.items[-1].body.reason == "Stop"


@pytest.mark.asyncio
@pytest.mark.parametrize("direct_accept", [False, True])
async def test_durable_worker_restores_checkpoints_without_repeating_paid_work(
    direct_accept,
    monkeypatch,
):
    from datamodel_workflow.core.artifacts import SavedArtifactOrigin
    from datamodel_workflow.runtime.pipeline import PipelineRuntime
    from datamodel_workflow.runtime.provider import build_provider_execution
    from datamodel_workflow.steps.kinds.installed import REGISTRY
    from datamodel_workflow.steps.models import HumanInput
    from datamodel_workflow.steps.models import StepServices
    from datamodel_workflow.pipeline.runner import RunPorts
    from datamodel_workflow.runtime.bounded_execution import run_bounded
    from datamodel_workflow.threads.pipeline import PipelineWorker
    from tests.pipeline.fixtures import prepared, scripted_service, accept_result

    store = PipelineStore(Database())
    service = PipelineService(store)
    value = await prepared(REGISTRY, name="annotation")
    thread = await store.enqueue(value, branch="main")
    invocations = []

    async def ports(preparation, current, save):
        invocations.append(current.revision)
        provider = scripted_service(
            ['Header:\nEntities: [Person: "Alice"]\nSubentries:']
            if len(invocations) == 1
            else []
        )
        return RunPorts(
            REGISTRY,
            build_provider_execution(provider),
            StepServices(run_bounded, accept=accept_result),
            save,
            origin=lambda step, sha256: SavedArtifactOrigin(
                thread_id=current.thread_id,
                attempt_id=preparation.run_id,
                item_id=f"{preparation.run_id}:{step.id}",
                stage_id=step.id,
                sha256=sha256,
                draft_revision=next(
                    index + 1
                    for index, value in enumerate(preparation.steps)
                    if value.id == step.id
                ),
            ),
        )

    worker = PipelineWorker(store, ports)
    thread = await store.append(
        thread,
        StatusBody(status="running"),
        actor_id="dmw",
        changes={"status": "running", "claim_token": "claim1"},
    )
    outcome = await worker.execute(thread)
    assert outcome.status == "paused"
    assert outcome.checkpoints[-1].calls_used == 1
    current = await store.get(thread.thread_id, value.scope)
    if direct_accept:

        async def permitted(*args):
            pass

        monkeypatch.setattr(
            "datamodel_workflow.runtime.pipeline.require_project_permission", permitted
        )
        runtime = PipelineRuntime(store, SimpleNamespace(), REGISTRY)
        with pytest.raises(InvalidRequest, match="selector differs"):
            await runtime.approve_result(
                thread.thread_id,
                value.scope,
                current.revision,
                f"{value.run_id}:annotate",
                2,
                "operation",
            )
        current = await runtime.approve_result(
            thread.thread_id,
            value.scope,
            current.revision,
            f"{value.run_id}:annotate",
            1,
            "operation",
        )
        current = await store.append(
            current,
            StatusBody(status="running"),
            actor_id="dmw",
            changes={"status": "running", "claim_token": "claim2"},
        )
        outcome = await worker.execute(current)
        assert outcome.status == "complete"
        assert outcome.checkpoints[-1].calls_used == 1
        assert (
            await store.get(thread.thread_id, value.scope)
        ).terminal_outcome == "accepted"
        assert (
            len(await store.checkpoints(await store.get(thread.thread_id, value.scope)))
            == 3
        )
        return
    current = await service.human(
        thread.thread_id,
        value.scope,
        current.revision,
        HumanInput(
            step_id="review",
            actor_id="owner",
            reason="Checked exact spans",
            payload={"decision": "accept"},
        ),
    )
    current = await store.append(
        current,
        StatusBody(status="running"),
        actor_id="dmw",
        changes={"status": "running", "claim_token": "claim2"},
    )
    assert (await worker.execute(current)).pending_step_id == "accept"
    current = await store.get(thread.thread_id, value.scope)
    current = await service.human(
        thread.thread_id,
        value.scope,
        current.revision,
        HumanInput(
            step_id="accept",
            actor_id="owner",
            reason="Accept checked spans",
            payload={"operation_id": "operation"},
        ),
    )
    current = await store.append(
        current,
        StatusBody(status="running"),
        actor_id="dmw",
        changes={"status": "running", "claim_token": "claim3"},
    )
    outcome = await worker.execute(current)
    assert outcome.status == "complete"
    assert outcome.checkpoints[-1].calls_used == 1
    current = await store.get(thread.thread_id, value.scope)
    assert len(await store.checkpoints(current)) == 3
    assert current.terminal_outcome == "accepted"
    assert current.items[: len(thread.items)] == thread.items


@pytest.mark.asyncio
async def test_unavailable_connection_returns_the_run_for_new_input():
    from datamodel_workflow.steps.kinds.installed import REGISTRY
    from datamodel_workflow.routes.pipeline_views import public_thread
    from datamodel_workflow.threads.pipeline import PipelineWorker, RunNeedsInput
    from tests.pipeline.fixtures import prepared

    store = PipelineStore(Database())
    value = await prepared(REGISTRY, name="annotation")
    thread = await store.enqueue(value, branch="main")
    thread = await store.append(
        thread,
        StatusBody(status="running"),
        actor_id="dmw",
        changes={"status": "running", "claim_token": "claim"},
    )

    async def revoked(*_):
        raise RunNeedsInput("connection_unavailable")

    outcome = await PipelineWorker(store, revoked).execute(thread)
    current = await store.get(thread.thread_id, value.scope)
    assert outcome.checkpoints == ()
    assert (current.status, current.claim_token) == ("draft", None)
    view = public_thread(current)
    assert (view.status, view.last_error) == ("needs_input", "connection_unavailable")


@pytest.mark.asyncio
async def test_cancel_during_a_provider_call_records_no_late_result():
    from gta.completion import CompletionResponse, CompletionService, Message

    from datamodel_workflow.runtime.provider import build_provider_execution
    from datamodel_workflow.steps.kinds.installed import REGISTRY
    from datamodel_workflow.steps.models import StepServices
    from datamodel_workflow.pipeline.runner import RunPorts
    from datamodel_workflow.runtime.bounded_execution import run_bounded
    from datamodel_workflow.threads.pipeline import PipelineWorker
    from tests.pipeline.fixtures import accept_result, prepared

    store = PipelineStore(Database())
    value = await prepared(REGISTRY, name="annotation")
    thread = await store.enqueue(value, branch="main")
    thread = await store.append(
        thread,
        StatusBody(status="running"),
        actor_id="dmw",
        changes={"status": "running", "claim_token": "claim"},
    )

    class CancelledWhileWaiting:
        async def complete(self, request, credentials=None):
            current = await store.get(thread.thread_id, value.scope)
            await PipelineService(store).cancel(
                thread.thread_id, value.scope, current.revision, "Owner cancelled"
            )
            return CompletionResponse(
                message=Message(
                    role="assistant",
                    content='Header:\nEntities: [Person: "Alice"]\nSubentries:',
                )
            )

        async def close(self):
            return None

    async def ports(preparation, current, save):
        return RunPorts(
            REGISTRY,
            build_provider_execution(CompletionService(CancelledWhileWaiting())),
            StepServices(run_bounded, accept=accept_result),
            save,
        )

    with pytest.raises(PipelineConflict):
        await PipelineWorker(store, ports).execute(thread)
    current = await store.get(thread.thread_id, value.scope)
    assert current.status == "cancelled"
    assert await store.checkpoints(current) == ()


def test_a_run_uses_the_configured_recipe_source_that_provides_its_recipe(
    monkeypatch,
):
    from importlib import resources

    from datamodel_workflow.datamodel.snapshots.models import SourceRequest
    from datamodel_workflow.steps.kinds.installed import REGISTRY
    from datamodel_workflow.runtime import pipeline as runtime

    def configured(name):
        return SourceRequest(
            repository="HisQu/Prompts",
            ref_type="commit",
            ref_name="a" * 40,
            path=f"recipes/{name}.yaml",
        )

    def read(source):
        name = source.path.rsplit("/", 1)[-1].removesuffix(".yaml")
        return (
            resources.files("datamodel_workflow.generation")
            .joinpath(f"prompt_sets/{name}_recipe.yaml")
            .read_text(encoding="utf-8")
        )

    monkeypatch.setattr(runtime, "read_pinned_prompt", read)
    from datamodel_workflow.threads.config import WorkflowConfig

    workflow = WorkflowConfig(
        prompt_source=configured("annotation"),
        modelling={"target_module_id": "core", "prompt_source": configured("ner_opa")},
    )
    service = runtime.PipelineRuntime(
        PipelineStore(Database()), SimpleNamespace(workflow=workflow), REGISTRY
    )
    assert service.recipe_source_for(None, "ner_opa").path == "recipes/ner_opa.yaml"
    assert service.recipe_source_for().path == "recipes/annotation.yaml"
    with pytest.raises(InvalidRequest) as failure:
        service.recipe_source_for(None, "map")
    assert failure.value.code == "recipe.source_unconfigured"


@pytest.mark.asyncio
async def test_compact_continuation_retains_history_and_latest_human_corrections():
    from datamodel_workflow.steps.models import HumanInput
    from datamodel_workflow.threads.pipeline import HumanBody

    store = PipelineStore(Database())
    service = PipelineService(store)
    scope = ThreadScope(project_id="project", owner_id="owner")
    thread = await service.create(
        "compact",
        scope,
        branch="main",
        recipe_id="recipe",
        document_ids=(),
        intent="Original",
    )
    for reason in ("Old correction", "Current correction"):
        thread = await store.append(
            thread,
            HumanBody(
                run_id="run",
                input=HumanInput(
                    step_id="review",
                    actor_id="owner",
                    reason=reason,
                    payload={"decision": "change"},
                ),
            ),
            actor_id="owner",
        )
    history = thread.items
    compacted = await service.continue_run(
        "compact", scope, thread.revision, compact=True
    )
    assert compacted.items[:-1] == history
    context = compacted.items[-1].body.context
    assert context.intent == "Original\n\nreview (change): Current correction"
    assert "Old correction" not in context.intent
    assert (await store.get("compact", scope)).items[: len(history)] == history
