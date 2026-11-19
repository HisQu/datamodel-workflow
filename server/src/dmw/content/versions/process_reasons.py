"""How a process item changed in its kind's own fields: a prompt's text and placeholders, a
step's signature and method, a Workflow's steps and wiring, a label list's labels, a tool's
interface and code. Pure; `item_changes` calls it for the fields that are not editorial.

Steps are judged by their ADR-0032 declarations (`step_declarations`, built provisionally,
awaiting acceptance): what they store, or what is derived from their slots, bindings and
output parts (W-4, W-6). A tool step's tool is not resolved here, so its parameters and
tool outputs are not compared.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.content.process.declarations.step_declarations import step_declarations
from dmw.content.process.label_lists import LabelListContent
from dmw.content.process.prompts import PromptContent, PromptTemplate
from dmw.content.process.steps import StepContent
from dmw.content.process.tools import ToolContent
from dmw.content.process.workflows import (
    AbstractStepUse,
    StepUse,
    SubWorkflowUse,
    WorkflowContent,
    WorkflowStep,
    placed_version,
)
from dmw.content.versions.reasons import ChangeReason
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.content.process.definition_files import ProcessContent
    from dmw.content.process.tool_parameters import DeclaredPart


def process_reasons(
    before: ProcessContent, after: ProcessContent, changed: set[str]
) -> set[ChangeReason]:
    if isinstance(before, PromptContent) and isinstance(after, PromptContent):
        return _prompt_reasons(before, after, changed)
    if isinstance(before, StepContent) and isinstance(after, StepContent):
        return _step_reasons(before, after, changed)
    if isinstance(before, WorkflowContent) and isinstance(after, WorkflowContent):
        return _workflow_reasons(before, after, changed)
    if isinstance(before, LabelListContent) and isinstance(after, LabelListContent):
        return _label_list_reasons(before, after)
    if isinstance(before, ToolContent) and isinstance(after, ToolContent):
        return _tool_reasons(before, after, changed)
    return {ChangeReason.CONTENT_CHANGED}


def _prompt_reasons(
    before: PromptContent, after: PromptContent, changed: set[str]
) -> set[ChangeReason]:
    reasons: set[ChangeReason] = set()
    if "text" in changed:
        placeholders_before = PromptTemplate.parse(before.text).placeholder_names
        placeholders_after = PromptTemplate.parse(after.text).placeholder_names
        reasons.add(
            ChangeReason.PLACEHOLDERS_CHANGED
            if placeholders_before != placeholders_after
            else ChangeReason.PROMPT_TEXT_CHANGED
        )
    if changed - {"text"}:
        reasons.add(ChangeReason.CONTENT_CHANGED)
    return reasons


@dataclass(frozen=True, slots=True)
class _Signature:
    """What a step takes and gives: each input's accepted types and whether it is
    required, and each output part's types (None where the step's tool decides them)."""

    inputs: Mapping[str, tuple[frozenset[str], bool]]
    outputs: Mapping[str, frozenset[str]] | None


def _step_signature(step: StepContent) -> _Signature:
    declarations = step_declarations(step.definition, tool=None)
    inputs = {
        declaration.name: (
            frozenset(reference.model_dump_json() for reference in declaration.accepts),
            declaration.required,
        )
        for declaration in declarations.inputs
    }
    if step.definition.kind == "tool" and declarations.outputs_derived:
        return _Signature(inputs, None)
    outputs = {
        declaration.name: frozenset(
            reference.model_dump_json() for reference in declaration.produces
        )
        for declaration in declarations.outputs
    }
    return _Signature(inputs, outputs)


_SIGNATURE_FIELDS: Final = frozenset(
    {"inputs", "input_slots", "output", "response", "declared_inputs", "declared_outputs"}
)


def _step_reasons(before: StepContent, after: StepContent, changed: set[str]) -> set[ChangeReason]:
    if before.definition.kind != after.definition.kind:
        return {ChangeReason.STEP_KIND_CHANGED}
    old = _step_signature(before)
    new = _step_signature(after)
    reasons = _input_reasons(old.inputs, new.inputs)
    if old.outputs is not None and new.outputs is not None:
        reasons |= _output_reasons(old.outputs, new.outputs)
    if "prompt" in changed:
        reasons.add(ChangeReason.STEP_PROMPT_CHANGED)
    if "tool" in changed:
        reasons.add(ChangeReason.STEP_TOOL_CHANGED)
    method = changed - _SIGNATURE_FIELDS - {"prompt", "tool"}
    if method or (changed & _SIGNATURE_FIELDS and not reasons):
        reasons.add(ChangeReason.STEP_METHOD_CHANGED)
    return reasons


def _input_reasons(
    old: Mapping[str, tuple[frozenset[str], bool]], new: Mapping[str, tuple[frozenset[str], bool]]
) -> set[ChangeReason]:
    reasons: set[ChangeReason] = set()
    if old.keys() - new.keys():
        reasons.add(ChangeReason.INPUTS_REMOVED)
    for name in new.keys() - old.keys():
        required = new[name][1]
        reasons.add(ChangeReason.REQUIRED_INPUTS_ADDED if required else ChangeReason.INPUTS_ADDED)
    for name in old.keys() & new.keys():
        (old_kinds, old_required), (new_kinds, new_required) = old[name], new[name]
        if new_required and not old_required:
            reasons.add(ChangeReason.INPUTS_BECAME_REQUIRED)
        if not old_kinds <= new_kinds:
            reasons.add(ChangeReason.INPUTS_ACCEPT_LESS)
        elif new_kinds != old_kinds:
            reasons.add(ChangeReason.INPUTS_ADDED)
    return reasons


def _output_reasons(
    old: Mapping[str, frozenset[str]], new: Mapping[str, frozenset[str]]
) -> set[ChangeReason]:
    reasons: set[ChangeReason] = set()
    if old.keys() - new.keys():
        reasons.add(ChangeReason.OUTPUTS_REMOVED)
    if new.keys() - old.keys():
        reasons.add(ChangeReason.OUTPUTS_ADDED)
    if any(old[name] != new[name] for name in old.keys() & new.keys()):
        reasons.add(ChangeReason.OUTPUTS_CHANGED_KIND)
    return reasons


def _workflow_reasons(
    before: WorkflowContent, after: WorkflowContent, changed: set[str]
) -> set[ChangeReason]:
    reasons: set[ChangeReason] = set()
    old_steps = {step.key: step for step in before.steps}
    new_steps = {step.key: step for step in after.steps}
    if old_steps.keys() - new_steps.keys():
        reasons.add(ChangeReason.STEPS_REMOVED)
    if new_steps.keys() - old_steps.keys():
        reasons.add(ChangeReason.STEPS_ADDED)
    kept_before = [step.key for step in before.steps if step.key in new_steps]
    kept_after = [step.key for step in after.steps if step.key in old_steps]
    if kept_before != kept_after:
        reasons.add(ChangeReason.STEPS_REORDERED)
    wiring = False
    for key in kept_before:
        old_pin, new_pin = _pinned(old_steps[key]), _pinned(new_steps[key])
        if (old_pin is None) != (new_pin is None) or (
            old_pin is not None and new_pin is not None and old_pin.item_id != new_pin.item_id
        ):
            reasons.add(ChangeReason.STEPS_REPLACED)
        elif old_pin != new_pin:
            reasons.add(ChangeReason.STEP_VERSIONS_CHANGED)
        wiring = wiring or _wiring(old_steps[key]) != _wiring(new_steps[key])
    if before.exports.keys() - after.exports.keys():
        reasons.add(ChangeReason.OUTPUTS_REMOVED)
    if after.exports.keys() - before.exports.keys():
        reasons.add(ChangeReason.OUTPUTS_ADDED)
    rewired_exports = any(
        before.exports[name] != after.exports[name]
        for name in before.exports.keys() & after.exports.keys()
    )
    if wiring or rewired_exports:
        reasons.add(ChangeReason.WIRING_CHANGED)
    if changed - {"steps", "exports"}:
        reasons.add(ChangeReason.CONTENT_CHANGED)
    return reasons or {ChangeReason.WIRING_CHANGED}


def _pinned(step: WorkflowStep) -> VersionRef | None:
    placed = placed_version(step)
    return None if placed is None else VersionRef.parse(placed)


def _wiring(step: WorkflowStep) -> object:
    """What a placement says besides its own pin; a sub-workflow use's bindings and wires
    and an abstract step's contract included (ADR-0043)."""
    match step:
        case StepUse():
            return (step.role, step.start, step.input_bindings)
        case SubWorkflowUse():
            return (step.role, step.input_bindings, step.definitions)
        case AbstractStepUse():
            return (step.role, step.start, step.input_bindings, step.accepts, step.required)


