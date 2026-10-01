"""Recorded prompt inserts survive code changes and stay bound to one attempt."""

from datamodel_workflow.runtime.bounded_execution import run_bounded

from tests.support.modelling import (
    modelling_context,
    modelling_evidence,
    modelling_instruction,
    modelling_reuse,
    modelling_target,
)
from datamodel_workflow.generation.checking import DraftEditScope, EvidenceRequirements

from datamodel_workflow.generation.execution import ProviderExecution

import json
from dataclasses import replace

import pytest
import yaml
from gta.completion import CompletionResponse, CompletionService, Message, MockAdapter
from pydantic import ValidationError

from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from datamodel_workflow.extraction.candidate import prepare_candidate
from datamodel_workflow.extraction.engine import run_extraction
from datamodel_workflow.extraction.prepared import (
    PreparedExtractionRun,
    prepare_extraction,
)
from datamodel_workflow.generation.examples import AcceptedExampleGroup
from datamodel_workflow.generation.context import (
    CompletionSelection,
    SourceSection,
    WorkflowContextChoice,
)
from datamodel_workflow.generation.modelling import prepare_modelling, run_modelling
from datamodel_workflow.generation.modelling_inputs import (
    AnnotationSourceInput,
    PreparedModellingRun,
    require_prepared_identity,
)
from datamodel_workflow.generation.modelling_render import (
    _values,
    first_modelling_stage_messages,
    render_modelling_stage_messages,
)
from datamodel_workflow.generation.prompts import (
    bundled_annotation_prompt,
    bundled_cq_prompt,
    bundled_modelling_prompt,
    parse_prompt_set,
)
from tests.support.extraction import (
    PROMPT,
    SOURCE as EXTRACT_SOURCE,
    extraction_contract,
    extraction_source,
)
from tests.support.modelling import (
    SOURCE,
    cq_response,
    modelling_inputs,
    source_document,
)
from datamodel_workflow.threads.prepared import prepared_payload


def _fail_builder(*args, **kwargs):
    pytest.fail("execution rebuilt static prompt inputs using current code")


@pytest.mark.asyncio
async def test_saved_context_and_literal_markers_survive_current_builder_changes(
    monkeypatch,
) -> None:
    from datamodel_workflow.generation import modelling, modelling_render

    inputs = modelling_inputs(
        context=modelling_context(guidelines="Guideline literal {sources}."),
        instruction=modelling_instruction(
            intent="Compare the literal {workflow_context} and {{input.plan}}.",
            correction="Keep literal {proposal_schema} in the question.",
        ),
    )
    prepared = prepare_modelling(inputs, prompt_yaml=bundled_cq_prompt(), source=SOURCE)
    expected = first_modelling_stage_messages(prepared)[0][1]
    for name in ("_values", "_stage_values", "_example_values"):
        monkeypatch.setattr(modelling_render, name, _fail_builder)
    monkeypatch.setattr(modelling, "prepare_prompt", _fail_builder)
    monkeypatch.setattr(modelling, "resolve_installed_pipeline", _fail_builder)
    restored = PreparedModellingRun.model_validate_json(prepared.model_dump_json())
    assert first_modelling_stage_messages(restored)[0][1] == expected
    adapter = MockAdapter(
        [CompletionResponse(message=Message(role="assistant", content=cq_response()))]
    )
    result = await run_modelling(
        restored,
        execution=ProviderExecution(CompletionService(adapter)),
        bounded_executor=run_bounded,
    )
    assert result.status == "proposed"
    assert adapter.requests[0].messages == expected
    text = "\n".join(message.content or "" for message in expected)
    assert (
        inputs.instruction.intent in text
        and inputs.instruction.correction in text
        and inputs.context.guidelines in text
    )


