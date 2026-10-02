"""Recipe defaults and explicit run overrides share preparation and preview."""

from types import SimpleNamespace

import pytest

from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.pipeline.context import prepare, verify_prepared
from datamodel_workflow.pipeline.kinds.installed import REGISTRY
from datamodel_workflow.pipeline.models import AutomationPolicy
from datamodel_workflow.runtime.pipeline import PipelineRuntime, PrepareCommand
from datamodel_workflow.routes.pipeline import RunRecipe
from datamodel_workflow.threads.pipeline import RecipeThread
from tests.pipeline.fixtures import SCOPE, SOURCE, prepared, source_document


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "override", [None, AutomationPolicy(), AutomationPolicy(human_steps=("annotate",))]
)
async def test_single_and_batch_preview_resolve_identical_policy(monkeypatch, override):
    baseline = await prepared(REGISTRY, name="annotation")
    authored = AutomationPolicy(automatic_acceptance=True, human_steps=("annotate",))
    recipe = baseline.recipe.model_copy(update={"automation": authored})
    contexts = baseline.steps[0].context
    received_intents = []

    async def context(*args, **kwargs):
        received_intents.append(kwargs["intent"])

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
            key: provider(value) for key, value in contexts.items()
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
    runtime.registry = REGISTRY
    runtime.store = SimpleNamespace(database=None)
    runtime.settings = SimpleNamespace(
        project=SimpleNamespace(connection_policy=None),
        workflow=SimpleNamespace(
            max_batch_documents=3,
            max_output_tokens=None,
            estimated_output_tokens=1000,
            feedback_limit=0,
            request_token_budget=100000,
            worker=SimpleNamespace(run_timeout_seconds=60),
        ),
    )
    monkeypatch.setattr(
        "datamodel_workflow.runtime.pipeline.require_selection_route",
        lambda *args: None,
    )
    command = PrepareCommand(
        recipe_id=recipe.id,
        recipe_source=SOURCE,
        selection=baseline.selection,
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
    assert received_intents[-1] == "Reviewed correction\n\nLater instruction"
    await runtime._prepare_for(
        thread, command.model_copy(update={"intent": "Explicit"})
    )
    assert received_intents[-1] == "Explicit"

    batch = await runtime.preview_batch(
        SCOPE, command, branch="main", document_ids=("doc1", "doc2", "doc3")
    )
    expected = authored if override is None else override
    assert single.automation == expected
    assert all(run.automation == expected for run in batch)
    assert single.input_sha256 == batch[0].input_sha256
    for run in (single, *batch):
        verify_prepared(run)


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
