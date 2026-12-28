"""Save as Workflow, as pure functions over a Thread's path (reviews.md R-8, FR-WF-3).

A pick names one entry on the path: a step turn or a human step pins the step version it
ran; a reply turn (free conversation) becomes a new prompt from the messages it covered and
a new agent step pinning it. Input bindings come from what each step actually read: an input
entry produced by another picked step binds the slot to that step's part. Nothing here
reads or writes; the service resolves versions and proposes the edits.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import StrEnum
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
    StepStart,
    StepUse,
    TextOutput,
    ToolPermissions,
    ToolStepDefinition,
    ValueKind,
    WorkflowContent,
    WorkflowRole,
)
from dmw.content.public.project import fitted_name
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads.domain.entries import HumanInputPayload, HumanStepRequestedPayload
from dmw.threads.domain.message_entries import MessagePayload
from dmw.threads.domain.turn_entries import (
    StepOutputPayload,
    TurnFinishedPayload,
    TurnRequestedPayload,
)
from dmw.threads.preparation.step_catalogue.catalogue import READ_REACH
from dmw.threads.preparation.turn_policy import reply_requirements
from dmw.threads.protocol.turns import TurnKind, TurnOutcome

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

    from dmw.content.public.process import StepDefinition
    from dmw.threads.domain.entries import ThreadEntry

KEY_PATTERN: Final = re.compile(r"^[a-z][a-z0-9_]{0,62}$")
_PLACEHOLDER_IN_TEXT: Final = re.compile(r"\{([a-z][a-z0-9_]{0,62})\}")
_NOT_KEY_CHARACTER: Final = re.compile(r"[^a-z0-9_]+")
_MAXIMUM_KEY_LENGTH: Final = 63
NONE_COMPACTION: Final = CompactionMethod(method="none", version=1, parameters={})
_PART_PREFERENCE: Final = {
    "step_output": (OutputPartName.RESULT, OutputPartName.ANSWER),
    "turn_finished": (OutputPartName.ANSWER, OutputPartName.RESULT),
    "human_input": (OutputPartName.RESULT, OutputPartName.CHOICE, OutputPartName.COMMENT),
}


class PickedKind(StrEnum):
    STEP_TURN = "step_turn"
    REPLY_TURN = "reply_turn"
    HUMAN_STEP = "human_step"


@dataclass(frozen=True, slots=True)
class WorkflowPick:
    """One entry the participant picked, with the key and start they chose."""

    entry_number: int
    key: str | None
    start: StepStart


@dataclass(frozen=True, slots=True)
class PickedEntry:
    """A pick read from the path: what ran, and which entries it produced."""

    pick: WorkflowPick
    kind: PickedKind
    step: str | None
    """The pinned step version; `None` for a reply turn, whose step is created."""
    step_key: str | None
    input_entries: Mapping[str, int]
    """Per placeholder (agent) or slot (human), the entry its input came from."""
    produced: Mapping[int, str]
    """Entry number → kind of each entry this pick produced."""
    covered_texts: tuple[str, ...] = ()
    dmw_tools: tuple[str, ...] = ()
    item_tools: tuple[str, ...] = ()
    """The tool versions the reply turn could run with `run_tool` (W2-6)."""


@dataclass(slots=True)
class _PathIndex:
    by_number: dict[int, ThreadEntry] = field(default_factory=dict)
    turn_entries: dict[str, list[ThreadEntry]] = field(default_factory=dict)
    answers: dict[int, ThreadEntry] = field(default_factory=dict)


def read_picks(
    path: Sequence[ThreadEntry], picks: Sequence[WorkflowPick], *, saved_at: int
) -> tuple[PickedEntry, ...]:
    """The picks as they ran on the path up to `saved_at`; `INVALID_VALUE` naming the first
    pick that is not a finished step, reply or answered human step, or out of order."""
    index = _index(entry for entry in path if entry.number <= saved_at)
    if saved_at not in index.by_number:
        message = "The Thread has no entry with this number on its path."
        raise _invalid(message, field="saved_at")
    numbers = [pick.entry_number for pick in picks]
    if not picks or numbers != sorted(set(numbers)):
        message = "Pick at least one entry, each once, in path order."
        raise _invalid(message, field="steps")
    return tuple(_picked(index, pick) for pick in picks)


def _index(entries: Iterable[ThreadEntry]) -> _PathIndex:
    index = _PathIndex()
    for entry in entries:
        index.by_number[entry.number] = entry
        payload = entry.payload
        if isinstance(payload, StepOutputPayload | TurnFinishedPayload):
            index.turn_entries.setdefault(payload.turn_id, []).append(entry)
        elif isinstance(payload, HumanInputPayload):
            index.answers[payload.answers_entry] = entry
    return index


def _picked(index: _PathIndex, pick: WorkflowPick) -> PickedEntry:
    entry = index.by_number.get(pick.entry_number)
    payload = entry.payload if entry is not None else None
    if isinstance(payload, TurnRequestedPayload):
        return _turn(index, pick, payload)
    if isinstance(payload, HumanStepRequestedPayload):
        return _human_step(index, pick, payload)
    message = f"Entry {pick.entry_number} is not a turn or a human step on the path."
    raise _invalid(message, field="steps")


def _turn(index: _PathIndex, pick: WorkflowPick, payload: TurnRequestedPayload) -> PickedEntry:
    """A completed step turn pins its step; a completed reply turn carries its messages."""
    produced = {
        item.number: item.payload.kind for item in index.turn_entries.get(payload.turn_id, [])
    }
    finished = [
        item.payload
        for item in index.turn_entries.get(payload.turn_id, [])
        if isinstance(item.payload, TurnFinishedPayload)
    ]
    if not finished or finished[0].outcome is not TurnOutcome.COMPLETED:
        message = f"Entry {pick.entry_number} is a turn that did not complete."
        raise _invalid(message, field="steps")
    if payload.turn_kind is TurnKind.REPLY:
        messages = (index.by_number.get(number) for number in payload.covers)
        covered = tuple(
            message.payload.text
            for message in messages
            if message is not None and isinstance(message.payload, MessagePayload)
        )
        return PickedEntry(
            pick=pick,
            kind=PickedKind.REPLY_TURN,
            step=None,
            step_key=None,
            input_entries={},
            produced=produced,
            covered_texts=covered,
            # The Run gives every turn its reads (T-3a); the step names the rest.
            dmw_tools=tuple(tool for tool in payload.tools.dmw if tool not in READ_REACH),
            item_tools=payload.item_tools,
        )
    return PickedEntry(
        pick=pick,
        kind=PickedKind.STEP_TURN,
        step=payload.step,
        step_key=payload.step_key,
        input_entries={
            use.placeholder: use.input_entry
            for use in payload.versions_used.placeholders
            if use.source == "input" and use.input_entry is not None
        },
        produced=produced,
    )


def _human_step(
    index: _PathIndex, pick: WorkflowPick, payload: HumanStepRequestedPayload
) -> PickedEntry:
    """An answered person step pins its step."""
    answer = index.answers.get(pick.entry_number)
    if answer is None:
        message = f"Entry {pick.entry_number} is a human step nobody answered."
        raise _invalid(message, field="steps")
    return PickedEntry(
        pick=pick,
        kind=PickedKind.HUMAN_STEP,
        step=payload.step,
        step_key=payload.step_key,
        input_entries={
            given.slot: given.from_entry for given in payload.inputs if given.from_entry is not None
        },
        produced={answer.number: "human_input"},
    )


def escaped_prompt_text(text: str) -> str:
    """`text` as a prompt body that renders to exactly `text` (W-2): every `{name}` is
    escaped as `{{name}}`."""
    escaped = _PLACEHOLDER_IN_TEXT.sub(r"{{\1}}", text)
    if PromptTemplate.parse(escaped).render({}) != text:
        message = "A message cannot be written as a prompt without placeholders."
        raise _invalid(message, field="steps")
    return escaped


def reply_prompt(workflow_name: str, key: str, picked: PickedEntry) -> PromptContent:
    """The prompt a reply turn becomes: the messages it covered, in order."""
    text = "\n\n".join(picked.covered_texts)
    if not text.strip():
        message = f"Entry {picked.pick.entry_number} covered no message text."
        raise _invalid(message, field="steps")
    return PromptContent(
        kind="prompt", name=fitted_name(f"{workflow_name} · {key}"), text=escaped_prompt_text(text)
    )


def reply_step(workflow_name: str, key: str, picked: PickedEntry, prompt: str) -> StepContent:
    """The agent step a reply turn becomes: text output, the turn's DMW tools, the Thread's
    session, no compaction, and no capability it did not need."""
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
            tools=ToolPermissions(
                dmw=picked.dmw_tools, item_tools=picked.item_tools, skill_servers=()
            ),
            output=TextOutput(kind="text"),
            session=SessionPolicy(mode=SessionMode.THREAD),
            context_compaction=NONE_COMPACTION,
            requirements=reply_requirements(picked.dmw_tools),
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
            raise _invalid(message, field="steps")
        ran_under = entry.step_key or step_names[entry.pick.entry_number]
        wanted = given or (
            ran_under if KEY_PATTERN.fullmatch(ran_under) is not None else _key_of(ran_under)
        )
        if given is not None and given in keys:
            message = f"The key '{given}' is used twice."
            raise _invalid(message, field="steps")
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


def _invalid(message: str, *, field: str) -> DmwError:
    return DmwError(ErrorCode.INVALID_VALUE, message, details={"field": field})
