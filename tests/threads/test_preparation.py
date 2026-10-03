"""Pure thread preparation preserves exact input precedence and creation events."""

import pytest

from datamodel_workflow.core.artifacts import ArtifactRef
from datamodel_workflow.core.errors import InvalidRequest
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
from datamodel_workflow.threads.preparation import (
    external_input_aliases,
    preparation_context,
)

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


@pytest.fixture(params=("pick", "external.pick"))
def history(draft, request):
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
            intent="Latest", input_references={request.param: inherited}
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
@pytest.mark.parametrize("bound_alias", ("pick", "external.pick"))
@pytest.mark.parametrize("explicit_alias", ("pick", "external.pick"))
def test_latest_continuation_and_explicit_input_precedence(
    history, intent, bound_alias, explicit_alias
):
    bound = ArtifactRef(producer_id="model", kind="model", sha256="b" * 64)
    explicit = ArtifactRef(producer_id="model", kind="model", sha256="c" * 64)
    result = StepResult(reference=bound, payload={}, report=StageReport(valid=True))
    original = history.model_dump_json()
    context = preparation_context(
        history, {bound_alias: result}, {explicit_alias: explicit}, intent=intent
    )
    assert context.intent == (
        "Latest\n\nAfter latest continuation" if intent is None else intent
    )
    assert context.input_references == {"external.pick": explicit}
    context = preparation_context(history, {bound_alias: result}, {}, intent=intent)
    assert context.input_references == {"external.pick": bound}
    assert history.model_dump_json() == original


@pytest.mark.parametrize("source", ("inherited", "bound", "explicit"))
def test_duplicate_normalized_aliases_within_one_source_are_rejected(draft, source):
    reference = ArtifactRef(producer_id="model", kind="model", sha256="a" * 64)
    aliases = {"model": reference, "external.model": reference}
    result = StepResult(reference=reference, payload={}, report=StageReport(valid=True))
    if source == "inherited":
        item = PipelineItem(
            sequence=2,
            created_at=TIMESTAMP,
            actor_id="owner",
            body=ContinuedBody(
                source_thread_id=draft.thread_id,
                source_revision=draft.revision,
                context=ContinuationContext(
                    intent="Continue", input_references=aliases
                ),
            ),
        )
        draft = draft.model_copy(update={"items": (*draft.items, item)})
    with pytest.raises(InvalidRequest) as error:
        preparation_context(
            draft,
            {key: result for key in aliases} if source == "bound" else {},
            aliases if source == "explicit" else {},
            intent=None,
        )
    assert error.value.code == "pipeline.external_input_alias_duplicate"


def test_alias_normalization_preserves_generic_values_and_rejects_duplicates():
    assert external_input_aliases({"model": 1, "external.cqs": 2}) == {
        "external.model": 1,
        "external.cqs": 2,
    }
    with pytest.raises(InvalidRequest) as error:
        external_input_aliases({"model": 1, "external.model": 2})
    assert error.value.code == "pipeline.external_input_alias_duplicate"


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
