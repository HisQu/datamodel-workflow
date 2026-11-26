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

from dmw.api.routes.content.project_content.declaration_bodies import DeclaredInputBody
from dmw.content.process.datatypes.base_types import BaseType
from dmw.content.process.datatypes.type_model import core_types
from dmw.content.process.datatypes.type_refs import TypeRef
from dmw.content.process.declarations.fitting import DisabledCode, value_fits
from dmw.content.process.declarations.form_schema import form_schema
from dmw.content.process.declarations.model import InputDeclaration, WorkflowInputDeclaration
from dmw.content.process.declarations.step_declarations import (
    InputTarget,
    input_target,
    step_declarations,
)
from dmw.content.process.declarations.workflow_declarations import workflow_declarations
from dmw.content.process.declarations.workflow_readiness import readiness
from dmw.content.process.definition_files import parse_definition, serialise_definition
from dmw.content.process.flattening import FlatStep, FlatWorkflow
from dmw.content.process.steps import AgentStepDefinition, StepContent
from dmw.content.process.tool_parameters import EnumParameter, IntegerParameter, StringParameter
from dmw.content.process.tools import ModelUse, ToolInput, ToolInterface
from dmw.content.process.value_kinds import ValueKind
from dmw.content.process.workflows import StepStart, WorkflowContent, WorkflowRole
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import VersionRef
from tests.content.fictional_definitions import REVIEW_STEP, annotation_step
from tests.content.process.test_project_libraries import fictional_library, pinning_project
from tests.seed.seed_files import item_file_codec
from tests.support import at

if TYPE_CHECKING:
    from dmw.content import ContentModule

PROMPT: Final = f"{ItemId.generate()}@{'a' * 40}"
LABELS: Final = str(ItemId.generate())
LIMITS: Final = item_file_codec().definition_limits
TYPES: Final = core_types()
SUBJECT: Final = (
    TypeRef.of_base(BaseType.DOCUMENT),
    TypeRef.of_base(BaseType.SEGMENT),
)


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


def test_an_old_agent_step_takes_its_subject_and_slots_derived_on_read() -> None:
    step = annotation_step(PROMPT, LABELS)
    declarations = step_declarations(step.definition, None)

    assert declarations.inputs_derived
    # Q1 option A (Johannes, 3 Nov): the label list the step reads is an optional input too.
    subject, labels = declarations.inputs
    assert (subject.name, subject.accepts, subject.required) == ("subject", SUBJECT, True)
    assert input_target(step.definition, subject) is InputTarget.BINDING
    assert (labels.name, labels.required) == ("labels", False)
    assert input_target(step.definition, labels) is InputTarget.ITEM_READ
    assert [(output.name, output.produces) for output in declarations.outputs] == [
        ("answer", (TypeRef.of_base(BaseType.STRING),)),
        ("result", (TypeRef.of_base(BaseType.ANNOTATION, many=True),)),
    ]


def test_an_agent_step_runs_with_an_llm_route_that_meets_its_requirements() -> None:
    """Spec: F106, Design C: who carries out a step is no input; the step only says what it
    needs of the LLM (`dmwp:requiresCapability`) and runs with a route (`dmwp:runsWith`)."""
    definition = annotation_step(PROMPT, LABELS).definition
    assert isinstance(definition, AgentStepDefinition)
    declarations = step_declarations(definition, None)

    assert declarations.llm_requirements is not None
    assert declarations.llm_requirements.requirements == tuple(definition.requirements)
    assert all(declaration.name != "model" for declaration in declarations.inputs)
    assert step_declarations(REVIEW_STEP.definition, None).llm_requirements is None


def test_a_human_step_takes_its_slots_and_gives_what_it_reviews() -> None:
    declarations = step_declarations(REVIEW_STEP.definition, None)

    (slot,) = declarations.inputs
    annotations = (TypeRef.of_stored(ValueKind.ANNOTATIONS),)
    assert (slot.name, slot.accepts, slot.required) == ("annotations", annotations, True)
    assert input_target(REVIEW_STEP.definition, slot) is InputTarget.SLOT
    assert {output.name: output.produces for output in declarations.outputs} == {
        "comment": (TypeRef.of_base(BaseType.STRING),),
        "result": annotations,
    }


