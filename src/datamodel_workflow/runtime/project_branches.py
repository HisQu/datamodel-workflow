"""Scoped project branch registration using the configured publication Git port."""

import asyncio
import json
from datetime import UTC, datetime
from typing import Any

from pymongo.errors import DuplicateKeyError

from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
    StateConflict,
    stored_data_errors,
)
from datamodel_workflow.datamodel.sources.branches import (
    BranchGit,
    BranchRegistration,
    BranchReservation,
    CreateProjectBranch,
    ImportProjectBranch,
    ProjectBranchRegistry,
    ProjectBranchView,
    branch_request_sha256,
)
from datamodel_workflow.datamodel.sources.versions import validate_branch_slug
from datamodel_workflow.projects.permissions import Permission
from datamodel_workflow.projects.service import ProjectService
from .project_settings import build_project_service
from .settings.application import ApplicationSettings
from .settings.deployment import load_database_settings


def decode_branch(row: dict[str, Any] | None) -> BranchReservation | None:
    if row is None:
        return None
    with stored_data_errors():
        value = BranchReservation.model_validate_json(
            json.dumps(
                {
                    "registration": row["registration"],
                    "request_sha256": row["request_sha256"],
                    "status": row["status"],
                    "latest_release": row.get("latest_release"),
                }
            )
        )
        receipt = value.registration
        if (
            receipt.project_id,
            receipt.repository,
            receipt.branch_id,
            receipt.operation_id,
        ) != (
            row["project_id"],
            row["repository"],
            row["branch_slug"],
            row["operation_id"],
        ):
            raise IntegrityViolation(
                "Branch registry identity differs from its receipt"
            )
        return value


class MongoProjectBranchRegistry:
    def __init__(self, database: Any, *, collection: str) -> None:
        self.collection = database[collection]

    async def ensure_indexes(self) -> None:
        await self.collection.create_index(
            [("project_id", 1), ("branch_slug", 1)], unique=True
        )
        await self.collection.create_index(
            [("project_id", 1), ("operation_id", 1)], unique=True
        )

    async def operation(
        self, project_id: str, operation_id: str
    ) -> BranchReservation | None:
        return decode_branch(
            await self.collection.find_one(
                {"project_id": project_id, "operation_id": operation_id}
            )
        )

    async def get(
        self, project_id: str, repository: str, branch_id: str
    ) -> BranchReservation | None:
        return decode_branch(
            await self.collection.find_one(
                {
                    "project_id": project_id,
                    "repository": repository,
                    "branch_slug": branch_id,
                    "status": "active",
                }
            )
        )

    async def list(
        self, project_id: str, repository: str, after: str, limit: int
    ) -> tuple[BranchReservation, ...]:
        rows = await (
            self.collection.find(
                {
                    "project_id": project_id,
                    "repository": repository,
                    "status": "active",
                    "branch_slug": {"$gt": after},
                }
            )
            .sort("branch_slug", 1)
            .limit(limit)
            .to_list(length=limit)
        )
        return tuple(value for row in rows if (value := decode_branch(row)) is not None)

    async def reserve(self, value: BranchReservation) -> BranchReservation:
        await self.ensure_indexes()
        receipt = value.registration
        collided = False
        try:
            await self.collection.insert_one(
                {
                    "project_id": receipt.project_id,
                    "repository": receipt.repository,
                    "branch_slug": receipt.branch_id,
                    "operation_id": receipt.operation_id,
                    "registration": receipt.model_dump(mode="json"),
                    "request_sha256": value.request_sha256,
                    "status": "pending",
                    "latest_version": None,
                    "latest_release": None,
                }
            )
        except DuplicateKeyError:
            collided = True
        stored = await self.operation(receipt.project_id, receipt.operation_id)
        if stored is None and not collided:
            raise IntegrityViolation(
                "New branch reservation is absent from its registry"
            )
        if stored is None or stored.request_sha256 != value.request_sha256:
            raise StateConflict(
                "Branch or operation already belongs to another request",
                code="project.branch.operation_conflict",
            )
        return stored

    async def activate(self, value: BranchReservation) -> None:
        receipt = value.registration
        changed = await self.collection.update_one(
            {
                "project_id": receipt.project_id,
                "operation_id": receipt.operation_id,
                "request_sha256": value.request_sha256,
                "status": {"$in": ["pending", "active"]},
            },
            {"$set": {"status": "active"}},
        )
        if not changed.matched_count:
            raise IntegrityViolation("Branch reservation changed before registration")