@pytest.mark.parametrize(
    "marker, task",
    [
        ("{examples:1}", "annotation"),
        ("{examples.annotation:1}", "annotation"),
        ("{examples.datamodel:1}", "datamodel"),
    ],
)
def test_empty_example_text_uses_recorded_bytes_after_formatter_change(
    monkeypatch, marker, task
) -> None:
    from datamodel_workflow.generation import modelling_render, prompts

    recipe = yaml.safe_load(bundled_cq_prompt())
    recipe["stages"][0]["messages"][-1]["template"] += "\n" + marker
    prepared = prepare_modelling(
        modelling_inputs(
            reuse=modelling_reuse(
                example_groups=(
                    AcceptedExampleGroup(
                        task=task,
                        examples=(),
                        requested_count=1,
                        selection_reason="no_eligible_examples",
                    ),
                )
            )
        ),
        prompt_yaml=yaml.safe_dump(recipe),
        source=SOURCE,
    )
    expected = first_modelling_stage_messages(prepared)[0][1]
    assert (
        marker[1 : marker.index(":")]
        in prepared.resolved_workflow.rendered_inputs.example_fallbacks
    )
    monkeypatch.setattr(prompts, "empty_example_text", _fail_builder)
    monkeypatch.setattr(modelling_render, "empty_example_text", _fail_builder)
    restored = PreparedModellingRun.model_validate_json(prepared.model_dump_json())
    assert first_modelling_stage_messages(restored)[0][1] == expected


def test_frozen_graph_cannot_be_borrowed_from_another_attempt() -> None:
    first = prepare_modelling(
        modelling_inputs(), prompt_yaml=bundled_cq_prompt(), source=SOURCE
    )
    second = prepare_modelling(
        modelling_inputs(
            instruction=modelling_instruction(correction="Restrict the question.")
        ),
        prompt_yaml=bundled_cq_prompt(),
        source=SOURCE,
    )
    borrowed = second.model_copy(
        update={
            "resolved_workflow": first.resolved_workflow,
            "resolved_workflow_sha256": first.resolved_workflow_sha256,
        }
    )
    with pytest.raises(IntegrityViolation) as rejection:
        require_prepared_identity(borrowed)
    assert rejection.value.code == "integrity_violation"


def test_twenty_unicode_annotation_sources_share_large_context_and_source_values_once() -> (
    None
):
    sources = tuple(
        source_document(f"s{index}", f"Source {index}. " + "🐿" * 24950)
        for index in range(20)
    )
    recipe = yaml.safe_load(bundled_modelling_prompt())
    annotation = yaml.safe_load(bundled_annotation_prompt())["stages"][0]
    annotation["messages"][-1]["template"] += "\nExact sources: {sources}"
    recipe["stages"][0]["inputs"] = {"annotations": annotation["id"]}
    recipe["stages"][0]["messages"][-1]["template"] += "\n{input.annotations}"
    recipe["stages"].insert(0, annotation)
    context = "Distinct context marker. " * 2000
    inputs = modelling_inputs(
        evidence=modelling_evidence(
            sources=sources,
            annotation_sources=tuple(
                AnnotationSourceInput(
                    source_id=source.source_id,
                    allowed_labels=("Person",),
                    header=SourceSection(
                        text=source.text, start=0, end=len(source.text)
                    ),
                )
                for source in sources
            ),
        ),
        context=modelling_context(context_text=context),
    )
    prepared = prepare_modelling(
        inputs, prompt_yaml=yaml.safe_dump(recipe), source=SOURCE
    )
    frozen = prepared.resolved_workflow.rendered_inputs
    assert frozen.common_values["datamodel.relevant"] == context
    assert len(frozen.units) == 22
    assert all(
        "sources" not in unit.values and "datamodel.relevant" not in unit.values
        for unit in frozen.units
    )
    assert frozen.model_dump_json().count("Distinct context marker.") == 2000
    assert len(frozen.model_dump_json()) < 3 * (
        len(frozen.common_values["sources"]) + len(context)
    )
    assert (
        len(json.dumps(prepared_payload(prepared), ensure_ascii=False).encode("utf-8"))
        < 7 * 1024 * 1024
    )


