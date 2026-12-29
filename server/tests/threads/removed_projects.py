"""Module A's deleted projects (F121) and who may read a project, as module C's tests set
them."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Collection

    from dmw.kernel.ids import ProjectId, UserId


@dataclass(slots=True)
class FakeRemovedProjects:
    """No project is deleted until a test deletes one."""

    removed: set[ProjectId] = field(default_factory=set)

    async def is_removed(self, project_id: ProjectId) -> bool:
        return project_id in self.removed


@dataclass(slots=True)
class FakeProjectReaders:
    """Everyone reads every project until a test ends someone's access."""

    ended: set[UserId] = field(default_factory=set)

    async def may_read(self, project_id: ProjectId, user: UserId) -> bool:
        del project_id
        return user not in self.ended


async def every_project(project_ids: Collection[ProjectId]) -> Collection[ProjectId]:
    """Which of them someone may read who reads every project (`Offers.open_offers_to`)."""
    return project_ids
