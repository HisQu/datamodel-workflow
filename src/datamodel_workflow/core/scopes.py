"""Exact thread and accepted-result scopes without lifecycle or storage."""

from __future__ import annotations

from pydantic import model_validator

from .models import FrozenModel
from .text_references import DocumentRef, ReferenceId, TextSha256


class ThreadScope(FrozenModel):
    project_id: ReferenceId
    owner_id: ReferenceId


class AcceptedScope(FrozenModel):
    project_id: ReferenceId
    branch: ReferenceId
    task: ReferenceId
    snapshot_sha256: TextSha256
    document: DocumentRef

    @model_validator(mode="after")
    def project_matches_document(self) -> AcceptedScope:
        if self.document.project_id != self.project_id:
            raise ValueError("accepted scope document belongs to another project")
        return self
