"""Pure thread preparation preserves exact input precedence and creation events."""

import pytest

from datamodel_workflow.core.artifacts import ArtifactRef
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.text_references import document_reference
from datamodel_workflow.steps.models import StepResult
from datamodel_workflow.threads.pipeline import (
    ContinuedBody,
    ContinuationContext,
    CreatedBody,
    MessageBody,
    PipelineItem,
    RecipeThread,
    SentToDesignBody,
    linked_thread,
    new_thread,
)
from datamodel_workflow.threads.preparation import preparation_context

TIMESTAMP = "2026-10-02T10:00:00+00:00"


@pytest.fixture
def draft() -> RecipeThread:
    document = document_reference(
        project_id="project",
        corpus_id="corpus",
        document_id="doc",
        revision="v1",
        text="Alice",
    )
    creation = CreatedBody(
        recipe_id="recipe", branch="branch", documents=(document,), intent="Original"
    )
    return new_thread(
        ThreadScope(project_id="project", owner_id="owner"),
        "parent",
        creation,
        ("doc",),
        TIMESTAMP,
    )


@pytest.fixture
def history(draft):
    inherited = ArtifactRef(producer_id="model", kind="model", sha256="a" * 64)
    old = ContinuedBody(
        source_thread_id=draft.thread_id,
        source_revision=1,
        context=ContinuationContext(intent="Old", input_references={"old": inherited}),
    )
    latest = ContinuedBody(
        source_thread_id=draft.thread_id,
        source_revision=3,
        context=ContinuationContext(
            intent="Latest", input_references={"pick": inherited}
        ),
    )
    bodies = (
        old,
        MessageBody(message_id="before", text="Before latest continuation"),
        latest,
        MessageBody(message_id="after", text="After latest continuation"),
    )
    items = tuple(
        PipelineItem(sequence=index, created_at=TIMESTAMP, actor_id="owner", body=body)
        for index, body in enumerate(bodies, 2)
    )
    return draft.model_copy(update={"items": draft.items + items})


@pytest.mark.parametrize("intent", [None, "", "Replacement"])
def test_latest_continuation_and_explicit_input_precedence(history, intent):
    bound = ArtifactRef(producer_id="model", kind="model", sha256="b" * 64)
    explicit = ArtifactRef(producer_id="model", kind="model", sha256="c" * 64)
    result = StepResult(reference=bound, payload={}, report=StageReport(valid=True))
    original = history.model_dump_json()
    context = preparation_context(
        history, {"pick": result}, {"pick": explicit}, intent=intent
    )
    assert context.intent == (
        "Latest\n\nAfter latest continuation" if intent is None else intent
    )
    assert context.input_references == {"external.pick": explicit}
    # Raw-key replacement retains its earlier position; normalization then lets
    # the later already-prefixed alias win the final-key collision.
    context = preparation_context(
        history, {"external.pick": result}, {"pick": explicit}, intent=intent
    )
    assert context.input_references == {"external.pick": bound}
    assert history.model_dump_json() == original


def test_creation_timestamp_is_explicit_and_deterministic(draft):
    scope = ThreadScope(project_id=draft.project_id, owner_id=draft.owner_id)
    assert draft == new_thread(
        scope, draft.thread_id, draft.items[0].body, draft.document_ids, TIMESTAMP
    )
    assert (
        draft.created_at == draft.updated_at == draft.items[0].created_at == TIMESTAMP
    )


@pytest.mark.parametrize(
    "body",
    [
        ContinuedBody(
            source_thread_id="parent",
            source_revision=1,
            new_thread_id="continued",
            context=ContinuationContext(intent="Continue"),
        ),
        SentToDesignBody(
            source_thread_id="parent",
            source_revision=1,
            new_thread_id="design",
            recipe_id="design_recipe",
            result=ArtifactRef(producer_id="model", kind="model", sha256="a" * 64),
            reason="Rework",
        ),
    ],
)
def test_linked_draft_inherits_scope_sources_and_explicit_creation_event(draft, body):
    child = linked_thread(
        draft, body, "destination_recipe", "Destination intent", TIMESTAMP
    )
    assert child == linked_thread(
        draft, body, "destination_recipe", "Destination intent", TIMESTAMP
    )
    assert (child.project_id, child.owner_id, child.branch) == (
        draft.project_id,
        draft.owner_id,
        draft.branch,
    )
    assert (
        child.documents == draft.documents and child.document_ids == draft.document_ids
    )
    assert (
        child.recipe_id == "destination_recipe" and child.intent == "Destination intent"
    )
    assert child.thread_id == body.new_thread_id and child.items[0].body == body
    assert (
        child.created_at == child.updated_at == child.items[0].created_at == TIMESTAMP
    )
