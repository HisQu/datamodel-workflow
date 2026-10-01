"""Typed carried interpretation and immutable CQ source snapshots."""

from __future__ import annotations

from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from ..datamodel_snapshots.models import ManifestSource
from datamodel_workflow.core.models import FrozenModel
from ..generation.modelling_inputs import ArtifactProposal
from ..generation.modelling_output import CQChange
from datamodel_workflow.core.artifacts import SavedArtifactOrigin
from ..generation.stages.modelling import (
    AssertionEvidence,
    CQProposal,
    ModelProposal,
    PlanProposal,
    ProposedQuestion,
)
from datamodel_workflow.core.text_references import DocumentRef, ReferenceId, TextSha256
from ..validation.models import CheckStatus, CompetencyQuestion
from .cq.contracts import (
    CatalogueCQSource,
    DecisionCQSource,
    DraftCQSource,
    IntentCQSource,
    SavedArtifactCQSource,
    ThreadDecisionCQSource,
)
from .models import Attempt, ModellingDraftRef


class CQQuestionCollection(FrozenModel):
    """Unassessed questions; intent and retire decisions may have no questions."""

    questions: tuple[ProposedQuestion, ...] = Field(default=(), max_length=100)
    unresolved: tuple[str, ...] = Field(default=(), max_length=100)

    @model_validator(mode="after")
    def unique_questions(self) -> Self:
        if len({question.id for question in self.questions}) != len(self.questions):
            raise ValueError("question collection repeats an identity")
        if any(not value.strip() or len(value) > 4000 for value in self.unresolved):
            raise ValueError("unresolved items need bounded nonempty text")
        return self


class CQDecisionLink(FrozenModel):
    source_selection_index: int = Field(ge=0)
    source_question_id: str
    result_question_id: str


class ResolvedDraftCQSource(DraftCQSource):
    collection: CQQuestionCollection
    source_sha256: TextSha256
    attempt_item_id: ReferenceId
    input_sha256: TextSha256
    prompt_sha256: TextSha256
    proposal_kind: Literal["cq", "plan"]


class ResolvedArtifactCQSource(SavedArtifactCQSource):
    collection: CQQuestionCollection
    source_sha256: TextSha256
    origin: SavedArtifactOrigin
    input_sha256: TextSha256
    prompt_sha256: TextSha256
    proposal_kind: Literal["cqs", "plan"]


class ResolvedIntentCQSource(IntentCQSource):
    collection: CQQuestionCollection
    source_sha256: TextSha256
    intent_text: str
    intent_sequence: int = Field(ge=1)


class ResolvedCatalogueCQSource(CatalogueCQSource):
    catalogue_source: ManifestSource
    catalogue_question: CompetencyQuestion
    collection: CQQuestionCollection
    source_sha256: TextSha256


class ResolvedDecisionCQSource(DecisionCQSource):
    collection: CQQuestionCollection
    source_sha256: TextSha256
    source_decision_sha256: TextSha256


class ResolvedThreadDecisionCQSource(ThreadDecisionCQSource):
    collection: CQQuestionCollection
    source_sha256: TextSha256
    source_decision_sha256: TextSha256


CQResolvedSource = Annotated[
    ResolvedDraftCQSource
    | ResolvedArtifactCQSource
    | ResolvedIntentCQSource
    | ResolvedCatalogueCQSource
    | ResolvedDecisionCQSource
    | ResolvedThreadDecisionCQSource,
    Field(discriminator="kind"),
]


class CarriedMessage(FrozenModel):
    thread_id: ReferenceId
    item_id: ReferenceId
    text: str


class CarriedLineage(FrozenModel):
    thread_id: ReferenceId
    item_id: ReferenceId


class CarriedDraft(FrozenModel):
    thread_id: ReferenceId
    item_id: ReferenceId
    revision: int = Field(ge=1)
    plan: PlanProposal | None = None
    model: ModelProposal | None = None
    cqs: CQProposal | None = None
    artifact_kind: (
        Literal["plan", "tbox", "abox", "shacl", "verification", "assessment"] | None
    ) = None
    artifact: ArtifactProposal | None = None
    review: Literal["reviewed", "changes_requested"] | None = None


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


class CarryContext(FrozenModel):
    schema_version: Literal[1] = 1
    project_id: ReferenceId
    owner_id: ReferenceId
    branch: ReferenceId
    task: ReferenceId
    original_intent: CarriedMessage
    active_corrections: tuple[CarriedMessage, ...] = ()
    pending_notes: tuple[CarriedMessage, ...] = ()
    current_draft: CarriedDraft | None = None
    prior_draft: CarriedDraft | None = None
    questions: tuple[CarriedQuestion, ...] = ()
    unresolved: tuple[str, ...] = ()
    cq_changes: tuple[CQChange, ...] = ()
    source_refs: tuple[DocumentRef, ...] = ()
    frozen_attempt: Attempt | None = None
    lineage: tuple[CarriedLineage, ...] = ()
    extraction_exception: ExtractionExceptionContext | None = None
