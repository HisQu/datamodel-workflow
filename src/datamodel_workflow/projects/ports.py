"""Persistence contracts for a versioned project aggregate."""

from typing import Protocol
from .config import ProjectConfig
from .administration import ProjectActor, ProjectRevision


class ProjectStore(Protocol):
    async def current(self, project_id: str) -> ProjectRevision | None: ...
    async def operation(
        self, project_id: str, operation_id: str
    ) -> ProjectRevision | None: ...
    async def save(self, revision: ProjectRevision, expected_revision: int) -> None: ...
    async def history(
        self, project_id: str, after: int, limit: int
    ) -> tuple[ProjectRevision, ...]: ...


class ProjectAccounts(Protocol):
    async def actor(self, user_id: str) -> ProjectActor: ...
    async def seed(
        self, installed: ProjectConfig, limit: int
    ) -> tuple[dict[str, object], ...]: ...
    async def candidates(
        self, after: str, limit: int, query: str
    ) -> tuple[dict[str, object], ...]: ...
