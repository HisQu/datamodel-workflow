"""Explicit accepted selection and deterministic export identities."""

from dataclasses import dataclass
from typing import Literal

from pydantic import Field, model_validator

from ..extraction.release import AcceptedExtractionRef
from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.text_references import ReferenceId, TextSha256


class ExportCommand(ThreadScope):
    operation_id: ReferenceId
    selection: AcceptedExtractionRef
    destination_id: ReferenceId
    mode: Literal["immutable_graphs", "live_promotion"] = "immutable_graphs"
    expected_target_revision: ReferenceId | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @model_validator(mode="after")
    def same_project(self) -> "ExportCommand":
        if self.project_id != self.selection.project_id:
            raise ValueError("accepted export belongs to another project")
        return self


class GraphDescriptor(FrozenModel):
    role: str
    graph_iri: str
    path: str
    sha256: TextSha256
    source_sha256: TextSha256
    triples: int = Field(strict=True, ge=0)


@dataclass(frozen=True)
class ExportGraph:
    descriptor: GraphDescriptor
    content: bytes
    nquads: bytes


@dataclass(frozen=True)
class ExportPackage:
    graphs: tuple[ExportGraph, ...]
    manifest: bytes
    manifest_sha256: str
    nquads: bytes
    nquads_sha256: str


class PromotionIdentity(FrozenModel):
    operation_id: ReferenceId
    project_id: ReferenceId
    owner_id: ReferenceId
    expected_revision: ReferenceId
    accepted_manifest_sha256: TextSha256
    destination_sha256: TextSha256
    store_build_id: ReferenceId


class PromotionReceipt(FrozenModel):
    identity: PromotionIdentity
    request_sha256: TextSha256
    target_manifest_sha256: TextSha256
    dataset_sha256: TextSha256
    check_sha256: TextSha256
    export_manifest_sha256: TextSha256
    promoted_revision: ReferenceId
    complete: bool


class ExportProgress(FrozenModel):
    operation_id: ReferenceId
    destination_id: ReferenceId
    manifest_sha256: TextSha256
    destination_sha256: TextSha256
    state: Literal["pending", "complete"]
    completed_graphs: tuple[str, ...]
    graph_count: int = Field(strict=True, ge=1)
    cq_results: tuple[dict[str, object], ...] = ()
    promotion: PromotionReceipt | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
