"""Where a step input's value comes from (ADR-0032 D4): its sources, the ones that give a
value which must fit the input's types, and which default applies without a run value.
`fitting.py` and `input_sources.py` apply them; and what a review passed over hands on.
Pure.
"""

from __future__ import annotations

from enum import StrEnum
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from dmw.content.process.step_responses import ReviewOutputResponse
from dmw.content.process.steps import HumanStepDefinition, OutputPartName

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping

    from pydantic import JsonValue

    from dmw.content.process.declarations.input_sources import Wire
    from dmw.content.process.flattening import FlatWorkflow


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
    (ADR-0047 D3, `handed_on`)."""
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
    step's own reading is `project_item`, one kind of default, never a given value. Read
    through a role the project leaves unbound, with no fixed default, it is `project_item`
    still, and `unbound_role` names that role: the step could not read it (T-3a)."""
    role = own_reading.get("role") if isinstance(own_reading, dict) else None
    if role is not None and (bound_roles is None or role in bound_roles):
        return ValueSource.PROJECT_ITEM, own_reading
    if workflow_default is not None:
        return ValueSource.WORKFLOW_DEFAULT, workflow_default
    return ValueSource.PROJECT_ITEM, own_reading


def unbound_role(
    source: ValueSource, value: JsonValue, bound_roles: frozenset[str] | None
) -> str | None:
    """The role a `project_item` value reads that the project leaves unbound (`bound_roles`,
    `None` while not read); `None` for anything else."""
    role = value.get("role") if isinstance(value, dict) else None
    if source is not ValueSource.PROJECT_ITEM or not isinstance(role, str) or bound_roles is None:
        return None
    return None if role in bound_roles else role


def handed_on(
    reviewed: Mapping[str, Wire], passed_over: Collection[str], produced: Collection[Wire]
) -> Mapping[Wire, Wire]:
    """What a review passed over delivers (ADR-0047 D3; #100 cut 1b, the orchestrator's
    decision of 19 Nov 18:19; built provisionally, awaiting acceptance): a review step in
    `passed_over` with no result of its own hands on, as its `result`, the part it reviewed;
    along a chain of such reviews, the first part not handed on. Each passed-over review's
    result wire → that part's wire. `reviewed`: each review step's reviewed wire, by key.
    Unreviewed, so acceptance still takes the review up, and a step it fills does not start
    by itself. A wire names an earlier step only, so a chain ends."""
    found: dict[Wire, Wire] = {}
    for key in passed_over:
        start: Wire = (key, OutputPartName.RESULT.value)
        wire = start
        while (
            wire not in produced
            and wire[0] in passed_over
            and wire[1] == OutputPartName.RESULT
            and (earlier := reviewed.get(wire[0])) is not None
        ):
            wire = earlier
        if wire != start:
            found[start] = wire
    return MappingProxyType(found)


def reviewed_wires(flat: FlatWorkflow) -> Mapping[str, Wire]:
    """Each review step's reviewed wire, by flat key: what it hands on when passed over."""
    return MappingProxyType(
        {
            step.key: wire
            for step in flat.steps
            if isinstance(step.definition, HumanStepDefinition)
            and isinstance(step.definition.response, ReviewOutputResponse)
            and (wire := step.input_bindings.get(step.definition.response.input)) is not None
        }
    )
