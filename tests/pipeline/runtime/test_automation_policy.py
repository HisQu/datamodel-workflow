"""Recipe defaults and explicit run overrides share preparation and preview."""

from types import SimpleNamespace
from dataclasses import replace

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.projects.config import ProjectConfig
from datamodel_workflow.runtime.ontology_branches import BranchNotFoundError
from datamodel_workflow.pipeline.context import prepare, verify_prepared
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.steps.registry import StepRegistry
from datamodel_workflow.pipeline.models import AutomationPolicy
from datamodel_workflow.runtime.pipeline import PipelineRuntime
from datamodel_workflow.pipeline.models import PrepareCommand
from datamodel_workflow.runtime.pipeline_storage import PipelineStore
from datamodel_workflow.runtime.settings.application import ApplicationSettings
from datamodel_workflow.routes.pipeline import RunRecipe, create_pipeline_router
from datamodel_workflow.threads.pipeline import RecipeThread
from tests.pipeline.fixtures import Database, SCOPE, SOURCE, prepared, source_document


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "override", [None, AutomationPolicy(), AutomationPolicy(human_steps=("annotate",))]
)
@pytest.mark.parametrize("execution_policy", (None, "extraction"))
async def test_single_and_batch_preview_resolve_identical_policy(
    monkeypatch, override, execution_policy
):
    baseline = await prepared(REGISTRY, name="annotation")
    authored = AutomationPolicy(automatic_acceptance=True, human_steps=("annotate",))
    recipe = baseline.recipe.model_copy(update={"automation": authored})
    contexts = baseline.steps[0].context
    received_intents = []
    received_policies = []
    branches = []

    async def resolve_branch(branch):
        branches.append(branch)

    monkeypatch.setattr(
        "datamodel_workflow.runtime.pipeline.resolve_branch_context", resolve_branch
    )

    async def context(*args, **kwargs):
        received_intents.append(kwargs["intent"])
        received_policies.append(kwargs["validation_policy"])

        def provider(value):
            async def provide(request):
                if isinstance(value, dict) and "documents" in value:
                    return {
                        **value,
                        "documents": [
                            doc.model_dump(mode="json") for doc in request.documents
                        ],
                    }
                return value

            return provide

        return baseline.snapshot, {
            key: provider(
                kwargs["instruction"].model_dump(mode="json")
                if key == "instruction"
                else value
            )
            for key, value in contexts.items()
        }

    async def documents(ids, scope, settings):
        return tuple((source_document(id).document, source_document(id)) for id in ids)

    monkeypatch.setattr(
        "datamodel_workflow.runtime.pipeline.read_pinned_prompt",
        lambda source: "pinned",
    )
    monkeypatch.setattr(
        "datamodel_workflow.runtime.pipeline.load_recipe", lambda text, source: recipe
    )
    monkeypatch.setattr(
        "datamodel_workflow.runtime.pipeline_context.build_context", context
    )
    monkeypatch.setattr(
        "datamodel_workflow.runtime.pipeline.load_thread_documents", documents
    )
    monkeypatch.setattr(
        "datamodel_workflow.runtime.pipeline.source_document",
        lambda reference, value: value,
    )
    runtime = PipelineRuntime.__new__(PipelineRuntime)
    runtime.registry = StepRegistry(
        {
            **REGISTRY.specs,
            "annotate": replace(
                REGISTRY.get("annotate"), execution_policy=execution_policy
            ),
        },
        REGISTRY.external_codecs,
    )
    runtime.store = PipelineStore(Database())
    runtime.settings = ApplicationSettings(
        workflow={
            "max_batch_documents": 3,
            "estimated_output_tokens": 1000,
            "feedback_limit": 0,
            "request_token_budget": 100000,
            "worker": {"run_timeout_seconds": 60},
            "extraction": {
                "prompt_source": {
                    "repository": SOURCE.repository,
                    "ref_type": "commit",
                    "ref_name": SOURCE.commit_sha,
                    "path": SOURCE.path,
                },
                "feedback_limit": 0,
                "request_token_budget": 90000,
                "max_output_tokens": 500,
                "max_total_estimated_tokens": 91000,
                "deadline_seconds": 45,
            },
        }
    )

    async def permitted(*args):
        pass

    runtime.authorize = permitted

    async def unmanaged(*args):
        return None

    monkeypatch.setattr(
        "datamodel_workflow.runtime.pipeline.require_project_permission", permitted
    )
    monkeypatch.setattr(
        "datamodel_workflow.runtime.pipeline.load_current_project_revision", unmanaged
    )
    monkeypatch.setattr(
        "datamodel_workflow.runtime.pipeline.require_selection_route",
        lambda *args: None,
    )
    command = PrepareCommand(
        recipe_id=recipe.id,
        recipe_source=SOURCE,
        selection=baseline.selection if override == AutomationPolicy() else None,
        automation=override,
    )
    thread = RecipeThread(
        **SCOPE.model_dump(),
        thread_id="thread",
        branch="main",
        recipe_id=recipe.id,
        revision=1,
        status="draft",
        items=(),
        document_ids=("doc1",),
    )
    from datamodel_workflow.threads.pipeline import (
        ContinuedBody,
        ContinuationContext,
        MessageBody,
        PipelineItem,
    )

    thread = thread.model_copy(
        update={
            "items": (
                PipelineItem(
                    sequence=1,
                    created_at="now",
                    actor_id="owner",
                    body=ContinuedBody(
                        source_thread_id="old",
                        source_revision=1,
                        compact=True,
                        context=ContinuationContext(intent="Reviewed correction"),
                    ),
                ),
                PipelineItem(
                    sequence=2,
                    created_at="now",
                    actor_id="owner",
                    body=MessageBody(message_id="later", text="Later instruction"),
                ),
            )
        }
    )
    single = await runtime._prepare_for(thread, command)
    policy = runtime.settings.workflow.extraction
    assert received_policies[-1] == (policy.policy if execution_policy else None)
    assert single.limits.request_token_budget == (90000 if execution_policy else 100000)
    assert single.limits.deadline_seconds == (45 if execution_policy else 60)
    assert received_intents[-1] == "Reviewed correction\n\nLater instruction"
    assert single.steps[0].context["instruction"]["intent"] == received_intents[-1]
    await runtime._prepare_for(
        thread, command.model_copy(update={"intent": "Explicit"})
    )
    assert received_intents[-1] == "Explicit"

    batch = await runtime.preview_batch(
        SCOPE,
        command.model_copy(
            update={"intent": single.steps[0].context["instruction"]["intent"]}
        ),
        branch="main",
        document_ids=("doc1", "doc2", "doc3"),
    )
    expected = authored if override is None else override
    assert branches == ["main"] * 5
    assert single.automation == expected
    assert single.selection == command.selection
    assert all(run.automation == expected for run in batch)
    assert single.input_sha256 == batch[0].input_sha256
    for run in (single, *batch):
        verify_prepared(run)