def test_annotation_formatting_reuses_exact_raw_sections_with_literal_braces(
    monkeypatch,
) -> None:
    from datamodel_workflow.generation import modelling_render

    header, first, second = (
        "Header 🐿 {sources}",
        "One {input.plan}",
        "Two {{guidelines}}",
    )
    source = source_document("s1", "\n".join((header, first, second)))
    offset = len(header) + 1
    sections = AnnotationSourceInput(
        source_id=source.source_id,
        allowed_labels=("Person",),
        header=SourceSection(text=header, start=0, end=len(header)),
        subentries=(
            SourceSection(text=first, start=offset, end=offset + len(first)),
            SourceSection(
                text=second, start=offset + len(first) + 1, end=len(source.text)
            ),
        ),
    )
    recipe = yaml.safe_load(bundled_modelling_prompt())
    annotation = yaml.safe_load(bundled_annotation_prompt())["stages"][0]
    recipe["stages"][0]["inputs"] = {"annotations": annotation["id"]}
    recipe["stages"][0]["messages"][-1]["template"] += "\n{input.annotations}"
    recipe["stages"].insert(0, annotation)
    inputs = modelling_inputs(
        evidence=modelling_evidence(sources=(source,), annotation_sources=(sections,))
    )
    authored = parse_prompt_set(yaml.safe_dump(recipe))
    expected = render_modelling_stage_messages(
        authored, authored.stages[0], inputs, _values(inputs), source_id="s1"
    )
    prepared = prepare_modelling(
        inputs, prompt_yaml=yaml.safe_dump(recipe), source=SOURCE
    )
    for name in ("_values", "_stage_values", "_example_values"):
        monkeypatch.setattr(modelling_render, name, _fail_builder)
    restored = PreparedModellingRun.model_validate_json(prepared.model_dump_json())
    assert first_modelling_stage_messages(restored)[0][1] == expected
    text = "\n".join(message.content or "" for message in expected)
    assert (
        header in text
        and f'Subentry 1: "{first}"' in text
        and f'Subentry 2: "{second}"' in text
    )
    workflow = restored.resolved_workflow
    unit = workflow.rendered_inputs.units[0]
    damaged_unit = unit.model_copy(
        update={
            "annotation_format": unit.annotation_format.model_copy(
                update={"subentry_prefixes": ()}
            )
        }
    )
    damaged_inputs = workflow.rendered_inputs.model_copy(
        update={"units": (damaged_unit, *workflow.rendered_inputs.units[1:])}
    )
    damaged_workflow = workflow.model_copy(update={"rendered_inputs": damaged_inputs})
    damaged = restored.model_copy(
        update={
            "resolved_workflow": damaged_workflow,
            "resolved_workflow_sha256": json_sha256(
                damaged_workflow.model_dump(mode="json")
            ),
        }
    )
    with pytest.raises(IntegrityViolation) as rejection:
        first_modelling_stage_messages(damaged)
    assert rejection.value.code == "integrity_violation"


@pytest.mark.parametrize("interpretation", [False, True])
def test_policy_prose_is_editable_while_context_records_selected_facts(
    interpretation,
) -> None:
    recipe = yaml.safe_load(bundled_cq_prompt())
    recipe["blocks"]["workflow_policy"] = (
        "My reviewed policy text. Facts: {workflow_context}"
    )
    inputs = modelling_inputs(
        context=modelling_context(
            context_choice=WorkflowContextChoice(schema_term_mode="existing_only")
        ),
        instruction=modelling_instruction(
            evidence=EvidenceRequirements(interpretation_allowed=interpretation)
        ),
        target=modelling_target(
            edit=DraftEditScope(
                **{
                    **modelling_target().edit.model_dump(),
                    "schema_term_mode": "existing_only",
                }
            )
        ),
    )
    prepared = prepare_modelling(
        inputs, prompt_yaml=yaml.safe_dump(recipe), source=SOURCE
    )
    frozen = prepared.resolved_workflow.rendered_inputs
    facts = json.loads(frozen.common_values["workflow_context"])
    assert facts["interpretation_allowed"] is interpretation
    assert facts["schema_term_mode"] == "existing_only"
    text = "\n".join(
        message.content or ""
        for message in first_modelling_stage_messages(prepared)[0][1]
    )
    assert "My reviewed policy text." in text
    assert "Do not expand abbreviations" not in text
    assert "Do not propose new schema terms" not in text
    original = prepare_modelling(inputs, prompt_yaml=bundled_cq_prompt(), source=SOURCE)
    assert prepared.resolved_workflow_sha256 != original.resolved_workflow_sha256


