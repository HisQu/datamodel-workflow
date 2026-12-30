"""The values a person gives a Run's steps, checked before the Thread writes them: at a start, a
switch and a run to a step module B checks each against the Workflow's inputs, by its destination
(`<flat step key>.<input>`); then, there and at a step's own run, a built-in tool's own reader
reads the values bound for it (`BUILTIN_START_READERS`), so a value the step's tool would refuse,
such as a repository address carrying a credential, is refused and never stored in the Thread's
log (Sol review, 3 Dec). It reads the steps of the Workflow's outline; a step
version run ad hoc is outside it (threads.md T-16)."""

from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING

from dmw.content.public.process import DESTINATION_SEPARATOR, as_destinations
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.threads.domain.lifecycles import StepProgressState
from dmw.threads.domain.workflow_event_entries import RunValues
from dmw.threads.preparation.step_catalogue.catalogue import BUILTIN_START_READERS
from dmw.threads.preparation.wiring_facts import available_types

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.threads.domain.path_types import PathView, WorkflowOutline
    from dmw.threads.domain.settings import ThreadBindings


async def checked_start_values(
    content: ContentModule,
    workflow: VersionRef | None,
    bindings: ThreadBindings,
    values: Mapping[str, JsonValue],
) -> Mapping[str, JsonValue]:
    """The start's values by destination, as module B checks and resolves them."""
    if not values:
        return MappingProxyType({})
    if workflow is None:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "Input values go to a Workflow's steps; this Thread starts without one.",
            details={"field": "input_values", "rule": "not_taken_by_this_step"},
        )
    return await content.process_contracts.start_values(
        CollectionVersionRef.parse(bindings.content_version),
        workflow,
        available_types(bindings),
        values,
    )


async def checked_run_values(
    content: ContentModule,
    outline: WorkflowOutline | None,
    view: PathView,
    values: Mapping[str, JsonValue] | None,
) -> RunValues | None:
    """The values a run to a step sends for the step due now (PC-3), checked by module B as
    a start's values for that step are: one that names no input of it, that the Thread's
    bindings fill, or that doesn't fit is an error, and nothing is written."""
    if not values:
        return None
    due = StepProgressState.DUE
    step_key = next((k for k, p in view.step_progress.items() if p.state is due), None)
    if step_key is None or view.workflow is None:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "No step is due to take the values.",
            details={"field": "input_values"},
        )
    destinations = as_destinations(step_key, values)
    await content.process_contracts.start_values(
        CollectionVersionRef.parse(view.bindings.content_version),
        VersionRef.parse(view.workflow),
        available_types(view.bindings),
        destinations,
    )
    read_builtin_inputs(outline, destinations)
    return RunValues(step_key=step_key, values=dict(values))


def read_builtin_inputs(outline: WorkflowOutline | None, values: Mapping[str, JsonValue]) -> None:
    """Each text value, by destination, bound for a built-in tool's input that has its own
    reader, read by it; the reader's refusal stops the write."""
    for destination, value in values.items():
        key, _, name = destination.rpartition(DESTINATION_SEPARATOR)
        step = None if outline is None else outline.step(key)
        if step is None or step.builtin_tool is None or not isinstance(value, str):
            continue
        reader = BUILTIN_START_READERS.get((step.builtin_tool, name))
        if reader is not None:
            reader(value)