@pytest.mark.asyncio
async def test_manual_ai_payload_has_the_shared_human_rejection():
    from datamodel_workflow.pipeline.runner import RunPorts, run
    from datamodel_workflow.runtime.bounded_execution import run_bounded
    from datamodel_workflow.runtime.provider import build_provider_execution
    from datamodel_workflow.steps.models import HumanInput, StepServices

    value = await prepared(
        REGISTRY,
        name="annotation",
        automation=AutomationPolicy(human_steps=("annotate",)),
    )
    checkpoints = []

    async def save(checkpoint):
        checkpoints.append(checkpoint)

    with pytest.raises(InvalidRequest) as failure:
        await run(
            value,
            RunPorts(
                REGISTRY,
                build_provider_execution(None),
                StepServices(run_bounded),
                save,
            ),
            human_inputs={
                "annotate": HumanInput(
                    step_id="annotate",
                    actor_id=SCOPE.owner_id,
                    reason="Manually annotate the source",
                    payload={},
                )
            },
        )
    assert failure.value.code == "pipeline.human_payload"
    assert checkpoints == []


@pytest.mark.asyncio
@pytest.mark.parametrize("manual", [False, True])
async def test_executor_resolves_provider_only_for_automatic_ai(manual):
    from datamodel_workflow.runtime.pipeline import PipelineExecutor
    from datamodel_workflow.runtime.pipeline_storage import PipelineStore
    from datamodel_workflow.threads.pipeline import StatusBody
    from tests.pipeline.fixtures import Database

    value = await prepared(
        REGISTRY,
        name="ner_opa",
        automation=AutomationPolicy(
            human_steps=("annotate", "plan", "turtle") if manual else ("annotate",)
        ),
    )
    database = Database()
    store = PipelineStore(database)
    thread = await store.enqueue(value, branch="main")
    thread = await store.append(
        thread,
        StatusBody(status="running"),
        actor_id="dmw",
        changes={"status": "running", "claim_token": "claim"},
    )

    async def allow(*args):
        pass

    executor = PipelineExecutor(
        REGISTRY,
        project=ProjectConfig(),
        connections=SimpleNamespace(),
        usage=SimpleNamespace(),
        access=SimpleNamespace(
            database=database, settings=None, require_frozen_sources=allow
        ),
    )
    calls = []

    async def provider(*args, **kwargs):
        calls.append("provider")
        return None, None

    executor._provider = provider
    await executor(value, thread, allow)
    assert calls == ([] if manual else ["provider"])