@pytest.mark.parametrize("marker", ["{interpretation_policy}", "No workflow facts"])
def test_old_or_missing_policy_marker_requires_explicit_recipe_upgrade(marker) -> None:
    recipe = yaml.safe_load(bundled_cq_prompt())
    recipe["blocks"]["workflow_policy"] = marker
    content = yaml.safe_dump(recipe)
    parse_prompt_set(content)  # Historical authored text remains readable.
    with pytest.raises(InvalidRequest) as failure:
        prepare_modelling(
            modelling_inputs(
                instruction=modelling_instruction(correction="Apply this correction.")
            ),
            prompt_yaml=content,
            source=SOURCE,
        )
    assert failure.value.code == (
        "recipe.legacy_interpretation_policy"
        if marker == "{interpretation_policy}"
        else "recipe.workflow_context_required"
    )


@pytest.mark.parametrize(
    "missing",
    [
        "resolved_workflow",
        "resolved_workflow_sha256",
        "rendered_inputs",
        "input_sha256",
    ],
)
def test_saved_modelling_preparation_requires_current_frozen_identities(
    missing: str,
) -> None:
    prepared = prepare_modelling(
        modelling_inputs(), prompt_yaml=bundled_cq_prompt(), source=SOURCE
    )
    payload = prepared.model_dump(mode="json")
    assert PreparedModellingRun.model_validate_json(json.dumps(payload)) == prepared
    target = (
        payload
        if missing.startswith("resolved_workflow")
        else payload["resolved_workflow"]
    )
    target.pop(missing)
    expected = (missing,) if target is payload else ("resolved_workflow", missing)
    with pytest.raises(ValidationError) as failure:
        PreparedModellingRun.model_validate_json(json.dumps(payload))
    assert [(error["type"], error["loc"]) for error in failure.value.errors()] == [
        ("missing", expected)
    ]


@pytest.mark.parametrize(
    "obsolete",
    [
        "examples",
        "example_task",
        "example_requested_count",
        "example_selection_reason",
        "example_selection_warnings",
    ],
)
def test_saved_modelling_input_rejects_archived_example_fields(obsolete: str) -> None:
    prepared = prepare_modelling(
        modelling_inputs(), prompt_yaml=bundled_cq_prompt(), source=SOURCE
    )
    payload = prepared.model_dump(mode="json")
    assert PreparedModellingRun.model_validate_json(json.dumps(payload)) == prepared
    payload["inputs"][obsolete] = []
    with pytest.raises(ValidationError) as failure:
        PreparedModellingRun.model_validate_json(json.dumps(payload))
    assert [(error["type"], error["loc"]) for error in failure.value.errors()] == [
        ("extra_forbidden", ("inputs", obsolete)),
    ]


def test_saved_resolved_prompt_rejects_version_one() -> None:
    prepared = prepare_modelling(
        modelling_inputs(), prompt_yaml=bundled_cq_prompt(), source=SOURCE
    )
    payload = prepared.model_dump(mode="json")
    assert PreparedModellingRun.model_validate_json(json.dumps(payload)) == prepared
    payload["resolved_workflow"]["prompt_set"]["schema_version"] = 1
    with pytest.raises(ValidationError) as failure:
        PreparedModellingRun.model_validate_json(json.dumps(payload))
    assert [(error["type"], error["loc"]) for error in failure.value.errors()] == [
        ("literal_error", ("resolved_workflow", "prompt_set", "schema_version")),
    ]