def test_tool_parameters_are_scalar_inputs_with_their_defaults_apart_from_slots() -> None:
    step = _tool_step({"limit": 3})
    declarations = step_declarations(step.definition, _TOOL)

    inputs = {declaration.name: declaration for declaration in declarations.inputs}
    assert inputs["change_set"].accepts == (TypeRef.of_base(BaseType.CHANGE_SET),)
    assert inputs["change_set"].description == "What is checked."
    assert (inputs["limit"].accepts, inputs["limit"].default, inputs["limit"].required) == (
        (TypeRef.of_base(BaseType.INTEGER),),
        3,
        False,
    )
    assert inputs["mode"].accepts == (TypeRef.of_base(BaseType.STRING),)
    assert (inputs["depth"].default, inputs["depth"].required) == (None, True)
    assert inputs["mode"].default == "quick"
    assert inputs["mode"].parameter == _TOOL.parameters["mode"]
    assert input_target(step.definition, inputs["depth"]) is InputTarget.PARAMETER
    assert [(output.name, output.produces) for output in declarations.outputs] == [
        ("report", (TypeRef.of_base(BaseType.CHECK_REPORT),))
    ]


def test_declared_inputs_and_outputs_are_given_as_stored_and_round_trip() -> None:
    declared: JsonValue = [
        {
            "name": "annotations",
            "accepts": [
                {"type": "https://w3id.org/hisqu/dmw/process#Annotation", "many": True},
                {"type": "http://www.w3.org/2001/XMLSchema#string"},
            ],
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
                "declared_outputs": [
                    {
                        "name": "result",
                        "produces": [
                            {"type": "https://w3id.org/hisqu/dmw/process#Annotation", "many": True}
                        ],
                    }
                ],
            },
        }
    )
    declarations = step_declarations(step.definition, None)
    assert not declarations.inputs_derived
    assert declarations.inputs[0].accepts == (
        TypeRef.of_base(BaseType.ANNOTATION, many=True),
        TypeRef.of_base(BaseType.STRING),
    )

    item_id = ItemId.generate()
    assert parse_definition(serialise_definition(item_id, step, LIMITS)).content == step
    assert b"declared_" not in serialise_definition(item_id, REVIEW_STEP, LIMITS)


