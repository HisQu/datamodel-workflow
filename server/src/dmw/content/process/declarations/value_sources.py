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
    HANDED_ON = "handed_on"
    """The part a review that was passed over reviewed, handed on as its result, unreviewed
    (ADR-0047 D3, `step_needs.handed_on`)."""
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


def item_read_default(
    workflow_default: JsonValue, own_reading: JsonValue, *, bound_roles: frozenset[str] | None
) -> tuple[ValueSource, JsonValue]:
    """The default of a part a step's prompt reads from one project item (Q1 option A), as
    Johannes ordered it (3 Nov, 09:40: "Defaults don't overrule project settings. Defaults can
    be that it is a project setting"). Read through a role (`own_reading` is `{"role": …}`),
    the project's setting comes first, and a fixed default (the Workflow's) applies only where
    the project assigns nothing to the role: not in `bound_roles`, which is `None` while not
    read and then counts every role as assigned.
    Otherwise D4's order: the Workflow's default, else the step's own reading. Either way the
    step's own reading is `project_item`, one kind of default, never a given value."""
    role = own_reading.get("role") if isinstance(own_reading, dict) else None
    if role is not None and (bound_roles is None or role in bound_roles):
        return ValueSource.PROJECT_ITEM, own_reading
    if workflow_default is not None:
        return ValueSource.WORKFLOW_DEFAULT, workflow_default
    return ValueSource.PROJECT_ITEM, own_reading
