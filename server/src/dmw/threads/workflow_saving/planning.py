"""Save as Workflow, as pure functions over the picked entries (reviews.md R-8, FR-WF-3).

A step turn, a tool step or a human step pins the step version it ran (`domain/saved_picks.py` reads
them); a reply turn (free conversation) becomes a new prompt from the messages it covered and
a new agent step pinning it. Input bindings come from what each step actually read: an input
entry produced by another picked step binds the slot to that step's part. Any other input is
left open, and a required one without a default becomes an input of the Workflow (W-7).
Nothing here reads or writes; the service resolves versions and proposes the edits.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Final

from dmw.content.public.item_reads import selector_inputs
from dmw.content.public.process import (
    DESTINATION_SEPARATOR,
    AgentStepDefinition,
    CompactionMethod,
    HumanStepDefinition,
    InputBinding,
    InputFill,
    InputSource,
    OutputPartName,
    PromptContent,
    PromptTemplate,
    SequenceStructure,
    SessionMode,
    SessionPolicy,
    StepContent,
    StepUse,
    TextOutput,
    ToolPermissions,
    ToolStepDefinition,
    ValueKind,
    WorkflowContent,
    WorkflowRole,
)
from dmw.content.public.project import fitted_name
from dmw.content.public.workflow_inputs import asking_for, needs_entry
from dmw.threads.domain.saved_picks import invalid_save
from dmw.threads.preparation.step_catalogue.answered_inputs import ANSWERED_INPUTS
from dmw.threads.preparation.step_catalogue.catalogue import READ_REACH
from dmw.threads.preparation.tool_values import slots_read
from dmw.threads.preparation.turn_policy import reply_requirements

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.content.public.process import StepDefinition
    from dmw.content.public.services import DraftWorkflow
    from dmw.threads.domain.saved_picks import PickedEntry

KEY_PATTERN: Final = re.compile(r"^[a-z][a-z0-9_]{0,62}$")
_NOT_KEY_CHARACTER: Final = re.compile(r"[^a-z0-9_]+")
_MAXIMUM_KEY_LENGTH: Final = 63
NONE_COMPACTION: Final = CompactionMethod(method="none", version=1, parameters={})
_PART_PREFERENCE: Final = {
    "step_output": (OutputPartName.RESULT, OutputPartName.ANSWER),
    "turn_finished": (OutputPartName.ANSWER, OutputPartName.RESULT),
    "human_input": (OutputPartName.RESULT, OutputPartName.CHOICE, OutputPartName.COMMENT),
}


def reply_prompt(workflow_name: str, key: str, picked: PickedEntry) -> PromptContent:
    """The prompt a reply turn becomes: the messages it covered, in order, as literal text (W-2)."""
    text = PromptTemplate.literal_body("\n\n".join(picked.covered_texts))
    return PromptContent(kind="prompt", name=fitted_name(f"{workflow_name} · {key}"), text=text)


def reply_step(workflow_name: str, key: str, picked: PickedEntry, prompt: str) -> StepContent:
    """The agent step a reply turn becomes: text output, the turn's DMW tools, the Thread's
    session, no compaction, and no capability it did not need."""
    # The Run gives every turn its reads (T-3a); the step names the rest.
    dmw_tools = tuple(tool for tool in picked.dmw_tools if tool not in READ_REACH)
    return StepContent(
        kind="step",
        definition=AgentStepDefinition(
            kind="agent",
            name=fitted_name(f"{workflow_name} · {key}"),
            description=f"Saved from Thread entry {picked.pick.entry_number}.",
            prompt=prompt,
            placeholders={},
            inputs={},
            skills=(),
            tools=ToolPermissions(dmw=dmw_tools, item_tools=picked.item_tools, skill_servers=()),
            output=TextOutput(kind="text"),
            session=SessionPolicy(mode=SessionMode.THREAD),
            context_compaction=NONE_COMPACTION,
            requirements=reply_requirements(dmw_tools),
            limits=None,
        ),
    )


def workflow_keys(picked: Sequence[PickedEntry], step_names: Mapping[int, str]) -> tuple[str, ...]:
    """A unique key per pick: the given one, else the step key it ran under, else one made
    from it (a sub-workflow's `outer.inner`, P-13) or from the step's name."""
    keys: list[str] = []
    for entry in picked:
        given = entry.pick.key
        if given is not None and KEY_PATTERN.fullmatch(given) is None:
            message = f"'{given}' is not a step key ([a-z][a-z0-9_]{{0,62}})."
            raise invalid_save(message, field="steps")
        ran_under = entry.step_key or step_names[entry.pick.entry_number]
        wanted = given or (
            ran_under if KEY_PATTERN.fullmatch(ran_under) is not None else _key_of(ran_under)
        )
        if given is not None and given in keys:
            message = f"The key '{given}' is used twice."
            raise invalid_save(message, field="steps")
        keys.append(_unique(wanted, keys))
    return tuple(keys)


def saved_workflow(  # noqa: PLR0913 - the Workflow's parts, by keyword
    *,
    name: str,
    description: str,
    picked: Sequence[PickedEntry],
    keys: Sequence[str],
    steps: Sequence[str],
    definitions: Sequence[StepDefinition],
    derived_from: str | None,
) -> WorkflowContent:
    """The Workflow pinning `steps` in path order, wired by what each step read."""
    wires = input_wires(picked, definitions)
    workflow_steps = [
        StepUse(
            key=keys[position],
            step=steps[position],
            role=WorkflowRole.MAIN,
            start=entry.pick.start,
            input_bindings={
                slot: InputBinding(from_step=keys[producer], part=part)
                for slot, (producer, part) in wires[position].items()
            },
        )
        for position, entry in enumerate(picked)
    ]
    return WorkflowContent(
        kind="workflow",
        name=fitted_name(name),
        description=description,
        structure=SequenceStructure(kind="sequence"),
        steps=tuple(workflow_steps),
        exports={},
        derived_from=derived_from,
    )


def answered_slot(definition: StepDefinition) -> str | None:
    """The slot whose person's answer a tool step's effect acts on: no given value stands in for
    it, so it is wired or the save is refused."""
    if not isinstance(definition, ToolStepDefinition):
        return None
    return slots_read(definition).get(ANSWERED_INPUTS.get(definition.tool, ""))


def require_answers(workflow: WorkflowContent, definitions: Mapping[str, StepDefinition]) -> None:
    """Refuse a step that acts on a person's answer and is not wired to a person's step, one that
    reads the answer from no slot included: a fixed item is no answer given in the new Run."""
    for use in workflow.steps:
        definition = definitions[use.key]
        if not isinstance(definition, ToolStepDefinition) or not isinstance(use, StepUse):
            continue
        if definition.tool not in ANSWERED_INPUTS:
            continue
        wire = use.input_bindings.get(answered_slot(definition) or "")
        if wire is None or not isinstance(definitions[wire.from_step], HumanStepDefinition):
            message = f"'{use.key}' acts on a person's answer: it needs a wire from their step."
            raise invalid_save(message, field="steps")


def with_open_inputs(
    workflow: WorkflowContent, draft: DraftWorkflow, definitions: Mapping[str, StepDefinition]
) -> WorkflowContent:
    """`workflow` as it asks for what no picked step fills. Module B reads such an input as open
    from its `draft`, but as filled only once it is stored; so the whole list is stored where a
    required slot is open, and nothing where none is. A slot that needs an entry is no question:
    left out, it is refused where it is required (PRV-198: no value of the Run is a default)."""
    require_answers(workflow, definitions)
    unasked = {
        f"{plan.key}{DESTINATION_SEPARATOR}{planned.declaration.name}"
        for plan in draft.plans
        for planned in plan.inputs
        if needs_entry(definitions[plan.key], planned)
    }
    unfilled = {
        f"{key}{DESTINATION_SEPARATOR}{slot}"
        for key, fills in draft.input_fills.items()
        for slot, fill in fills.items()
        if fill is InputFill.MISSING and definitions[key].slots()[slot].required
    }
    asked = [item for item in draft.declared_inputs if item.destination not in unasked]
    return asking_for(workflow, asked) if unfilled - unasked else workflow


def input_wires(
    picked: Sequence[PickedEntry], definitions: Sequence[StepDefinition]
) -> tuple[Mapping[str, tuple[int, str]], ...]:
    """Per pick, each slot an earlier pick fills: that pick's position and the part it gives,
    which a tool step's own reading or a tool's output names. A wire hangs on its two picks
    alone, whatever else is picked."""
    producer_of = {
        number: position for position, entry in enumerate(picked) for number in entry.produced
    }
    wires: list[Mapping[str, tuple[int, str]]] = []
    for position, (entry, definition) in enumerate(zip(picked, definitions, strict=True)):
        found: dict[str, tuple[int, str]] = {}
        for source, input_entry in entry.input_entries.items():
            producer = producer_of.get(input_entry)
            by_tool = producer is not None and picked[producer].tool
            slot = _slot_of(definition, source, by_tool=by_tool)
            if slot is None or producer is None or producer >= position:
                continue
            part = (
                entry.parts.get(source)
                if entry.parts is not None
                else _part(
                    picked[producer].produced[input_entry],
                    definitions[producer],
                    frozenset(definition.slots()[slot].accepts),
                )
            )
            if part is not None:
                found[slot] = (producer, part)
        wires.append(found)
    return tuple(wires)


def _slot_of(definition: StepDefinition, source: str, *, by_tool: bool) -> str | None:
    """The input slot a placeholder (agent step), slot name (human step) or tool input reads; a
    ranked few-shot selector's is its ranking's, where a tool made that."""
    if isinstance(definition, ToolStepDefinition):
        return slots_read(definition).get(source)
    if isinstance(definition, AgentStepDefinition):
        placeholder = definition.placeholders.get(source)
        if isinstance(placeholder, InputSource):
            return placeholder.input
        source = selector_inputs(definition).get(source, "") if by_tool else ""
    return source if source in definition.slots() else None


def _part(
    produced_kind: str, producer: StepDefinition, accepts: frozenset[ValueKind]
) -> str | None:
    if isinstance(producer, ToolStepDefinition):
        return produced_kind
    parts = producer.output_part_kinds()
    for part in _PART_PREFERENCE.get(produced_kind, ()):
        if part in parts and parts[part] & accepts:
            return part
    return None


def _key_of(name: str) -> str:
    key = _NOT_KEY_CHARACTER.sub("_", name.casefold()).strip("_")
    if not key or not key[0].isalpha():
        key = f"step_{key}".rstrip("_")
    return key[:_MAXIMUM_KEY_LENGTH]


def _unique(key: str, taken: Sequence[str]) -> str:
    candidate = key
    number = 2
    while candidate in taken:
        suffix = f"_{number}"
        candidate = f"{key[: _MAXIMUM_KEY_LENGTH - len(suffix)]}{suffix}"
        number += 1
    return candidate
