"""Where a step input's value comes from (ADR-0032 D4): its sources, the ones that give a
value which must fit the input's types, and which default applies without a run value.
`fitting.py` and `input_sources.py` apply them. Pure.
"""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from pydantic import JsonValue


class ValueSource(StrEnum):
    RUN_VALUE = "run_value"
    WIRED_OUTPUT = "wired_output"
    """The output of the earlier step the input is wired to."""
    CARRIED_OUTPUT = "carried_output"
    """An output a step of an earlier Workflow of the Thread made, carried into this one when
    the Thread switched to it (F126)."""
    CONTEXT = "context"
    WORKFLOW_DEFAULT = "workflow_default"
    STEP_DEFAULT = "step_default"
    PROJECT_ITEM = "project_item"
    """The item the step's prompt reads by itself: by the project's role, or the item it names;
    the step's default for a part read from the project (Q1 option A, `item_reads.py`)."""
    WIRED_PENDING = "wired_pending"
    """The earlier step the input is wired to has not run: it fills the input when it does
    (Johannes, 27 Oct, point 8)."""
    MISSING = "missing"


GIVEN_SOURCES: Final = frozenset(
    {ValueSource.RUN_VALUE, ValueSource.WORKFLOW_DEFAULT, ValueSource.STEP_DEFAULT}
)
"""The sources that give a value, which must fit the input's types."""


def default_of(
    workflow_default: JsonValue, step_default: JsonValue
) -> tuple[ValueSource, JsonValue]:
    """The default that applies without a run value: the Workflow's, else the step's."""
    if workflow_default is not None:
        return ValueSource.WORKFLOW_DEFAULT, workflow_default
    if step_default is not None:
        return ValueSource.STEP_DEFAULT, step_default
    return ValueSource.MISSING, None
