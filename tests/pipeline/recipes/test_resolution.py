"""Recipe contracts reject invalid bindings before execution and preserve text."""

import pytest
from pydantic import BaseModel

from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.generation.prompts import PromptMessage, PromptSource
from datamodel_workflow.pipeline.context import (
    prepare,
    render,
    render_feedback,
    render_finish,
    _freeze_messages,
)
from datamodel_workflow.pipeline.models import (
    AutomationPolicy,
    PreparedStep,
    Recipe,
    RecipeStep,
)
from datamodel_workflow.pipeline.recipes import bundled_recipe, load_recipe, resolve
from datamodel_workflow.pipeline.registry import (
    InputPort,
    ResultCodec,
    StepRegistry,
    StepSpec,
)


class Result(BaseModel):
    text: str


async def check(value, frame):
    return StageReport(valid=True)


@pytest.fixture
def source():
    return PromptSource(
        repository="owner/repo",
        commit_sha="a" * 40,
        path="recipes/example.yaml",
        scope="default",
    )


@pytest.fixture
def registry():
    codec = ResultCodec("text", Result, "urn:dmw:text")
    return StepRegistry(
        {
            "create": StepSpec("create", "ai", {}, (), codec, check),
            "finish": StepSpec(
                "finish",
                "human",
                {"target": InputPort(("text",), True)},
                (),
                codec,
                check,
                terminal=True,
            ),
        }
    )


def test_recipe_resolves_shared_text_and_typed_order(source, registry):
    recipe = Recipe(
        id="example",
        source=source,
        blocks={"instruction": "Exact instructions"},
        steps=(
            RecipeStep(
                id="first",
                kind="create",
                messages=(PromptMessage(role="user", template="{block.instruction}"),),
            ),
            RecipeStep(id="last", kind="finish", inputs={"target": "first"}),
        ),
    )
    assert resolve(recipe, registry)[0].messages[0].template == "Exact instructions"


@pytest.mark.parametrize("producer", ["later", "external.unknown"])
def test_unknown_or_later_producer_is_rejected(source, registry, producer):
    recipe = Recipe(
        id="example",
        source=source,
        steps=(RecipeStep(id="last", kind="finish", inputs={"target": producer}),),
    )
    with pytest.raises(InvalidRequest) as rejected:
        resolve(recipe, registry)
    assert rejected.value.code == "recipe.input_producer_unknown"


def test_unconsumed_result_is_rejected(source, registry):
    recipe = Recipe(
        id="example",
        source=source,
        steps=(
            RecipeStep(
                id="unused",
                kind="create",
                messages=(PromptMessage(role="user", template="Create"),),
            ),
            RecipeStep(
                id="used",
                kind="create",
                messages=(PromptMessage(role="user", template="Create"),),
            ),
            RecipeStep(id="last", kind="finish", inputs={"target": "used"}),
        ),
    )
    with pytest.raises(InvalidRequest) as rejected:
        resolve(recipe, registry)
    assert rejected.value.code == "recipe.stage_not_consumed"


def test_result_content_is_data_not_template(registry):
    result = registry.codec("text").encode(
        "first", Result(text="{input.other} {{quoted}}"), StageReport(valid=True)
    )
    step = PreparedStep(
        id="last",
        kind="create",
        messages=(
            PromptMessage(role="user", template="Frozen {{literal}} {input.target}"),
        ),
    )
    rendered = render(step, {"target": result})[0].content
    assert "{input.other}" in rendered
    assert "{{quoted}}" in rendered
    assert "Frozen {literal}" in rendered


def test_authored_yaml_supports_human_steps(source):
    recipe = load_recipe(
        "id: example\nsteps:\n  - id: review\n    kind: review\n    inputs: {target: external.saved}\nexternal_inputs: {saved: text}\n",
        source,
    )
    assert recipe.steps[0].kind == "review"


def test_installed_recipes_resolve_through_same_registry(source):
    from datamodel_workflow.pipeline.kinds.installed import REGISTRY

    for name in (
        "annotation",
        "ner_opa",
        "cq_shacl",
        "map",
        "extraction",
        "edit_result",
        "cq_decision",
    ):
        assert resolve(bundled_recipe(name, source), REGISTRY)


