"""Typed inputs and outputs of steps (ADR-0032 D1, D2; built provisionally, awaiting
acceptance): old versions get them derived on read and keep their bytes, declared ones
are given as stored, and the step listing covers the libraries a project pins (F36).
Fictional content only."""

from __future__ import annotations

import re
from dataclasses import replace
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

import pytest
from pydantic import JsonValue, ValidationError

from dmw.content.process.declarations.fitting import DisabledCode, readiness, value_fits
from dmw.content.process.declarations.form_schema import form_schema
from dmw.content.process.declarations.model import InputDeclaration, WorkflowInputDeclaration
from dmw.content.process.declarations.step_declarations import (
    InputTarget,
    input_target,
    step_declarations,
)
from dmw.content.process.definition_files import parse_definition, serialise_definition
from dmw.content.process.steps import StepContent
from dmw.content.process.tools import (
    EnumParameter,
    IntegerParameter,
    ModelUse,
    StringParameter,
    ToolInput,
    ToolInterface,
)
from dmw.content.process.value_kinds import (
    ScalarDataKind,
    SubjectDataKind,
    ValueKind,
    data_kinds,
)
from dmw.kernel.ids import ItemId
from tests.content.fictional_definitions import REVIEW_STEP, annotation_step
from tests.content.process.test_project_libraries import fictional_library, pinning_project
from tests.seed.seed_files import item_file_codec
from tests.support import at

if TYPE_CHECKING:
    from dmw.content import ContentModule

PROMPT: Final = f"{ItemId.generate()}@{'a' * 40}"
LABELS: Final = str(ItemId.generate())
LIMITS: Final = item_file_codec().definition_limits


def _tool_step(parameters: dict[str, JsonValue]) -> StepContent:
    return StepContent.model_validate(
        {
            "kind": "step",
            "definition": {
                "kind": "tool",
                "name": "Check the fictional change",
                "description": "Runs the checks on a fictional change set.",
                "tool": "builtin:run_checks@1",
                "inputs": {"change_set": {"source": "input", "input": "change_set"}},
                "input_slots": {"change_set": {"accepts": ["change_set"], "required": True}},
                "parameters": parameters,
                "propose": None,
                "requirements": [],
                "limits": None,
            },
        }
    )


_TOOL: Final = ToolInterface(
    inputs=MappingProxyType(
        {
            "change_set": ToolInput(
                accepts=(ValueKind.CHANGE_SET,), required=True, description="What is checked."
            )
        }
    ),
    parameters=MappingProxyType(
        {
            "limit": IntegerParameter(type="integer", default=10),
            "depth": IntegerParameter(type="integer"),
            "mode": EnumParameter(type="enum", values=("quick", "full"), default="quick"),
        }
    ),
    outputs=MappingProxyType({"report": ValueKind.CHECK_REPORT}),
    model_use=ModelUse.NONE,
    limits=None,
)


def test_data_kinds_are_one_closed_set_without_renamed_members() -> None:
    values = [kind.value for kind in data_kinds()]
    assert len(values) == len(set(values))
    assert {kind.value for kind in ScalarDataKind} == {
        "string",
        "integer",
        "number",
        "boolean",
        "enum",
    }


def test_an_old_agent_step_takes_its_subject_and_slots_derived_on_read() -> None:
    step = annotation_step(PROMPT, LABELS)
    declarations = step_declarations(step.definition, None)

    assert declarations.inputs_derived
    (subject,) = declarations.inputs
    assert (subject.name, subject.kinds, subject.required) == (
        "subject",
        (SubjectDataKind.DOCUMENT, SubjectDataKind.SEGMENT),
        True,
    )
    assert input_target(step.definition, subject) is InputTarget.BINDING
    assert [(output.name, output.kind) for output in declarations.outputs] == [
        ("answer", ValueKind.TEXT),
        ("result", ValueKind.ANNOTATIONS),
    ]


def test_a_human_step_takes_its_slots_and_gives_what_it_reviews() -> None:
    declarations = step_declarations(REVIEW_STEP.definition, None)

    (slot,) = declarations.inputs
    assert (slot.name, slot.kinds, slot.required) == ("annotations", (ValueKind.ANNOTATIONS,), True)
    assert input_target(REVIEW_STEP.definition, slot) is InputTarget.SLOT
    assert {output.name: output.kind for output in declarations.outputs} == {
        "comment": ValueKind.TEXT,
        "result": ValueKind.ANNOTATIONS,
    }


def test_tool_parameters_are_scalar_inputs_with_their_defaults_apart_from_slots() -> None:
    step = _tool_step({"limit": 3})
    declarations = step_declarations(step.definition, _TOOL)

    inputs = {declaration.name: declaration for declaration in declarations.inputs}
    assert inputs["change_set"].kinds == (ValueKind.CHANGE_SET,)
    assert inputs["change_set"].description == "What is checked."
    assert (inputs["limit"].kinds, inputs["limit"].default, inputs["limit"].required) == (
        (ScalarDataKind.INTEGER,),
        3,
        False,
    )
    assert (inputs["depth"].default, inputs["depth"].required) == (None, True)
    assert inputs["mode"].default == "quick"
    assert inputs["mode"].parameter == _TOOL.parameters["mode"]
    assert input_target(step.definition, inputs["depth"]) is InputTarget.PARAMETER
    assert [(output.name, output.kind) for output in declarations.outputs] == [
        ("report", ValueKind.CHECK_REPORT)
    ]


