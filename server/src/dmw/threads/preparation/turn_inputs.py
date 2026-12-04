"""What fills a step's input slots and how the parts of a turn's input are rendered
(threads.md T-4 steps 2 and 3; workflows.md W-6)."""

from __future__ import annotations

from dataclasses import dataclass, replace
from types import MappingProxyType
from typing import TYPE_CHECKING

from dmw.content.public.process import (
    AnnotationsOutput,
    ChangeSetOutput,
    DisabledCode,
    InstanceDataOutput,
    LiteralText,
    PinnedItemSelector,
    ValueKind,
    given_value_problems,
    listed_references,
    picked_reference,
    step_values,
)
from dmw.content.public.project import picked_annotation_set
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.json_forms import readable_json_text
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.threads.domain.entries import (
    HumanInputPayload,
    HumanStepInput,
    HumanStepRequestedPayload,
    RequestTranslation,
)
from dmw.threads.domain.message_entries import MessagePayload
from dmw.threads.domain.turn_entries import (
    ExpectedOutput,
    OutputKind,
    StepOutputPayload,
    ToolValueOutput,
    TurnFinishedPayload,
)
from dmw.threads.preparation.given_tools import given_tools_line
from dmw.threads.preparation.rendering import structured_output_text
from dmw.threads.preparation.retry_basis import NOTHING_RETRIED
from dmw.threads.preparation.wiring_facts import wiring_facts
from dmw.threads.protocol.tool_turns import tool_value_digest

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.content.public.process import (
        AgentStepDefinition,
        HumanStepDefinition,
        InputDeclaration,
        PromptTemplate,
        StepDefinition,
        TypeModel,
    )
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.domain.path_types import OutlineStep, PartOutput, PathView, WorkflowOutline
    from dmw.threads.domain.turn_entries import StructuredOutput, TurnSkill
    from dmw.threads.preparation.given_tools import GivenTool
    from dmw.threads.preparation.turn_builder import TurnPlan
    from dmw.threads.protocol.turns import TurnTools


@dataclass(frozen=True, slots=True, kw_only=True)
class InputContext:
    view: PathView
    outline: WorkflowOutline | None
    path: Sequence[ThreadEntry]
    plan: TurnPlan


def input_text(context: InputContext, *, slot: str, required: bool) -> tuple[str, int | None]:
    """The text of an input slot, and the entry it came from: this run's value for it (no
    entry), a picked entry's output, or the output it reads (`read_output`)."""
    plan = context.plan
    if slot in plan.input_values:
        value = plan.input_values[slot]
        return (value if isinstance(value, str) else readable_json_text(value)), None
    if slot in plan.input_entries:
        number = plan.input_entries[slot]
        entry = next((item for item in context.path if item.number == number), None)
        if entry is None:
            raise missing_input(slot, "The chosen input entry is not on this path.")
        return entry_text(entry), number
    output = read_output(context, slot)
    if output is None:
        if required:
            raise missing_input(slot, "A required input of the step has no output yet.")
        return "(none)", None
    if output.structured is not None:
        return structured_output_text(output.structured), output.entry
    return output.text or "", output.entry


def slot_value(context: InputContext, slot: str) -> tuple[ValueKind, JsonValue, int] | None:
    """The value bound to a slot, its kind and its entry: a picked entry's output or the
    output it reads (`read_output`); `None` when nothing is bound yet."""
    plan = context.plan
    if slot in plan.input_entries:
        number = plan.input_entries[slot]
        entry = next((item for item in context.path if item.number == number), None)
        if entry is None or not isinstance(entry.payload, StepOutputPayload):
            raise missing_input(slot, "The chosen input entry holds no step output.")
        kind, value = structured_value(entry.payload.output)
        return kind, value, number
    output = read_output(context, slot)
    if output is None:
        return None
    if output.structured is not None:
        kind, value = structured_value(output.structured)
        return kind, value, output.entry
    return output.kind, output.text or "", output.entry


def read_output(context: InputContext, slot: str) -> PartOutput | None:
    """The output a slot of the Thread's Workflow step reads: its wired part's latest, else
    the output a switch carried into it (F126); `None` when it has none yet."""
    step_key = context.plan.step_key
    if context.outline is None or step_key is None:
        return None
    found = wired_or_carried(context.view, context.outline.step(step_key), slot)
    return None if found is None else found[0]


