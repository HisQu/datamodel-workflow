"""Accepted document layers come from receipts, never from a passing draft."""

from pydantic import Field

from datamodel_workflow.core.artifacts import ArtifactRef, SavedArtifactOrigin
from datamodel_workflow.core.errors import IntegrityViolation
from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.core.text_references import DocumentRef, TextSha256
from datamodel_workflow.corpus.documents import DocumentSource
from datamodel_workflow.steps.kinds.human import AcceptedRecord
from datamodel_workflow.steps.models import StepResult


class AcceptanceAuthority(FrozenModel):
    project_id: str
    owner_id: str
    branch: str
    result_type: str
    snapshot_sha256: TextSha256
    thread_id: str
    run_id: str
    revision: int = Field(ge=1)
    documents: tuple[DocumentRef, ...]
    reference: ArtifactRef
    receipt: AcceptedRecord
    payload_sha256: TextSha256


def require_acceptance(
    accepted: AcceptanceAuthority, journal: AcceptanceAuthority, result: StepResult
) -> None:
    if (
        accepted != journal
        or accepted.receipt.target != accepted.reference
        or accepted.receipt.actor_id != accepted.owner_id
        or accepted.result_type != accepted.reference.kind
        or not accepted.documents
        or any(
            document.project_id != accepted.project_id
            for document in accepted.documents
        )
        or result.reference != accepted.reference
        or not result.report.valid
    ):
        raise IntegrityViolation("Accepted result differs from its immutable receipt")


class AcceptedProvenance(FrozenModel):
    producer: SavedArtifactOrigin | None
    acceptance_thread_id: str
    acceptance_run_id: str
    lineage_path: str | None


class AcceptedDocumentResult(FrozenModel):
    result_type: str
    result: StepResult
    documents: tuple[DocumentRef, ...]
    snapshot_sha256: TextSha256
    branch: str
    accepted_revision: int
    receipt: AcceptedRecord
    current_acceptance: bool
    matches_selected_revision: bool
    provenance: AcceptedProvenance


class DocumentResults(FrozenModel):
    document_key: str
    selected: DocumentRef
    items: tuple[AcceptedDocumentResult, ...]
    next_after: str | None


class DocumentView(FrozenModel):
    source: DocumentSource
    results: DocumentResults
