"""The lifecycle of a process item (process-governance.md PG-6): an explicit state machine,
stored in the item like `owl:deprecated` is stored in an ontology.

    draft → active → deprecated → retired, and back through reinstate
    any of them → withdrawn → deprecated (reinstate)

An item without a `lifecycle` field is `active`, so files written before it keep their
bytes. A transition is an edit in a change set, reviewed by the item's curators; the
commit checks it against the previous version (`lifecycle_transition_problem`). Whether a
deprecated item names its reason and replacement is a process shape (PS-8), not a format
rule: the format holds what the team wrote, the shapes say what the team wants.

What the states mean for runs (Q-99, decided (c) by Johannes, 2026-10-20: "We need to only
sort for bad apples"): draft, active and deprecated items start new work; deprecated ones
get no new pins (PS-7). **Retiring** is housekeeping (obsolete, merged into another item):
no new Thread or batch starts with a retired item, but work already running finishes on
its pinned versions and its results stay valid. **Withdrawing** marks a bad apple (wrong or
unsafe): reachable from every state in one change set, with a reason; it also stops
running Threads and batch items before their next turn, and its results are listed for
re-review (PCQ-9). Nothing is ever deleted.
"""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING, Annotated, Final, Literal

from pydantic import Field, StringConstraints, field_validator

from dmw.content.process.definition_values import DefinitionModel, ItemIdText, is_unset
from dmw.kernel.state_machine import StateMachine, Transition

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

MAXIMUM_REASON_CHARACTERS: Final = 1000
NO_REPLACEMENT: Final = "none"
"""`replaced_by` when the curators say explicitly that nothing replaces the item."""


class LifecycleState(StrEnum):
    DRAFT = "draft"
    """Merged, not for general use: hidden from pickers; only drafts may pin it."""
    ACTIVE = "active"
    DEPRECATED = "deprecated"
    """Still runs, with a warning; gets no new pins."""
    RETIRED = "retired"
    """Housekeeping: starts no new work; work already running finishes. Nothing is
    deleted; old Threads stay readable."""
    WITHDRAWN = "withdrawn"
    """A bad apple: never runs again, not even in running work; its results are listed
    for re-review. Needs a reason."""

    @property
    def starts_new_work(self) -> bool:
        """A new Thread or batch may start with it."""
        return self not in {LifecycleState.RETIRED, LifecycleState.WITHDRAWN}

    @property
    def keeps_running(self) -> bool:
        """Work already running that pins it may take its next turn."""
        return self is not LifecycleState.WITHDRAWN

    @property
    def ended(self) -> bool:
        """Mirrored as `owl:deprecated true` in the process graph."""
        return self in {LifecycleState.DEPRECATED, LifecycleState.RETIRED, LifecycleState.WITHDRAWN}


class LifecycleEvent(StrEnum):
    ACTIVATE = "activate"
    DEPRECATE = "deprecate"
    REINSTATE = "reinstate"
    RETIRE = "retire"
    ABANDON = "abandon"
    WITHDRAW = "withdraw"


LIFECYCLE_STATE_MACHINE: Final = StateMachine(
    name="item_lifecycle",
    transitions=[
        Transition(LifecycleState.DRAFT, LifecycleEvent.ACTIVATE, LifecycleState.ACTIVE),
        Transition(LifecycleState.DRAFT, LifecycleEvent.ABANDON, LifecycleState.RETIRED),
        Transition(LifecycleState.ACTIVE, LifecycleEvent.DEPRECATE, LifecycleState.DEPRECATED),
        Transition(LifecycleState.DEPRECATED, LifecycleEvent.REINSTATE, LifecycleState.ACTIVE),
        Transition(LifecycleState.DEPRECATED, LifecycleEvent.RETIRE, LifecycleState.RETIRED),
        Transition(LifecycleState.RETIRED, LifecycleEvent.REINSTATE, LifecycleState.DEPRECATED),
        *(
            Transition(source, LifecycleEvent.WITHDRAW, LifecycleState.WITHDRAWN)
            for source in (
                LifecycleState.DRAFT,
                LifecycleState.ACTIVE,
                LifecycleState.DEPRECATED,
                LifecycleState.RETIRED,
            )
        ),
        Transition(LifecycleState.WITHDRAWN, LifecycleEvent.REINSTATE, LifecycleState.DEPRECATED),
    ],
)

