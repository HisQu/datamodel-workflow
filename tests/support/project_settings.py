"""Shared offline project administration fixtures."""

import asyncio
from datamodel_workflow.core.errors import ResourceNotFound
from datamodel_workflow.projects.administration import ProjectActor, ProjectConflict
from datamodel_workflow.projects.config import ProjectConfig
from datamodel_workflow.projects.service import ProjectService, ProjectCommand


class Store:
    def __init__(self):
        self.rows = []
        self.lock = asyncio.Lock()

    async def current(self, project_id):
        return self.rows[-1] if self.rows else None

    async def operation(self, project_id, operation_id):
        return next(
            (row for row in self.rows if row.operation_id == operation_id), None
        )

    async def save(self, revision, expected_revision):
        async with self.lock:
            if len(self.rows) != expected_revision:
                raise ProjectConflict("Changed")
            self.rows.append(revision)

    async def history(self, project_id, after, limit):
        return tuple(row for row in self.rows if row.revision > after)[:limit]


class Accounts:
    def __init__(self):
        self.levels = {"root": 2, "alice": 1, "bob": 1, "inactive": 0}

    async def actor(self, user_id):
        if user_id not in self.levels:
            raise ResourceNotFound("Unknown account")
        return ProjectActor(user_id=user_id, permission_level=self.levels[user_id])

    async def seed(self, installed, limit):
        return tuple(
            {"id": user_id, "permission_level": level}
            for user_id, level in self.levels.items()
            if level >= 2 or installed.corpus_policy.allows_read(user_id)
        )[:limit]

    async def candidates(self, after, limit, query):
        return tuple(
            {"id": user_id, "username": user_id, "activated": level >= 1}
            for user_id, level in self.levels.items()
        )[:limit]


def service():
    installed = ProjectConfig()
    return ProjectService(Store(), Accounts(), lambda: installed)


def command(revision=0, operation="initialize"):
    return ProjectCommand(
        expected_revision=revision, operation_id=operation, reason="Reviewed change"
    )