def wired_or_carried(
    view: PathView, step: OutlineStep | None, slot: str
) -> tuple[PartOutput, str] | None:
    """The latest output of the part a step's slot is wired to, or that a review passed over
    hands on (`PathView.handed_on`), else the output a switch carried into it (F126)."""
    if step is None:
        return None
    binding = step.input_bindings.get(slot)
    binding = None if binding is None else view.handed_on.get(binding, binding)
    wired = view.outputs.get(binding) if binding is not None else None
    if binding is not None and wired is not None:
        return wired, binding[1]
    carried = view.carried_output(step.key, slot)
    return None if carried is None else (carried.output, carried.part)


def structured_value(output: StructuredOutput) -> tuple[ValueKind, JsonValue]:
    """A structured step output as a tool value of its kind."""
    if isinstance(output, ToolValueOutput):
        return output.value_kind, output.value
    dumped: JsonValue = output.model_dump(mode="json", exclude={"output_kind"})
    return ValueKind(output.output_kind), dumped


def render_template(
    template: PromptTemplate, texts: Mapping[str, tuple[str, ...]], levels: Mapping[str, int]
) -> str:
    return "".join(
        part.text if isinstance(part, LiteralText) else texts[part.name][levels.get(part.name, 0)]
        for part in template.parts
    )


def expected_output(
    step: AgentStepDefinition, label_lists: Mapping[str, VersionRef], view: PathView
) -> ExpectedOutput:
    if isinstance(step.output, AnnotationsOutput):
        document = view.bindings.subject_document
        return ExpectedOutput(
            kind=OutputKind.ANNOTATIONS,
            required=step.output.required,
            label_list=str(label_lists[step.output.label_list_placeholder]),
            document=str(document) if document is not None else None,
            allowed_item_kinds=(),
            destination=step.output.destination,
        )
    if isinstance(step.output, InstanceDataOutput):
        document = view.bindings.subject_document
        return ExpectedOutput(
            kind=OutputKind.INSTANCE_DATA,
            required=step.output.required,
            label_list=None,
            document=str(document) if document is not None else None,
            allowed_item_kinds=(),
        )
    if isinstance(step.output, ChangeSetOutput):
        return ExpectedOutput(
            kind=OutputKind.CHANGE_SET,
            required=step.output.required,
            label_list=None,
            document=None,
            allowed_item_kinds=tuple(kind.value for kind in step.output.allowed_item_kinds),
        )
    return ExpectedOutput(
        kind=OutputKind.TEXT, required=False, label_list=None, document=None, allowed_item_kinds=()
    )


def turn_note(
    tools: TurnTools, skills: Sequence[TurnSkill] = (), given: Sequence[GivenTool] = ()
) -> str:
    lines = [
        f"DMW tools in this turn: {', '.join(tools.dmw)}."
        if tools.dmw
        else "No DMW tools are available in this turn."
    ]
    given_line = given_tools_line(given)
    if given_line is not None:
        lines.append(given_line)
    if skills:
        lines.append(
            "Skills in this turn (read a skill's SKILL.md before you use it): "
            + "; ".join(f"{skill.name}: {skill.description}" for skill in skills)
        )
    lines.extend(
        f"Use the skill {skill.name} for this step." for skill in skills if skill.use == "requested"
    )
    return "\n".join(lines)


def entry_text(entry: ThreadEntry) -> str:
    payload = entry.payload
    match payload:
        case MessagePayload():
            return payload.text
        case StepOutputPayload():
            return structured_output_text(payload.output)
        case TurnFinishedPayload():
            return payload.agent_messages[-1] if payload.agent_messages else ""
        case HumanInputPayload() if payload.result is not None:
            return structured_output_text(payload.result)
        case HumanInputPayload():
            return payload.comment or payload.chosen or ""
        case _:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "This entry has no output a step can read.",
                details={"resource_kind": "input", "entry": entry.number},
            )


async def fitted_values(  # noqa: PLR0913 - the step, then the run by keyword
    content: ContentModule,
    step: StepDefinition,
    inputs: tuple[InputDeclaration, ...],
    plan: TurnPlan,
    *,
    view: PathView,
    outline: WorkflowOutline | None,
) -> Mapping[str, JsonValue]:
    """The values `fitted_inputs` resolves; raises its refusal when they don't fit."""
    values, refused = await fitted_inputs(content, step, inputs, plan, view=view, outline=outline)
    if refused is not None:
        raise refused
    return values


