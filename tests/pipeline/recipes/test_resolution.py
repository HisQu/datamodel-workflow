"""Recipe contracts reject invalid bindings before execution and preserve text."""

import pytest
from dataclasses import replace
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
from datamodel_workflow.steps.registry import (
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


def test_execution_policy_uses_step_metadata_and_rejects_conflicts(registry):
    configured = StepRegistry(
        {
            **registry.specs,
            "configured": replace(
                registry.get("create"), kind="configured", execution_policy="first"
            ),
            "other": replace(
                registry.get("create"), kind="other", execution_policy="second"
            ),
        }
    )
    assert configured.execution_policy(("create", "finish")) is None
    assert (
        configured.execution_policy(("create", "configured", "configured")) == "first"
    )
    with pytest.raises(InvalidRequest) as rejected:
        configured.execution_policy(("configured", "other"))
    assert rejected.value.code == "recipe.execution_policy_conflict"


@pytest.mark.parametrize("kind", ("extract", "map"))
def test_installed_extraction_producers_declare_same_policy(kind):
    from datamodel_workflow.steps.kinds.installed import REGISTRY

    assert REGISTRY.execution_policy((kind, "verify_abox", "accept")) == "extraction"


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


@pytest.mark.parametrize(
    "tools,code",
    [
        (("unknown_tool",), "recipe.tool_unknown"),
        (("term_search", "term_search"), "recipe.tool_unknown"),
        (("term_search",), "recipe.tool_context"),
    ],
)
def test_later_stage_tool_rejected_before_any_execution(source, tools, code):
    from datamodel_workflow.steps.kinds.installed import REGISTRY

    recipe = bundled_recipe("ner_opa", source)
    steps = list(recipe.steps)
    steps[1] = steps[1].model_copy(update={"tools": tools})
    value = recipe.model_copy(update={"steps": tuple(steps)})
    registry = REGISTRY
    if code == "recipe.tool_context":
        from dataclasses import replace

        registry = StepRegistry(
            {
                item["kind"]: replace(REGISTRY.get(item["kind"]), needs=())
                if item["kind"] == steps[1].kind
                else REGISTRY.get(item["kind"])
                for item in REGISTRY.catalogue()
            }
        )
    with pytest.raises(InvalidRequest) as failure:
        resolve(value, registry)
    assert failure.value.code == code


@pytest.mark.asyncio
async def test_later_stage_unknown_tool_rejected_on_prepare_and_personal_save():
    from httpx import ASGITransport, AsyncClient
    from unittest.mock import Mock
    from tests.pipeline.fixtures import SOURCE, prepared
    from tests.support.prompt_routes import app_with_git
    from datamodel_workflow.runtime.prompt_repository import BranchPrompt
    from datamodel_workflow.steps.kinds.installed import REGISTRY

    recipe = bundled_recipe("ner_opa", SOURCE)
    steps = list(recipe.steps)
    steps[1] = steps[1].model_copy(update={"tools": ("unknown_tool",)})
    recipe = recipe.model_copy(update={"steps": tuple(steps)})
    with pytest.raises(InvalidRequest) as failure:
        await prepared(REGISTRY, "ner_opa", recipe=recipe)
    assert failure.value.code == "recipe.tool_unknown"
    writer = Mock()
    app = app_with_git(lambda *_: BranchPrompt("a" * 40, None, None), writer)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as http:
        response = await http.put(
            "/api/prompt-sets/personal/ner_opa",
            json={"content": recipe.model_dump_json(exclude={"source"})},
        )
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "recipe.tool_unknown"
    writer.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "tool,code",
    [
        ("term_search", "pipeline.tool_knowledge"),
        ("corpus_search", "pipeline.tool_search_scope"),
    ],
)
async def test_later_stage_unavailable_tool_context_rejected_on_prepare(tool, code):
    from tests.pipeline.fixtures import SOURCE, ontology_context, prepared, EX
    from datamodel_workflow.steps.kinds.installed import REGISTRY
    from datamodel_workflow.knowledge.config import KnowledgeConfig

    recipe = bundled_recipe("ner_opa", SOURCE)
    steps = list(recipe.steps)
    steps[1] = steps[1].model_copy(update={"tools": (tool,)})
    context = ontology_context()
    if tool == "corpus_search":
        context = context.model_copy(
            update={
                "knowledge_config": KnowledgeConfig(
                    modules=(
                        {
                            "module_id": "core",
                            "ontology_iri": EX + "ontology",
                            "repository": "owner/model",
                            "path": "core.ttl",
                            "owned_namespaces": (EX,),
                        },
                    )
                ),
                "tool_context_budget": 100_000,
            }
        )
    with pytest.raises(InvalidRequest) as failure:
        await prepared(
            REGISTRY,
            "ner_opa",
            recipe=recipe.model_copy(update={"steps": tuple(steps)}),
            context=context,
        )
    assert failure.value.code == code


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
    from datamodel_workflow.steps.kinds.installed import REGISTRY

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
    from datamodel_workflow.core.limits import RunLimits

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


def test_followups_freeze_context_and_preserve_exact_text(registry):
    step = RecipeStep(
        id="create",
        kind="create",
        feedback=(PromptMessage(role="user", template="  {intent}\n{issues}  "),),
        finish=(PromptMessage(role="user", template=" {intent} "),),
    )
    frozen = _freeze_messages(step, {"intent": "Use {source}"}, {}, registry)
    prepared = PreparedStep(**frozen.model_dump(), context={})
    assert render_feedback(prepared, ())[0].content == "  Use {source}\n  "
    assert render_finish(prepared)[0].content == " Use {source} "


def test_only_authored_recipe_steps_are_loaded(source):
    with pytest.raises(InvalidRequest) as rejected:
        load_recipe("id: retired\nstages: []\n", source)
    assert rejected.value.code == "recipe.invalid_yaml"


@pytest.mark.parametrize("marker", ("{examples.reference:1}", "{examples:1}"))
@pytest.mark.parametrize("formatter", ("installed", "custom", "missing"))
def test_counted_example_markers_select_exact_prefix(registry, marker, formatter):
    from datamodel_workflow.core.text_references import document_reference
    from datamodel_workflow.knowledge.examples import (
        AcceptedExampleGroup,
        AcceptedResultRevision,
        Example,
    )
    from datamodel_workflow.steps.kinds.installed import REGISTRY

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
        result_type="model",
        slot_id="reference",
        examples=examples,
        selection_reason="ranked",
    ).model_dump(mode="json")
    step = RecipeStep(
        id="create",
        kind="model",
        messages=(PromptMessage(role="user", template=marker),),
    )
    selected = REGISTRY
    if formatter != "installed":
        callback = (
            (
                lambda index, example: (
                    f"Registered {index}: {example.accepted_output['explanation']}"
                )
            )
            if formatter == "custom"
            else None
        )
        selected = replace(
            REGISTRY,
            external_codecs={
                **REGISTRY.external_codecs,
                "model": replace(REGISTRY.codec("model"), example_formatter=callback),
            },
        )
    if formatter == "missing":
        with pytest.raises(InvalidRequest) as rejected:
            _freeze_messages(step, {}, {"examples": {"groups": [group]}}, selected)
        assert rejected.value.code == "recipe.example_formatter"
        return
    frozen = _freeze_messages(step, {}, {"examples": {"groups": [group]}}, selected)
    content = render(PreparedStep(**frozen.model_dump()), {})[0].content
    assert "First accepted" in content
    assert "Second accepted" not in content
    if formatter == "custom":
        assert content == "Registered 1: First accepted"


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
    from datamodel_workflow.core.limits import RunLimits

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