@pytest.mark.asyncio
@pytest.mark.parametrize("endpoint", ["/api/runs", "/api/runs/preview"])
async def test_preparation_rejects_unresolved_branch_before_recipe_io(
    monkeypatch, endpoint
):
    baseline = await prepared(REGISTRY, name="annotation")
    thread = RecipeThread(
        **SCOPE.model_dump(),
        thread_id="thread",
        branch="deleted",
        recipe_id="annotation",
        revision=1,
        status="draft",
        items=(),
    )

    async def get(*args):
        return thread

    async def reject(branch):
        assert branch == thread.branch
        raise BranchNotFoundError(branch)

    monkeypatch.setattr(
        "datamodel_workflow.runtime.pipeline.resolve_branch_context", reject
    )
    runtime = PipelineRuntime.__new__(PipelineRuntime)
    runtime.store = SimpleNamespace(get=get)
    runtime.authorize = None
    runtime.settings = ApplicationSettings()

    async def factory():
        return runtime

    app = FastAPI()
    app.include_router(
        create_pipeline_router(service_factory=factory, scope=lambda: SCOPE)
    )
    command = RunRecipe(
        thread_id="thread",
        expected_revision=1,
        recipe_id="annotation",
        document_ids=("doc-A",),
        recipe_source=SOURCE,
        selection=baseline.selection,
    )
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as http:
        response = await http.post(
            endpoint, json=command.model_dump(mode="json", exclude_unset=True)
        )
    assert response.status_code == 404
    assert response.json()["detail"] == {
        "code": "not_found",
        "message": "Requested resource was not found.",
    }


@pytest.mark.asyncio
async def test_inherited_policy_validates_step_names():
    baseline = await prepared(REGISTRY, name="annotation")
    recipe = baseline.recipe.model_copy(
        update={"automation": AutomationPolicy(human_steps=("missing",))}
    )
    with pytest.raises(InvalidRequest) as failure:
        await prepare(
            recipe,
            baseline.documents,
            {},
            None,
            SCOPE,
            baseline.snapshot,
            baseline.selection,
            baseline.limits,
            {},
            registry=REGISTRY,
        )
    assert failure.value.code == "pipeline.automation_step"


def test_run_transport_preserves_omitted_and_explicit_empty_policy():
    fields = dict(recipe_id="annotation", thread_id="thread", expected_revision=1)
    assert RunRecipe(**fields).automation is None
    assert RunRecipe(**fields, automation={}).automation == AutomationPolicy()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "policy",
    [None, {}, {"automatic_acceptance": False}, {"automatic_acceptance": True}],
)
async def test_batch_transport_preserves_checkbox_policy(policy):
    from datamodel_workflow.routes.thread_batches import BatchRequest, batch_command

    fields = dict(document_ids=["doc1"], intent="Annotate", recipe_id="annotation")
    body = (
        BatchRequest(**fields)
        if policy is None
        else BatchRequest(**fields, automation=policy)
    )
    command = await batch_command(SimpleNamespace(), body, SCOPE)
    expected = None if policy is None else AutomationPolicy(**policy)
    assert command.automation == expected