@pytest.mark.asyncio
async def test_prepare_freezes_only_declared_context(source):
    from datamodel_workflow.core.context import DatamodelSnapshotRef
    from datamodel_workflow.core.scopes import ThreadScope
    from datamodel_workflow.core.source import SourceDocument
    from datamodel_workflow.core.text_references import (
        document_reference,
        segment_reference,
    )
    from datamodel_workflow.generation.context import CompletionSelection
    from datamodel_workflow.generation.limits import RunLimits

    reference = document_reference(
        project_id="project",
        corpus_id="corpus",
        document_id="one",
        revision="1",
        text="Latin",
    )
    document = SourceDocument(
        source_id="one",
        document=reference,
        text="Latin",
        segments=(
            segment_reference(
                document=reference, segment_id="header", text="Latin", start=0, end=5
            ),
        ),
    )
    codec = ResultCodec("text", Result, "urn:dmw:text")
    registry = StepRegistry(
        {"create": StepSpec("create", "ai", {}, ("instruction",), codec, check)}
    )
    recipe = Recipe(
        id="example",
        source=source,
        steps=(
            RecipeStep(
                id="first",
                kind="create",
                messages=(PromptMessage(role="user", template="{intent}"),),
            ),
        ),
    )
    requests = []
    mutable = {"intent": "Read {literal}"}

    async def instruction(request):
        requests.append(request.step.id)
        return mutable

    async def unused(request):
        raise AssertionError("Undeclared provider must never run")

    prepared = await prepare(
        recipe,
        (document,),
        {},
        AutomationPolicy(),
        ThreadScope(project_id="project", owner_id="owner"),
        DatamodelSnapshotRef(commit_sha="a" * 40, closure_sha256="b" * 64),
        CompletionSelection(provider="test", model="test"),
        RunLimits(),
        {"instruction": instruction, "unused": unused},
        registry=registry,
    )
    mutable["intent"] = "Changed later"
    assert requests == ["first"]
    assert set(prepared.steps[0].context) == {"instruction"}
    assert render(prepared.steps[0], {})[0].content == "Read {literal}"


def test_producer_marker_uses_bound_port(source, registry):
    recipe = Recipe(
        id="renamed",
        source=source,
        steps=(
            RecipeStep(
                id="producer",
                kind="create",
                messages=(PromptMessage(role="user", template="Create"),),
            ),
            RecipeStep(
                id="consumer",
                kind="create",
                inputs={},
                messages=(PromptMessage(role="user", template="{stage.producer}"),),
            ),
        ),
    )
    with pytest.raises(InvalidRequest) as rejected:
        resolve(recipe, registry)
    assert rejected.value.code == "recipe.input_marker_unbound"
    result = registry.codec("text").encode(
        "producer", Result(text="exact {literal}"), StageReport(valid=True)
    )
    step = PreparedStep(
        id="consumer",
        kind="create",
        inputs={"target": "producer"},
        messages=(PromptMessage(role="user", template="{stage.producer}"),),
    )
    assert "exact {literal}" in render(step, {"target": result})[0].content


def test_wildcard_input_accepts_arbitrary_registered_result(source):
    codec = ResultCodec("custom", Result, "urn:dmw:Custom")
    registry = StepRegistry(
        {
            "review": StepSpec(
                "review",
                "human",
                {"target": InputPort(("*",), True)},
                (),
                codec,
                check,
                terminal=True,
            )
        }
    )
    recipe = Recipe(
        id="custom",
        source=source,
        external_inputs={"saved": "custom"},
        steps=(
            RecipeStep(id="review", kind="review", inputs={"target": "external.saved"}),
        ),
    )
    assert resolve(recipe, registry)[0].inputs == {"target": "external.saved"}


def test_followups_freeze_context_and_preserve_exact_text():
    step = RecipeStep(
        id="create",
        kind="create",
        feedback=(PromptMessage(role="user", template="  {intent}\n{issues}  "),),
        finish=(PromptMessage(role="user", template=" {intent} "),),
    )
    frozen = _freeze_messages(step, {"intent": "Use {source}"}, {})
    prepared = PreparedStep(**frozen.model_dump(), context={})
    assert render_feedback(prepared, ())[0].content == "  Use {source}\n  "
    assert render_finish(prepared)[0].content == " Use {source} "


def test_only_authored_recipe_steps_are_loaded(source):
    with pytest.raises(InvalidRequest) as rejected:
        load_recipe("id: retired\nstages: []\n", source)
    assert rejected.value.code == "recipe.invalid_yaml"


