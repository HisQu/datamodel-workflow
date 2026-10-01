"""Immutable operation references; no storage, provider or environment access."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from datamodel_workflow.core.text_references import DocumentRef, ReferenceId, TextSha256

RefType = Literal["branch", "tag", "commit"]


StableId = Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9_-]*$")]


def _relative_source_path(value: str) -> str:
    if (
        not value
        or value != value.strip()
        or "\\" in value
        or ":" in value
        or any(part in {"", ".", ".."} for part in value.split("/"))
    ):
        raise ValueError("must be a nonempty repository-relative file path")
    return value


SourcePath = Annotated[str, AfterValidator(_relative_source_path)]


class ActorRef(BaseModel):
    """An identity supplied by authentication, never by the request body."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    user_id: ReferenceId
    permission_level: int = Field(default=0, ge=0, strict=True)


class DatamodelSelector(BaseModel):
    """A requested source ref. It makes no claim about resolved import content."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: Literal["selector"] = "selector"
    ref_type: RefType
    ref_name: ReferenceId
    base_ref_name: ReferenceId | None = None


class DatamodelSnapshotRef(BaseModel):
    """Reference emitted by a resolved closure, rather than an individual file read."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: Literal["snapshot"] = "snapshot"
    commit_sha: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{40}$")]
    closure_sha256: TextSha256


class RunContext(BaseModel):
    """The explicit scope of one operation, without thread lifecycle state."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    project_id: ReferenceId
    actor: ActorRef
    configuration_sha256: TextSha256
    operation: ReferenceId
    datamodel: Annotated[
        DatamodelSelector | DatamodelSnapshotRef, Field(discriminator="kind")
    ]
    document: DocumentRef | None = None

    @model_validator(mode="after")
    def document_belongs_to_project(self) -> RunContext:
        if self.document is not None and self.document.project_id != self.project_id:
            raise ValueError("document.project_id must match the operation project_id")
        return self

    def reference_key(self) -> str:
        """Canonical scoped key input; callers must add their own computation inputs."""
        return self.model_dump_json()