async def fitted_inputs(  # noqa: PLR0913 - the step, then the run by keyword
    content: ContentModule,
    step: StepDefinition,
    inputs: tuple[InputDeclaration, ...],
    plan: TurnPlan,
    *,
    view: PathView,
    outline: WorkflowOutline | None,
) -> tuple[Mapping[str, JsonValue], DmwError | None]:
    """The values module B resolves for the step run's slots and tool parameters, an agent,
    tool or human step's: this run's value (the start's, a failed attempt's, then those given
    now: `LoadedThread.run_values`), else, unless a picked entry or a wire fills it, the
    Workflow's default, else the step's (ADR-0032 D4, D7). A wired slot whose step ran and
    gave nothing takes its default; one whose step has not run waits for it (Johannes,
    27 Oct, point 8). A version reference picked for an `item` input is read as the item
    first (F38). Refuses values that do not fit the step's declared inputs, as field
    problems of `input_values`: the values resolved, and the refusal a run would get (`None`
    when they fit)."""
    outline_step = (
        outline.step(plan.step_key) if outline is not None and plan.step_key is not None else None
    )
    wires = outline_step.input_bindings if outline_step is not None else {}
    types = await content.process_contracts.type_model(
        CollectionVersionRef.parse(view.bindings.content_version)
    )
    fitted = step_values(
        step,
        inputs,
        await _items_read(content, view, inputs, plan.input_values, types),
        workflow_defaults=await _workflow_defaults(content, view, plan),
        wires=wires,
        types=types,
        # The roles the project assigns decide whether a Workflow's default applies (Q1 option A).
        # This step's values come as `values`; the facts give its wires what has run.
        facts=replace(
            wiring_facts(view, NOTHING_RETRIED),
            bound_roles=await content.process_contracts.bound_roles(
                CollectionVersionRef.parse(view.bindings.content_version)
            ),
        ),
        # A slot a switch carried an output into is filled as a picked entry's is (F126).
        entries=frozenset(plan.input_entries) | _carried_slots(view, plan),
    )
    # A wired slot nothing fills is the wiring's problem, not this run's values: reading the
    # slot reports it as an input with no output yet (`missing_input`).
    problems = tuple(
        problem
        for problem in fitted.problems
        if not (problem.code is DisabledCode.MISSING_INPUT and problem.input in wires)
    )
    if not problems:
        return fitted.values, None
    return fitted.values, DmwError(
        ErrorCode.INVALID_VALUE,
        "The input values do not fit the step's inputs.",
        details={
            "field": f"input_values.{problems[0].input}",
            "rule": problems[0].code.value,
            "problems": [
                {
                    "field": f"input_values.{problem.input}",
                    "rule": problem.code.value,
                    "source": None if problem.source is None else problem.source.value,
                }
                for problem in problems
            ],
        },
    )


async def _items_read(
    content: ContentModule,
    view: PathView,
    inputs: tuple[InputDeclaration, ...],
    values: Mapping[str, JsonValue],
    types: TypeModel,
) -> Mapping[str, JsonValue]:
    """The values, each version reference picked for an input of an item type (module B's
    `picked_reference`, by `types`) read as the item itself, `{ref, kind, content}` (F38:
    the web app's picker sends the reference, and the server, not the client, reads what it
    names). An annotation set picked for an annotations input is read as its annotations,
    if module B says it fits the Thread's documents (#230). A
    value that fits as given, such as text for an input that also takes text, stays. The
    item must be in the Thread's content version or a library it pins
    (`RESOURCE_NOT_FOUND` otherwise); any other value stays as given, for `step_values`
    to check."""
    declarations = {entry.name: entry for entry in inputs}
    version = CollectionVersionRef.parse(view.bindings.content_version)
    read: dict[str, JsonValue] = dict(values)
    for name, value in values.items():
        declaration = declarations.get(name)
        if declaration is None:
            continue
        listed = listed_references(declaration, value, types)
        if listed is not None and isinstance(value, list):
            read[name] = [
                element if reference is None else await _item_read(content, version, reference)
                for element, reference in zip(value, listed, strict=True)
            ]
            continue
        reference = picked_reference(declaration, value, types)
        if reference is not None:
            read[name] = await _item_read(content, version, reference)
        picked_set = picked_annotation_set(declaration, value, types)
        if picked_set is not None:
            read[name] = await content.examples.annotation_set_value(
                version, picked_set, view.bindings.bound_documents
            )
    return read


async def _item_read(
    content: ContentModule, version: CollectionVersionRef, reference: VersionRef
) -> JsonValue:
    """The item a reference names, if the content version or a library it pins has it."""
    await content.process_items.find_item(version, reference.item_id)
    item = await content.process_items.item_value(
        version, PinnedItemSelector(version=str(reference))
    )
    return item.model_dump(mode="json")