LifecycleReason = Annotated[
    str,
    StringConstraints(min_length=1, max_length=MAXIMUM_REASON_CHARACTERS, pattern=r"^[^\r\n]+$"),
]
"""One line, so it fits in a header line of every format."""
_COMMENT_END: Final = "-->"
LIFECYCLE_FIELD: Final = "lifecycle"
STATE_HEADER_KEY: Final = "lifecycle"
REASON_HEADER_KEY: Final = "lifecycle_reason"
REPLACED_BY_HEADER_KEY: Final = "replaced_by"
LIFECYCLE_HEADER_KEYS: Final = (STATE_HEADER_KEY, REASON_HEADER_KEY, REPLACED_BY_HEADER_KEY)
"""The header lines of Markdown items (prompts, skills, text artifacts), in this order."""


class ItemLifecycle(DefinitionModel):
    """`{"state": "deprecated", "reason": "…", "replaced_by": "<item id>" | "none"}`."""

    state: LifecycleState
    reason: Annotated[LifecycleReason | None, Field(exclude_if=is_unset)] = None
    replaced_by: Annotated[ItemIdText | Literal["none"] | None, Field(exclude_if=is_unset)] = None
    """The item that replaces this one, `"none"`, or unset (PS-8 asks for one of the two)."""

    @field_validator("reason", mode="after")
    @classmethod
    def _reason_fits_in_a_comment(cls, reason: str | None) -> str | None:
        if reason is not None and _COMMENT_END in reason:
            message = f"a lifecycle reason may not contain '{_COMMENT_END}'"
            raise ValueError(message)
        return reason

    def header_lines(self) -> tuple[tuple[str, str], ...]:
        """`(key, value)` header lines of a Markdown item, in `LIFECYCLE_HEADER_KEYS` order."""
        lines = [(STATE_HEADER_KEY, self.state.value)]
        if self.reason is not None:
            lines.append((REASON_HEADER_KEY, self.reason))
        if self.replaced_by is not None:
            lines.append((REPLACED_BY_HEADER_KEY, self.replaced_by))
        return tuple(lines)


OptionalLifecycle = Annotated[ItemLifecycle | None, Field(exclude_if=is_unset)]
"""An item's `lifecycle` field: `None` (left out of the file) is active."""

ACTIVE: Final = ItemLifecycle(state=LifecycleState.ACTIVE)
"""What an item without a `lifecycle` field is."""


def lifecycle_of(lifecycle: ItemLifecycle | None) -> ItemLifecycle:
    return lifecycle if lifecycle is not None else ACTIVE


def lifecycle_from_header(fields: Mapping[str, str]) -> dict[str, JsonValue] | None:
    """The `lifecycle` field from a Markdown item's header lines, for model validation;
    `None` if the header has none (the item is active). A reason or replacement without a
    state is left for validation to refuse."""
    values: dict[str, JsonValue] = {
        field: fields[key]
        for key, field in (
            (STATE_HEADER_KEY, "state"),
            (REASON_HEADER_KEY, "reason"),
            (REPLACED_BY_HEADER_KEY, "replaced_by"),
        )
        if key in fields
    }
    return values or None


def lifecycle_transition_problem(
    previous: ItemLifecycle | None, current: ItemLifecycle | None
) -> str | None:
    """Why the edit from `previous` to `current` is no lifecycle transition, or `None`.
    `previous` is `None` for a new item, which may start as draft or active only."""
    if previous is None:
        state = lifecycle_of(current).state
        if state in {LifecycleState.DRAFT, LifecycleState.ACTIVE}:
            return None
        return f"A new item starts as draft or active, not {state}."
    reached = lifecycle_of(current)
    if reached.state is LifecycleState.WITHDRAWN and reached.reason is None:
        return "A withdrawn item says why it was withdrawn (lifecycle.reason)."
    source, target = previous.state, reached.state
    reachable = sorted(
        LIFECYCLE_STATE_MACHINE.apply(source, event)
        for event in LIFECYCLE_STATE_MACHINE.allowed_events(source)
    )
    if target == source or target in reachable:
        return None
    return (
        f"An item cannot go from {source} to {target}; from {source} it can go to "
        f"{', '.join(reachable)}."
    )
