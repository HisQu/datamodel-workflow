"""Whether a person may make a fork, and whose need its refusal is (T-10, F17): one rule for the
fork the viewer is offered at the latest entry, the fork preview and the fork itself, so that
none of them says something another doesn't do. Pure: each caller gives module A's answers in
the shape it holds them."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class PermissionSource(StrEnum):
    """Whose need a lacking permission is, so a screen says why it is asked for."""

    ACTION = "action"
    """The action's own right in the project: COMMENT, PROPOSE_CHANGE or the erasure's."""
    PROCESS_SCHEMA = "process_schema"
    """What the Run's process schema needs (`WorkflowOutline.needs`) of whoever answers or
    hosts it."""


@dataclass(frozen=True, slots=True)
class SourcedRefusal[R]:
    """Module A's refusal, as its caller holds it, and whose need it is."""

    refusal: R
    source: PermissionSource


def fork_refusal[R](proposing: R | None, running: R | None) -> SourcedRefusal[R] | None:
    """`proposing`: module A's refusal of PROPOSE_CHANGE, the right to open a fork; `running`:
    its refusal of the first permission the fork's own plan's process schema needs
    (`WorkflowOutline.needs`), which is admitted as every start is (`RunAdmission`). None when
    neither is refused; otherwise the first, by its source."""
    if proposing is not None:
        return SourcedRefusal(proposing, PermissionSource.ACTION)
    if running is not None:
        return SourcedRefusal(running, PermissionSource.PROCESS_SCHEMA)
    return None