def test_a_facet_needs_a_base_that_takes_it() -> None:
    with pytest.raises(ValidationError, match="does not take"):
        InputDeclaration.model_validate(
            {
                "name": "passage",
                "accepts": [
                    {
                        "type": "https://w3id.org/hisqu/dmw/process#Document",
                        "segment_type": "paragraph",
                    }
                ],
                "required": True,
                "label": "Passage",
                "description": "",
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
    assert entry.declarations.inputs[0].accepts == SUBJECT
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
        if TypeRef.of_base(BaseType.DOCUMENT) in item.accepts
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
    assert not value_fits(declaration, 0, TYPES)
    assert value_fits(declaration, 5, TYPES)

    exposed = WorkflowInputDeclaration(**declaration.model_dump(), destination="check.limit")
    prepared = readiness((exposed,), (), {"limit": 0}, {}, {}, types=TYPES)
    assert [reason.code for reason in prepared.reasons] == [DisabledCode.INVALID_VALUE]
    limit = at(form_schema(prepared.inputs, TYPES), "properties", "limit")
    assert (at(limit, "minimum"), at(limit, "maximum")) == (1, 10)


def test_every_field_reads_a_parameters_bounds_and_values_from_its_declared_body() -> None:
    """Spec: #230 (the orchestrator's brief of 25 Nov): a field offers what the parameter
    declares, its bounds or the values to pick, from the body a step plan and a start share,
    so a person picks instead of typing what the server refuses."""
    pool = EnumParameter(type="enum", values=("annotation", "modelling"), default="modelling")
    count = IntegerParameter(type="integer", minimum=1, maximum=100, default=5)
    tool = replace(_TOOL, parameters=MappingProxyType({"pool": pool, "count": count}))
    declared = {
        item.name: DeclaredInputBody.of(item).constraints
        for item in step_declarations(_tool_step({}).definition, tool).inputs
    }
    assert declared["pool"] == {"enum": ["annotation", "modelling"]}
    assert declared["count"] == {"minimum": 1, "maximum": 100}
    others = [found for name, found in declared.items() if name not in {"pool", "count"}]
    assert all(found == {} for found in others)


def _flat(reference: VersionRef, key: str, nested: dict[str, VersionRef]) -> FlatWorkflow:
    return FlatWorkflow(
        workflow=reference,
        steps=(
            FlatStep(
                key=key,
                step=reference,
                definition=_tool_step({}).definition,
                role=WorkflowRole.MAIN,
                start=StepStart.AUTOMATIC,
                input_bindings=MappingProxyType({}),
                enclosing=(),
            ),
        ),
        exports=MappingProxyType({}),
        sub_workflows=MappingProxyType(nested),
        resolved_outcomes=None,
    )


def _stored_mode(reference: VersionRef, *, many: bool) -> WorkflowContent:
    """A process schema saved before its tool declared the mode's values, storing its mode
    as a string, or, staler, as a list of strings."""
    text: JsonValue = {"type": "http://www.w3.org/2001/XMLSchema#string", "many": many}
    stored: JsonValue = [
        {
            "name": "mode",
            "accepts": [text],
            "required": False,
            "label": "Mode",
            "description": "",
            "destination": "check.mode",
        }
    ]
    step: JsonValue = {
        "key": "check",
        "step": str(reference),
        "role": "main",
        "start": "automatic",
        "input_bindings": {},
    }
    return WorkflowContent.model_validate(
        {
            "kind": "workflow",
            "name": "Check a fictional change",
            "description": "",
            "structure": {"kind": "sequence"},
            "steps": [step],
            "exports": {},
            "derived_from": None,
            "declared_inputs": stored,
        }
    )


@pytest.mark.parametrize("case", ["stored", "stored as a list", "nested in another"])
def test_a_stored_input_offers_and_admits_only_what_its_pinned_parameter_takes(case: str) -> None:
    """Spec: the #230/#231 review of 25 Nov, P2-02 and R2-02: a process schema stored before
    its tool declared the parameter's values, so its exposed input has none, offers those
    values at the start and refuses another, a list included, also when another process
    schema nests it; the effective declaration comes from the pinned step's contract all
    the way down, not from what a schema copied when it was saved."""
    inner = VersionRef.parse(f"{ItemId.generate()}@{'d' * 40}")
    legacy = _stored_mode(inner, many=case == "stored as a list")
    if case == "nested in another":
        outer = VersionRef.parse(f"{ItemId.generate()}@{'e' * 40}")
        flat, key = _flat(outer, "inner.check", {"inner": inner}), "inner.check"
        declared = workflow_declarations(
            legacy.model_copy(update={"declared_inputs": None}),
            flat,
            {key: step_declarations(_tool_step({}).definition, _TOOL)},
            {inner: legacy}.get,
        )
    else:
        key = "check"
        declared = workflow_declarations(
            legacy,
            _flat(inner, key, {}),
            {key: step_declarations(_tool_step({}).definition, _TOOL)},
        )
    (mode,) = [item for item in declared.inputs if item.destination == f"{key}.mode"]

    refusals: tuple[JsonValue, ...] = ("slow", ["quick"])
    for refused in refusals:
        prepared = readiness((mode,), (), {"mode": refused}, {}, {}, types=TYPES)
        assert [reason.code for reason in prepared.reasons] == [DisabledCode.INVALID_VALUE]
    offered = at(form_schema(prepared.inputs, TYPES), "properties", "mode", "enum")
    assert offered == ["quick", "full"]
    assert readiness((mode,), (), {"mode": "full"}, {}, {}, types=TYPES).reasons == ()


def test_the_exported_pattern_matches_whole_values_as_the_tool_does() -> None:
    code = StringParameter(type="string", pattern="[A-Z]+")
    tool = replace(_TOOL, parameters=MappingProxyType({"code": code}))
    (declaration,) = [
        item
        for item in step_declarations(_tool_step({}).definition, tool).inputs
        if item.name == "code"
    ]
    exposed = WorkflowInputDeclaration(**declaration.model_dump(), destination="check.code")
    prepared = readiness((exposed,), (), {}, {}, {}, types=TYPES)
    pattern = str(at(form_schema(prepared.inputs, TYPES), "properties", "code", "pattern"))
    # JSON Schema's `pattern` matches anywhere in the value, as `re.search` does.
    for value in ("abcXYZ", "XYZ"):
        assert (re.search(pattern, value) is not None) is value_fits(declaration, value, TYPES)
