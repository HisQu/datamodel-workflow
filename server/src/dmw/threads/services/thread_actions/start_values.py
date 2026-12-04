"""A Run's start values, checked before the Thread writes them: module B checks each against
the Workflow's inputs and resolves it to its destination (`<flat step key>.<input>`), then a
built-in tool's own reader reads the values bound for it (`BUILTIN_START_READERS`), so a value
the step's tool would refuse, such as a repository address carrying a credential, is refused
at the start and never stored in the Thread's log (Sol review, 3 Dec)."""

from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING

from dmw.content.public.process import DESTINATION_SEPARATOR
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import CollectionVersionRef
from dmw.threads.preparation.step_catalogue.catalogue import BUILTIN_START_READERS
from dmw.threads.preparation.wiring_facts import available_types

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.kernel.refs import VersionRef
    from dmw.threads.domain.path_types import WorkflowOutline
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


def read_builtin_inputs(outline: WorkflowOutline | None, values: Mapping[str, JsonValue]) -> None:
    """Each text value bound for a built-in tool's input that has its own reader, read by it;
    the reader's refusal stops the start."""
    for destination, value in values.items():
        key, _, name = destination.rpartition(DESTINATION_SEPARATOR)
        step = None if outline is None else outline.step(key)
        if step is None or step.builtin_tool is None or not isinstance(value, str):
            continue
        reader = BUILTIN_START_READERS.get((step.builtin_tool, name))
        if reader is not None:
            reader(value)
