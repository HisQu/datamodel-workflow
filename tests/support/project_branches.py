"""Offline branch registry fixture using the production Git and project contracts."""

import asyncio

from datamodel_workflow.core.errors import StateConflict


class Registry:
    def __init__(self):
        self.rows = {}
        self.lock = asyncio.Lock()
        self.activation_failure = None

    async def operation(self, project_id, operation_id):
        return next(
            (
                row
                for row in self.rows.values()
                if row.registration.project_id == project_id
                and row.registration.operation_id == operation_id
            ),
            None,
        )

    async def get(self, project_id, repository, branch_id):
        value = self.rows.get((project_id, branch_id))
        return (
            value
            if value
            and value.status == "active"
            and value.registration.repository == repository
            else None
        )

    async def list(self, project_id, repository, after, limit):
        return tuple(
            row
            for (_project, branch), row in sorted(self.rows.items())
            if _project == project_id
            and row.registration.repository == repository
            and row.status == "active"
            and branch > after
        )[:limit]

    async def reserve(self, value):
        async with self.lock:
            prior = await self.operation(
                value.registration.project_id, value.registration.operation_id
            )
            if prior:
                if prior.request_sha256 != value.request_sha256:
                    raise StateConflict(
                        "Changed", code="project.branch.operation_conflict"
                    )
                return prior
            key = (value.registration.project_id, value.registration.branch_id)
            if key in self.rows:
                raise StateConflict(
                    "Reserved", code="project.branch.operation_conflict"
                )
            self.rows[key] = value
            return value

    async def activate(self, value):
        if self.activation_failure:
            raise self.activation_failure
        self.rows[(value.registration.project_id, value.registration.branch_id)] = (
            value.model_copy(update={"status": "active"})
        )
