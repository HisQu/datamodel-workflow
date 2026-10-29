"""Module A's deleted projects, as module C's tests set them (F121)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from dmw.kernel.ids import ProjectId


@dataclass(slots=True)
class FakeRemovedProjects:
    """No project is deleted until a test deletes one."""

    removed: set[ProjectId] = field(default_factory=set)

    async def is_removed(self, project_id: ProjectId) -> bool:
        return project_id in self.removed
