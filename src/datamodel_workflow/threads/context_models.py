"""Typed carried interpretation and immutable CQ source snapshots."""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.datamodel.design.proposals import (
    AssertionEvidence,
    ProposedQuestion,
)
from datamodel_workflow.core.text_references import DocumentRef, ReferenceId, TextSha256
from datamodel_workflow.datamodel.validation.models import CheckStatus
from .models import ModellingDraftRef


class CarriedMessage(FrozenModel):
    thread_id: ReferenceId
    item_id: ReferenceId
    text: str


class CarriedLineage(FrozenModel):
    thread_id: ReferenceId
    item_id: ReferenceId


class CarriedQuestion(FrozenModel):
    question: ProposedQuestion
    status: Literal["linked_unassessed", "unlinked_unassessed"]


class ObservedCheck(FrozenModel):
    status: CheckStatus


class ObservedShapeCheck(ObservedCheck):
    detail: str


class ObservedCQCheck(FrozenModel):
    cq_id: str
    execution: ObservedCheck
    comparison: ObservedCheck


class ObservedChecker(FrozenModel):
    shacl: ObservedShapeCheck
    cqs: tuple[ObservedCQCheck, ...]


class ObservedExtractionReport(FrozenModel):
    valid: bool
    issue_counts: dict[str, int]
    issue_details: Literal["saved extraction draft item"]
    checker_report_sha256: TextSha256 | None
    checker: ObservedChecker | None
    unassessed_cqs: tuple[str, ...]


class ExtractionExceptionContext(FrozenModel):
    source_thread_id: ReferenceId
    source_revision: int = Field(ge=1)
    attempt_id: ReferenceId
    draft_item_id: ReferenceId
    draft_revision: int = Field(ge=1)
    evidence_index: int = Field(ge=0)
    reason: str
    source: DocumentRef
    candidate_sha256: TextSha256
    run_input_sha256: TextSha256
    model_draft: ModellingDraftRef | None
    authority: Literal["draft"]
    release_authorized: Literal[False]
    evidence: AssertionEvidence
    observed_report: ObservedExtractionReport
