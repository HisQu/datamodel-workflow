"""Project publication destinations; selecting one never selects a source snapshot."""

from datetime import datetime
from typing import Literal, Protocol, Self

from pydantic import Field, field_validator, model_validator

from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.context import StableId
from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.core.text_references import ReferenceId, TextSha256
from datamodel_workflow.datamodel.snapshots.models import Sha1

from .versions import validate_branch_slug


class BranchCommand(FrozenModel):
    branch_id: StableId = Field(max_length=200)
    name: str = Field(min_length=1, max_length=200)
    operation_id: ReferenceId = Field(max_length=200)

    @field_validator("branch_id")
    @classmethod
    def valid_branch(cls, value: str) -> str:
        return validate_branch_slug(value)

    @field_validator("name")
    @classmethod
    def meaningful_name(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("A branch name is required")
        return value


class CreateProjectBranch(BranchCommand):
    base_branch: StableId = Field(max_length=200)
    expected_base_head_sha: Sha1

    @model_validator(mode="after")
    def distinct_destination(self) -> Self:
        if self.branch_id == self.base_branch:
            raise ValueError("The destination must differ from its base branch")
        return self


class ImportProjectBranch(BranchCommand):
    expected_head_sha: Sha1


class BranchRegistration(FrozenModel):
    project_id: StableId
    repository: str
    branch_id: StableId
    name: str
    registered_head_sha: Sha1
    operation_id: ReferenceId
    actor_id: ReferenceId
    action: Literal["create", "import"]
    created_at: datetime


class BranchRelease(FrozenModel):
    version: str
    tag: str
    commit_sha: Sha1


class ProjectBranchView(FrozenModel):
    branch_id: StableId
    name: str
    status: Literal["active"] = "active"
    head_sha: Sha1 | None
    registered_head_sha: Sha1
    latest_release: BranchRelease | None = None


class BranchReservation(FrozenModel):
    registration: BranchRegistration
    request_sha256: TextSha256
    status: Literal["pending", "active"]
    latest_release: BranchRelease | None = None


def branch_request_sha256(
    project_id: str,
    repository: str,
    actor_id: str,
    command: CreateProjectBranch | ImportProjectBranch,
) -> str:
    return json_sha256(
        {
            "project_id": project_id,
            "repository": repository,
            "actor_id": actor_id,
            "action": "create"
            if isinstance(command, CreateProjectBranch)
            else "import",
            "command": command.model_dump(mode="json"),
        }
    )


class BranchGit(Protocol):
    def branch_head(self, repository: str, branch: str) -> str | None: ...
    def create_branch(self, repository: str, branch: str, commit: str) -> None: ...


class ProjectBranchRegistry(Protocol):
    async def operation(
        self, project_id: str, operation_id: str
    ) -> BranchReservation | None: ...
    async def get(
        self, project_id: str, repository: str, branch_id: str
    ) -> BranchReservation | None: ...
    async def list(
        self, project_id: str, repository: str, after: str, limit: int
    ) -> tuple[BranchReservation, ...]: ...
    async def reserve(self, value: BranchReservation) -> BranchReservation: ...
    async def activate(self, value: BranchReservation) -> None: ...
