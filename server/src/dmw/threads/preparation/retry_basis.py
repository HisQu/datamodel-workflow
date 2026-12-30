"""What a failed step's Try again runs with (#230/#231 review R2-03, R2-04, R2-07; the
orchestrator's brief of 25 Nov): the values its
failed attempt ran with, read back from that attempt's request entry, by step input name.
Planning and execution read this one basis (`LoadedThread.retried`). Nothing new is stored.
Pure."""

from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from dmw.content.public.process import (
    AgentStepDefinition,
    InputSource,
    ToolStepDefinition,
    as_given,
    at_step,
)
from dmw.threads.domain.entries import HumanStepRequestedPayload
from dmw.threads.domain.lifecycles import StepProgressState
from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
from dmw.threads.domain.turn_entries import ToolValueOutput, TurnRequestedPayload
from dmw.threads.preparation.tool_values import slots_read

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from pydantic import JsonValue

    from dmw.content.public.process import StepDefinition, WorkflowPlanner
    from dmw.threads.domain.entries import EntryPayload, ThreadEntry
    from dmw.threads.domain.path_types import PathView

type RetriedValues = Mapping[str, Mapping[str, JsonValue]]
"""Step key → the values its failed attempt ran with, by step input name."""

NOTHING_RETRIED: Final[RetriedValues] = MappingProxyType({})


def retried_values(
    planner: WorkflowPlanner, view: PathView, path: Sequence[ThreadEntry]
) -> RetriedValues:
    """Each failed step's values its latest attempt ran with, for the inputs a run's value
    fills, as module B gives them back (`as_given`: an item as its reference, a value the
    input takes anyway left out; a picked annotation set as its version, `_picked`): an agent
    turn's input values; a tool turn's parameters and the values given to the slots its tool
    inputs read, by slot name; none from a step version
    run ad hoc under the key. A step that succeeds, is skipped or is reset by an earlier step
    running again is no longer failed, so its next run starts from the start's values
    again."""
    failed = [
        key
        for key, progress in view.step_progress.items()
        if progress.state is StepProgressState.FAILED and key in view.step_requests
    ]
    if not failed:
        return NOTHING_RETRIED
    payloads = {entry.number: entry.payload for entry in path}
    found: dict[str, Mapping[str, JsonValue]] = {}
    for key in failed:
        step, declared = planner.flat.step(key), planner.declarations.get(key)
        if step is None or declared is None:
            continue
        payload = payloads.get(view.step_requests[key])
        if isinstance(
            payload, TurnRequestedPayload | ToolTurnRequestedPayload
        ) and payload.step not in {None, str(step.step)}:
            continue  # a step version run ad hoc under the key is no attempt of this step
        ran = request_values(payload, step.definition)
        defaults = at_step(planner.workflow_defaults, key)
        earlier = at_step(view.start_values, key)
        given = {
            declaration.name: value
            for declaration in declared.inputs
            if declaration.name in ran
            and (
                value := as_given(
                    step.definition,
                    declaration,
                    ran[declaration.name],
                    earlier=earlier,
                    workflow_default=defaults.get(declaration.name),
                    types=planner.types,
                )
            )
            is not None
        }
        if given:
            found[key] = MappingProxyType(given)
    return MappingProxyType(found)


def request_values(
    payload: EntryPayload | None, definition: StepDefinition
) -> Mapping[str, JsonValue]:
    """The values a step's own request recorded, by step input name. A tool turn records a
    slot's value under the tool input that reads it, and marks it given when no entry filled
    it, as a person's step does. A parameter under a slot's name is no input of the step."""
    if isinstance(payload, HumanStepRequestedPayload):
        return {
            shown.slot: shown.value.value
            for shown in payload.inputs
            if shown.from_entry is None and isinstance(shown.value, ToolValueOutput)
        }
    if isinstance(payload, TurnRequestedPayload):
        return {**payload.input_values, **_picked(payload, definition)}
    if not isinstance(payload, ToolTurnRequestedPayload) or not isinstance(
        definition, ToolStepDefinition
    ):
        return MappingProxyType({})
    given = {
        use.input
        for use in payload.versions_used.inputs
        if use.source == "input" and use.input_entry is None
    }
    recorded = payload.run.inputs
    slots = {
        slot: recorded[name].value
        for name, slot in slots_read(definition).items()
        if name in given and name in recorded
    }
    parameters = payload.run.parameters
    return {name: parameters[name] for name in parameters if name not in definition.slots()} | slots


def _picked(payload: TurnRequestedPayload, definition: StepDefinition) -> Mapping[str, JsonValue]:
    """The inputs an agent turn read in place of the version a person picked, as that version
    (#230: an annotation set's annotations are given again as the set, so Try again shows the
    pick and module B checks its fit again): the one version its placeholder recorded."""
    if not isinstance(definition, AgentStepDefinition):
        return MappingProxyType({})
    picked: dict[str, JsonValue] = {}
    for use in payload.versions_used.placeholders:
        source = definition.placeholders.get(use.placeholder)
        if (
            use.source == "input"
            and isinstance(source, InputSource)
            and len(use.references_read) == 1
        ):
            picked[source.input] = use.references_read[0]
    return picked