def _carried_slots(view: PathView, plan: TurnPlan) -> frozenset[str]:
    """The slots of this step of the Thread's Workflow a switch carried an output into; none
    for a step version run ad hoc."""
    if plan.step is not None or plan.step_key is None:
        return frozenset()
    return view.carried_slots(plan.step_key)


async def _workflow_defaults(
    content: ContentModule, view: PathView, plan: TurnPlan
) -> Mapping[str, JsonValue]:
    """What module B resolves as the Thread's Workflow's defaults for this step's inputs,
    nested Workflows included; none for a step version run ad hoc or a Thread without a
    Workflow."""
    if view.workflow is None or plan.step is not None or plan.step_key is None:
        return MappingProxyType({})
    return await content.process_contracts.workflow_defaults(
        CollectionVersionRef.parse(view.bindings.content_version),
        VersionRef.parse(view.workflow),
        plan.step_key,
    )


def human_step_request(
    step: HumanStepDefinition,
    outline_step: OutlineStep,
    view: PathView,
    values: Mapping[str, JsonValue],
) -> HumanStepRequestedPayload:
    """The request of a Workflow's human step: its instructions, in its other languages too,
    its inputs and its response, frozen as the pinned definition gives them."""
    return HumanStepRequestedPayload(
        kind="human_step_requested",
        step_key=outline_step.key,
        step=str(outline_step.step),
        instructions=step.instructions,
        translations=request_translations(step),
        inputs=_human_step_inputs(step, outline_step, view, values),
        response=step.response.model_dump(mode="json"),
        placement=outline_step.placement,
    )


def _human_step_inputs(
    step: HumanStepDefinition,
    outline_step: OutlineStep,
    view: PathView,
    values: Mapping[str, JsonValue],
) -> tuple[HumanStepInput, ...]:
    """What a human step shows, frozen in its request: each slot's value from `values`
    (`fitted_values`: this run's, else a default), else the output it reads: its wired
    part's latest, or one a switch carried into it (`wired_or_carried`)."""
    labels = {declared.name: declared.label for declared in step.declared_inputs or ()}
    inputs: list[HumanStepInput] = []
    for slot, accepted in step.inputs.items():
        if slot in values:
            value = values[slot]
            inputs.append(
                HumanStepInput(
                    slot=slot,
                    from_entry=None,
                    part=None,
                    text=value if isinstance(value, str) else readable_json_text(value),
                    value=ToolValueOutput(
                        output_kind="value",
                        value_kind=_given_kind(accepted.accepts, value),
                        value=value,
                        digest=tool_value_digest(value),
                    ),
                    label=labels.get(slot),
                )
            )
            continue
        binding = outline_step.input_bindings.get(slot)
        found = wired_or_carried(view, outline_step, slot)
        output = None if found is None else found[0]
        part = found[1] if found is not None else binding[1] if binding is not None else None
        structured = output.structured if output is not None else None
        inputs.append(
            HumanStepInput(
                slot=slot,
                from_entry=output.entry if output is not None else None,
                part=part,
                text=(
                    structured_output_text(structured)
                    if structured is not None
                    else (output.text or "" if output is not None else "")
                ),
                value=structured,
                label=labels.get(slot),
            )
        )
    return tuple(inputs)


def _given_kind(accepts: Sequence[ValueKind], value: JsonValue) -> ValueKind:
    """The kind a given value is recorded as: text where the slot takes text, else the
    first accepted kind whose check takes it, so a result's key is a `result` (A8)."""
    if isinstance(value, str) and ValueKind.TEXT in accepts:
        return ValueKind.TEXT
    return next((kind for kind in accepts if not given_value_problems(kind, value)), accepts[0])


def request_translations(step: HumanStepDefinition) -> dict[str, RequestTranslation] | None:
    """What a human step's request shows in the definition's other languages (P-21, W-22
    T-1b), so the web app reads no item for it; `None` when it has no such translation."""
    shown = {"instructions", "choice_labels", "input_labels"}  # the fields RequestTranslation has
    found = {
        language: RequestTranslation.model_validate(translation.model_dump(include=shown))
        for language, translation in (step.translations or {}).items()
        if any(getattr(translation, field) is not None for field in shown)
    }
    return found or None


def missing_input(slot: str, message: str) -> DmwError:
    return DmwError(
        ErrorCode.RESOURCE_NOT_FOUND,
        message,
        details={"resource_kind": "input", "slot": slot},
    )