def test_counted_example_markers_select_exact_prefix(registry):
    from datamodel_workflow.core.text_references import document_reference
    from datamodel_workflow.generation.examples import (
        AcceptedExampleGroup,
        AcceptedResultRevision,
        Example,
    )

    reference = document_reference(
        project_id="project",
        corpus_id="corpus",
        document_id="example",
        revision="1",
        text="Latin",
    )
    artifact = (
        registry.codec("text")
        .encode("producer", Result(text="example"), StageReport(valid=True))
        .reference
    )
    accepted = AcceptedResultRevision(
        operation_id="operation", run_id="run", actor_id="owner", reference=artifact
    )
    examples = tuple(
        Example(
            document=reference,
            source_text="Latin",
            accepted_output={"explanation": label, "tbox": "TBox", "abox": "ABox"},
            snapshot_sha256="b" * 64,
            score=1.0,
            accepted=accepted,
        )
        for label in ("First accepted", "Second accepted")
    )
    group = AcceptedExampleGroup(
        task="datamodel", examples=examples, selection_reason="ranked"
    ).model_dump(mode="json")
    step = RecipeStep(
        id="create",
        kind="create",
        messages=(PromptMessage(role="user", template="{examples.datamodel:1}"),),
    )
    frozen = _freeze_messages(step, {}, {"examples": {"groups": [group]}})
    content = render(PreparedStep(**frozen.model_dump()), {})[0].content
    assert "First accepted" in content
    assert "Second accepted" not in content


def test_wildcard_external_type_is_checked_after_binding(source, registry):
    recipe = Recipe(
        id="generic",
        source=source,
        external_inputs={"saved": "*"},
        steps=(
            RecipeStep(id="finish", kind="finish", inputs={"target": "external.saved"}),
        ),
    )
    assert resolve(recipe, registry)
    assert resolve(recipe, registry, {"external.saved": "text"})
    with pytest.raises(InvalidRequest) as rejected:
        resolve(recipe, registry, {"external.saved": "custom"})
    assert rejected.value.code == "recipe.input_kind_mismatch"


def test_edited_result_type_propagates_to_consumers(source, registry):
    codec = registry.codec("text")
    dynamic = StepRegistry(
        {
            **registry.specs,
            "edit": StepSpec(
                "edit",
                "human",
                {"target": InputPort(("*",), True)},
                (),
                codec,
                check,
                output_from="target",
            ),
        }
    )
    recipe = Recipe(
        id="edit",
        source=source,
        external_inputs={"saved": "*"},
        steps=(
            RecipeStep(id="edit", kind="edit", inputs={"target": "external.saved"}),
            RecipeStep(id="finish", kind="finish", inputs={"target": "edit"}),
        ),
    )
    assert resolve(recipe, dynamic, {"external.saved": "text"})
    with pytest.raises(InvalidRequest) as rejected:
        resolve(recipe, dynamic, {"external.saved": "custom"})
    assert rejected.value.code == "recipe.input_kind_mismatch"


@pytest.mark.asyncio
@pytest.mark.parametrize("corpus", ["corpus", "other"])
async def test_recipe_applicability_limits_the_corpora_it_prepares_for(source, corpus):
    from datamodel_workflow.core.context import DatamodelSnapshotRef
    from datamodel_workflow.core.scopes import ThreadScope
    from datamodel_workflow.core.source import SourceDocument
    from datamodel_workflow.core.text_references import (
        document_reference,
        segment_reference,
    )
    from datamodel_workflow.generation.context import CompletionSelection
    from datamodel_workflow.generation.limits import RunLimits

    recipe = load_recipe(
        "id: scoped\n"
        "applicability: {corpora: [{project_id: project, corpus_id: corpus}]}\n"
        "steps:\n- id: first\n  kind: create\n"
        "  messages: [{role: user, template: '{intent}'}]\n",
        source,
    )
    reference = document_reference(
        project_id="project",
        corpus_id=corpus,
        document_id="one",
        revision="1",
        text="Latin",
    )
    document = SourceDocument(
        source_id="one",
        document=reference,
        text="Latin",
        segments=(
            segment_reference(
                document=reference, segment_id="header", text="Latin", start=0, end=5
            ),
        ),
    )
    registry = StepRegistry(
        {
            "create": StepSpec(
                "create",
                "ai",
                {},
                ("instruction",),
                ResultCodec("text", Result, "urn:dmw:text"),
                check,
            )
        }
    )

    async def instruction(request):
        return {"intent": "Read"}

    async def run():
        return await prepare(
            recipe,
            (document,),
            {},
            AutomationPolicy(),
            ThreadScope(project_id="project", owner_id="owner"),
            DatamodelSnapshotRef(commit_sha="a" * 40, closure_sha256="b" * 64),
            CompletionSelection(provider="test", model="test"),
            RunLimits(),
            {"instruction": instruction},
            registry=registry,
        )

    if corpus == "corpus":
        assert (await run()).recipe.applicability is not None
        return
    with pytest.raises(InvalidRequest) as failure:
        await run()
    assert failure.value.code == "recipe.corpus_not_applicable"