def test_frozen_unit_keys_and_missing_static_values_are_rejected() -> None:
    prepared = prepare_modelling(
        modelling_inputs(), prompt_yaml=bundled_cq_prompt(), source=SOURCE
    )
    for change in ("unit", "value"):
        payload = prepared.model_dump(mode="json")
        frozen = payload["resolved_workflow"]["rendered_inputs"]
        if change == "unit":
            frozen["units"][0]["source_id"] = "another-source"
        else:
            frozen["common_values"].pop("workflow_context")
        with pytest.raises(ValidationError):
            PreparedModellingRun.model_validate_json(json.dumps(payload))


@pytest.mark.asyncio
async def test_extraction_uses_saved_bytes_without_reauthoring_or_current_schema(
    monkeypatch,
) -> None:
    from datamodel_workflow.extraction import candidate as candidates, engine

    candidate = prepare_candidate(
        prompt_source=EXTRACT_SOURCE, prompt_text=PROMPT, contract=extraction_contract()
    )
    prepared = prepare_extraction(
        candidate,
        source=extraction_source(),
        intent="Use literal {sources}.",
        selection=CompletionSelection(provider="test", model="test"),
    )
    for owner, name in (
        (engine, "_contract_context"),
        (candidates, "parse_prompt_set"),
        (candidates, "resolve_installed_pipeline"),
    ):
        monkeypatch.setattr(owner, name, _fail_builder)
    restored = PreparedExtractionRun.model_validate_json(prepared.model_dump_json())
    adapter = MockAdapter(
        [CompletionResponse(message=Message(role="assistant", content="invalid"))] * 2
    )
    result = await run_extraction(
        restored, service=CompletionService(adapter), bounded_executor=run_bounded
    )
    assert not result.report.valid
    assert adapter.requests[0].messages == prepared.messages
    assert "{sources}" in "\n".join(
        message.content or "" for message in prepared.messages
    )
    assert '"instruction"' not in prepared.messages[0].content
    damaged = replace(
        candidate, prompt_set=candidate.prompt_set.model_copy(update={"id": "changed"})
    )
    with pytest.raises(IntegrityViolation) as failure:
        candidates.verify_candidate(damaged)
    assert failure.value.code == ("integrity_violation")


@pytest.mark.asyncio
async def test_extraction_messages_are_bound_to_content_and_input() -> None:
    candidate = prepare_candidate(
        prompt_source=EXTRACT_SOURCE, prompt_text=PROMPT, contract=extraction_contract()
    )
    prepared = prepare_extraction(
        candidate,
        source=extraction_source(),
        intent="Extract names.",
        selection=CompletionSelection(provider="test", model="test"),
    )
    for changes in (
        {"intent": "Different intent."},
        {"messages": (Message(role="system", content="Different policy."),)},
    ):
        adapter = MockAdapter([])
        with pytest.raises(IntegrityViolation) as rejection:
            await run_extraction(
                prepared.model_copy(update=changes),
                service=CompletionService(adapter),
                bounded_executor=run_bounded,
            )
        assert rejection.value.code == "integrity_violation"
        assert not adapter.requests
    for missing in ("messages", "messages_sha256", "messages_input_sha256"):
        payload = prepared.model_dump(mode="json")
        assert (
            PreparedExtractionRun.model_validate_json(json.dumps(payload)) == prepared
        )
        payload.pop(missing)
        with pytest.raises(IntegrityViolation) as failure:
            PreparedExtractionRun.model_validate_json(json.dumps(payload))
        assert failure.value.code == "integrity_violation"