class ProjectBranches:
    def __init__(
        self,
        registry: ProjectBranchRegistry,
        projects: ProjectService,
        *,
        repository: str | None,
        git: BranchGit | None,
    ) -> None:
        self.registry, self.projects, self.repository, self.git = (
            registry,
            projects,
            repository,
            git,
        )

    def configured_repository(self) -> str:
        if self.repository is None or self.git is None:
            raise InvalidRequest(
                "Project branch registration requires a configured publication repository",
                code="project.branch.repository_unavailable",
            )
        return self.repository

    async def check(self, project_id: str, branch_id: str) -> BranchRegistration:
        """Internal scoped check; caller already holds its own operation permission."""
        self.projects.check_project(project_id)
        validate_branch_slug(branch_id)
        value = await self.registry.get(
            project_id, self.configured_repository(), branch_id
        )
        if value is None:
            raise ResourceNotFound("Project branch is not registered")
        return value.registration

    async def list(
        self, project_id: str, actor_id: str, *, after: str = "", limit: int = 50
    ) -> tuple[ProjectBranchView, ...]:
        await self.projects.read(project_id, actor_id, Permission.CORPUS_READ)
        repository = self.configured_repository()
        if not 1 <= limit <= 100:
            raise InvalidRequest(
                "Invalid branch page limit", code="project.branch.limit"
            )
        values = await self.registry.list(project_id, repository, after, limit)
        assert self.git is not None
        views = []
        for value in values:
            views.append(
                ProjectBranchView(
                    branch_id=value.registration.branch_id,
                    name=value.registration.name,
                    head_sha=await asyncio.to_thread(
                        self.git.branch_head, repository, value.registration.branch_id
                    ),
                    registered_head_sha=value.registration.registered_head_sha,
                    latest_release=value.latest_release,
                )
            )
        return tuple(views)

    async def register(
        self,
        project_id: str,
        actor_id: str,
        command: CreateProjectBranch | ImportProjectBranch,
    ) -> BranchRegistration:
        await self.projects.read(project_id, actor_id, Permission.ONTOLOGY_PUBLISH)
        repository = self.configured_repository()
        assert self.git is not None
        digest = branch_request_sha256(project_id, repository, actor_id, command)
        value = await self.registry.operation(project_id, command.operation_id)
        if value is not None and value.request_sha256 != digest:
            raise StateConflict(
                "Operation ID already identifies another branch request",
                code="project.branch.operation_conflict",
            )
        if value is not None and value.status == "active":
            return value.registration
        head = (
            command.expected_base_head_sha
            if isinstance(command, CreateProjectBranch)
            else command.expected_head_sha
        )
        if value is None:
            if isinstance(command, CreateProjectBranch):
                await self.check(project_id, command.base_branch)
                await self._require_head(command.base_branch, head)
                existing = await asyncio.to_thread(
                    self.git.branch_head, repository, command.branch_id
                )
                if existing is not None:
                    raise StateConflict(
                        "Git branch already exists; register it explicitly instead",
                        code="project.branch.already_exists",
                    )
            else:
                await self._require_head(command.branch_id, head)
            value = await self.registry.reserve(
                BranchReservation(
                    registration=BranchRegistration(
                        project_id=project_id,
                        repository=repository,
                        branch_id=command.branch_id,
                        name=command.name,
                        registered_head_sha=head,
                        operation_id=command.operation_id,
                        actor_id=actor_id,
                        action="create"
                        if isinstance(command, CreateProjectBranch)
                        else "import",
                        created_at=datetime.now(UTC),
                    ),
                    request_sha256=digest,
                    status="pending",
                )
            )
            if value.status == "active":
                return value.registration
        # Recheck current grants immediately before any Git effect or activation.
        await self.projects.read(project_id, actor_id, Permission.ONTOLOGY_PUBLISH)
        if isinstance(command, CreateProjectBranch):
            current = await asyncio.to_thread(
                self.git.branch_head, repository, command.branch_id
            )
            if current is None:
                await self._require_head(command.base_branch, head)
                try:
                    await asyncio.to_thread(
                        self.git.create_branch, repository, command.branch_id, head
                    )
                except StateConflict:
                    # Concurrent retry of the same durable reservation may win.
                    await self._require_head(command.branch_id, head)
            await self._require_head(command.branch_id, head)
        else:
            await self._require_head(command.branch_id, head)
        await self.registry.activate(value)
        return value.registration

    async def _require_head(self, branch: str, expected: str) -> None:
        assert self.git is not None
        current = await asyncio.to_thread(
            self.git.branch_head, self.configured_repository(), branch
        )
        if current is None:
            raise ResourceNotFound("Configured repository branch was not found")
        if current != expected:
            raise StateConflict(
                "Git branch head changed; refresh the selected head",
                code="project.branch.head_conflict",
            )


def build_project_branches(
    settings: ApplicationSettings, database: Any
) -> ProjectBranches:
    """The app and runner share the same installed repository and scoped registry."""
    from .github_publisher import get_git_publisher

    repository = settings.current().workflow.publication_repository
    return ProjectBranches(
        MongoProjectBranchRegistry(
            database, collection=load_database_settings().project_branches_collection
        ),
        build_project_service(settings, database),
        repository=repository,
        git=get_git_publisher(repository) if repository is not None else None,
    )