def test_declared_inputs_and_outputs_are_given_as_stored_and_round_trip() -> None:
    declared: JsonValue = [
        {
            "name": "annotations",
            "kinds": ["annotations", "text"],
            "required": True,
            "label": "Annotations",
            "description": "What the participant checks.",
        }
    ]
    fields = REVIEW_STEP.definition.model_dump(mode="json")
    step = StepContent.model_validate(
        {
            "kind": "step",
            "definition": {
                **fields,
                "declared_inputs": declared,
                "declared_outputs": [{"name": "result", "kind": "annotations"}],
            },
        }
    )
    declarations = step_declarations(step.definition, None)
    assert not declarations.inputs_derived
    assert declarations.inputs[0].kinds == (ValueKind.ANNOTATIONS, ValueKind.TEXT)

    item_id = ItemId.generate()
    assert parse_definition(serialise_definition(item_id, step, LIMITS)).content == step
    assert b"declared_" not in serialise_definition(item_id, REVIEW_STEP, LIMITS)


def test_a_qualifier_needs_the_kind_it_qualifies() -> None:
    with pytest.raises(ValidationError, match="does not take"):
        InputDeclaration.model_validate(
            {
                "name": "passage",
                "kinds": ["document"],
                "required": True,
                "label": "Passage",
                "description": "",
                "segment_type": "paragraph",
            }
        )


@pytest.mark.asyncio
async def test_the_step_listing_covers_the_steps_of_pinned_libraries(
    content_module: ContentModule,
) -> None:
    library, version, annotate, _flow = await fictional_library(content_module)
    project, _labels = await pinning_project(content_module, library, version)
    latest = await content_module.project_content.latest_version(project)

    listing = await content_module.process_contracts.list_steps(latest, text_filter=None)

    assert {entry.library for entry in listing.steps} == {library}
    (entry,) = [step for step in listing.steps if str(step.reference) == annotate]
    assert entry.declarations.inputs[0].kinds == (SubjectDataKind.DOCUMENT, SubjectDataKind.SEGMENT)
    filtered = await content_module.process_contracts.list_steps(latest, text_filter="REVIEW")
    names = {step.name for step in filtered.steps}
    assert "Review annotations" in names
    assert "Annotate entities" not in names


def test_a_binding_input_takes_a_name_no_slot_has() -> None:
    fields = annotation_step(PROMPT, LABELS).definition.model_dump(mode="json")
    slot = {"accepts": ["text"], "required": False}
    step = StepContent.model_validate(
        {
            "kind": "step",
            "definition": {**fields, "inputs": {"subject": slot, "subject_binding": slot}},
        }
    )
    binding = next(
        item
        for item in step_declarations(step.definition, None).inputs
        if SubjectDataKind.DOCUMENT in item.kinds
    )
    assert binding.name == "subject_binding_2"
    assert input_target(step.definition, binding) is InputTarget.BINDING


def test_a_parameter_input_keeps_the_pinned_parameters_bounds() -> None:
    bounded = IntegerParameter(type="integer", minimum=1, maximum=10, default=5)
    tool = replace(_TOOL, parameters=MappingProxyType({"limit": bounded}))
    (declaration,) = [
        item
        for item in step_declarations(_tool_step({}).definition, tool).inputs
        if item.name == "limit"
    ]
    assert not value_fits(declaration, 0)
    assert value_fits(declaration, 5)

    exposed = WorkflowInputDeclaration(**declaration.model_dump(), destination="check.limit")
    prepared = readiness((exposed,), (), {"limit": 0}, {}, {})
    assert [reason.code for reason in prepared.reasons] == [DisabledCode.INVALID_VALUE]
    limit = at(form_schema(prepared.inputs), "properties", "limit")
    assert (at(limit, "minimum"), at(limit, "maximum")) == (1, 10)


def test_the_exported_pattern_matches_whole_values_as_the_tool_does() -> None:
    code = StringParameter(type="string", pattern="[A-Z]+")
    tool = replace(_TOOL, parameters=MappingProxyType({"code": code}))
    (declaration,) = [
        item
        for item in step_declarations(_tool_step({}).definition, tool).inputs
        if item.name == "code"
    ]
    exposed = WorkflowInputDeclaration(**declaration.model_dump(), destination="check.code")
    prepared = readiness((exposed,), (), {}, {}, {})
    pattern = str(at(form_schema(prepared.inputs), "properties", "code", "pattern"))
    # JSON Schema's `pattern` matches anywhere in the value, as `re.search` does.
    for value in ("abcXYZ", "XYZ"):
        assert (re.search(pattern, value) is not None) is value_fits(declaration, value)
