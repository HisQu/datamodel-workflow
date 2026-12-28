"""Save as Workflow, as pure functions over the picked entries (reviews.md R-8, FR-WF-3).

A step turn or a human step pins the step version it ran (`domain/saved_picks.py` reads
them); a reply turn (free conversation) becomes a new prompt from the messages it covered and
a new agent step pinning it. Input bindings come from what each step actually read: an input
entry produced by another picked step binds the slot to that step's part. Nothing here
reads or writes; the service resolves versions and proposes the edits.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Final

from dmw.content.public.process import (
    AgentStepDefinition,
    CompactionMethod,
    InputBinding,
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
from dmw.threads.domain.saved_picks import invalid_save
from dmw.threads.preparation.step_catalogue.catalogue import READ_REACH
from dmw.threads.preparation.turn_policy import reply_requirements

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.content.public.process import StepDefinition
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
    text = "\n\n".join(picked.covered_texts)
    if not text.strip():
        message = f"Entry {picked.pick.entry_number} covered no message text."
        raise invalid_save(message, field="steps")
    return PromptContent(
        kind="prompt",
        name=fitted_name(f"{workflow_name} · {key}"),
        text=PromptTemplate.literal_body(text),
    )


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
    derived_from: str,
) -> WorkflowContent:
    """The Workflow pinning `steps` in path order, wired by what each step read."""
    producer_of: dict[int, int] = {
        number: position for position, entry in enumerate(picked) for number in entry.produced
    }
    workflow_steps = [
        StepUse(
            key=keys[position],
            step=steps[position],
            role=WorkflowRole.MAIN,
            start=entry.pick.start,
            input_bindings=_bindings(
                position,
                entry=entry,
                picked=picked,
                keys=keys,
                definitions=definitions,
                producer_of=producer_of,
            ),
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


def _bindings(  # noqa: PLR0913 - one step's wiring
    position: int,
    *,
    entry: PickedEntry,
    picked: Sequence[PickedEntry],
    keys: Sequence[str],
    definitions: Sequence[StepDefinition],
    producer_of: Mapping[int, int],
) -> dict[str, InputBinding]:
    definition = definitions[position]
    bindings: dict[str, InputBinding] = {}
    for source, input_entry in entry.input_entries.items():
        slot = _slot_of(definition, source)
        producer = producer_of.get(input_entry)
        if slot is None or producer is None or producer >= position:
            continue
        part = _part(
            picked[producer].produced[input_entry],
            definitions[producer],
            frozenset(definition.slots()[slot].accepts),
        )
        if part is not None:
            bindings[slot] = InputBinding(from_step=keys[producer], part=part)
    return bindings


def _slot_of(definition: StepDefinition, source: str) -> str | None:
    """The input slot a placeholder (agent step) or slot name (human step) reads."""
    if isinstance(definition, AgentStepDefinition):
        placeholder = definition.placeholders.get(source)
        return placeholder.input if isinstance(placeholder, InputSource) else None
    return source if source in definition.slots() else None


def _part(
    produced_kind: str, producer: StepDefinition, accepts: frozenset[ValueKind]
) -> OutputPartName | None:
    if isinstance(producer, ToolStepDefinition):
        return None  # tool turns are not saved as steps yet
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
