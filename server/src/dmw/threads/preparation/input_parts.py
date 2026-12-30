"""Which part of an earlier step each input of a finished tool step was read from (reviews.md R-8).
Its request records the entry alone, and a person's answer holds a comment and a choice, so the
part is the one the runner's own reading gives at that point of the path. Pure."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.threads.preparation.tool_values import slots_read
from dmw.threads.preparation.turn_inputs import wired_or_carried

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.content.public.process import StepDefinition
    from dmw.threads.domain.path_types import PathView, WorkflowOutline


def parts_read(
    entries: Mapping[str, int],
    definition: StepDefinition,
    *,
    step_key: str | None,
    view: PathView,
    outline: WorkflowOutline | None,
) -> Mapping[str, str]:
    """Per tool input of `entries`, the part of its entry the runner read, on the path as it was
    before the request; an input the runner would have read elsewhere is left out."""
    step = None if outline is None or step_key is None else outline.step(step_key)
    slots = slots_read(definition)
    found = {name: wired_or_carried(view, step, slots[name]) for name in entries if name in slots}
    return {
        name: read[1]
        for name, read in found.items()
        if read is not None and read[0].entry == entries[name]
    }
