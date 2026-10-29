"""A project's lifecycle (F121): deleting moves it aside, where an administrator can restore
it; only a purge, once its restore period is over, erases it for good. This is the practice
of GitHub's deleted repositories and GitLab's delayed project deletion, for a database that
is never reset (orchestrator's design, 29 Oct, built provisionally).

A deleted project leaves every list and grants nobody anything; its data stays as it was.
A purge first marks the project `purging`, so a restore can no longer race it, then each
module erases what it holds; a purge cut off in between is run again from `purging`.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.kernel.state_machine import StateMachine, Transition

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.kernel.ids import UserId


class ProjectState(StrEnum):
    ACTIVE = "active"
    DELETED = "deleted"
    """Out of every list and closed to everyone; an administrator can restore it."""
    PURGING = "purging"
    """Its modules are erasing its data; it can't be restored any more."""
    PURGED = "purged"
    """Erased; the record stays, so its history says who deleted and purged it."""


class ProjectEvent(StrEnum):
    DELETE = "delete"
    RESTORE = "restore"
    START_PURGE = "start_purge"
    FINISH_PURGE = "finish_purge"


PROJECT_STATE_MACHINE: Final = StateMachine[ProjectState, ProjectEvent](
    name="project",
    transitions=[
        Transition(ProjectState.ACTIVE, ProjectEvent.DELETE, ProjectState.DELETED),
        Transition(ProjectState.DELETED, ProjectEvent.RESTORE, ProjectState.ACTIVE),
        Transition(ProjectState.DELETED, ProjectEvent.START_PURGE, ProjectState.PURGING),
        Transition(ProjectState.PURGING, ProjectEvent.FINISH_PURGE, ProjectState.PURGED),
    ],
)

REMOVED_PROJECT_STATES: Final = frozenset(
    {ProjectState.DELETED, ProjectState.PURGING, ProjectState.PURGED}
)
"""The states an administrator sees in the list of deleted projects."""


@dataclass(frozen=True, slots=True, kw_only=True)
class ProjectTransition:
    """One move of the project's lifecycle. The project's record keeps it in the same write
    as the move, so who did it and when outlive a history line that failed to write."""

    event: ProjectEvent
    actor: UserId
    at: datetime


@dataclass(frozen=True, slots=True, kw_only=True)
class ProjectDeletion:
    """Who deleted the project and when, from when it may be purged, and who purged it."""

    deleted_by: UserId
    deleted_at: datetime
    purgeable_from: datetime
    """The deletion time plus the installation's restore period then: changing the period
    later doesn't move a date already shown."""
    purged_by: UserId | None = None
    """Who started the purge, once someone did."""
    purged_at: datetime | None = None
    """When the purge finished."""

    def purge_due(self, now: datetime) -> bool:
        return now >= self.purgeable_from