def _label_list_reasons(before: LabelListContent, after: LabelListContent) -> set[ChangeReason]:
    reasons: set[ChangeReason] = set()
    old = {label.key: label for label in before.labels}
    new = {label.key: label for label in after.labels}
    if old.keys() - new.keys():
        reasons.add(ChangeReason.LABELS_REMOVED)
    if new.keys() - old.keys():
        reasons.add(ChangeReason.LABELS_ADDED)
    for key in old.keys() & new.keys():
        if old[key] == new[key]:
            continue
        if old[key].ontology_terms != new[key].ontology_terms:
            reasons.add(ChangeReason.LABEL_TERMS_CHANGED)
        else:
            reasons.add(ChangeReason.LABELS_CHANGED)
    return reasons or {ChangeReason.CONTENT_CHANGED}


def _tool_reasons(before: ToolContent, after: ToolContent, changed: set[str]) -> set[ChangeReason]:
    reasons: set[ChangeReason] = set()
    for field in ("inputs", "parameters", "outputs"):
        if field not in changed:
            continue
        old: dict[str, DeclaredPart] = getattr(before, field)
        new: dict[str, DeclaredPart] = getattr(after, field)
        kept = old.keys() & new.keys()
        if old.keys() - new.keys() or any(
            _contract(old[name]) != _contract(new[name]) for name in kept
        ):
            reasons.add(ChangeReason.TOOL_INTERFACE_CHANGED)
        elif new.keys() - old.keys():
            added = ChangeReason.OUTPUTS_ADDED if field == "outputs" else ChangeReason.INPUTS_ADDED
            reasons.add(added)
        else:
            reasons.add(ChangeReason.EDITORIAL)  # only a part's label or description
    if "code" in changed:
        reasons.add(ChangeReason.TOOL_CODE_CHANGED)
    if changed - {"inputs", "parameters", "outputs", "code"}:
        reasons.add(ChangeReason.CONTENT_CHANGED)
    return reasons


def _contract(part: DeclaredPart) -> dict[str, object]:
    """What a tool part means to a step: all of it but the words a person reads."""
    return part.model_dump(exclude={"label", "description"})
