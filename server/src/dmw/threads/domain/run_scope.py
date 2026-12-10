"""Which Runs one reader reads (See others' Runs, built provisionally, awaiting acceptance).

Someone module A lets see others' Runs in a project reads every Run there. Anyone else reads
only the Runs they take part in: they started it, host it, or wrote an entry in it.
`RunVisibility` decides it; every list, search and feed of Runs reads through a `RunScope`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dmw.kernel.ids import ProjectId, ThreadId


@dataclass(frozen=True, slots=True)
class RunScope:
    """The Runs one reader reads among some projects."""

    whole_projects: frozenset[ProjectId]
    """Projects whose every Run the reader reads."""
    own_runs: frozenset[ThreadId]
    """In the other projects, the Runs the reader takes part in."""

    @classmethod
    def whole(cls, project_ids: Iterable[ProjectId]) -> RunScope:
        return cls(frozenset(project_ids), frozenset())

    def covers(self, project_id: ProjectId, thread_id: ThreadId) -> bool:
        return project_id in self.whole_projects or thread_id in self.own_runs
