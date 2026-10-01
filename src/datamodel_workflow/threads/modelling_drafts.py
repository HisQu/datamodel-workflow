"""Owner-scoped lookup of one exact saved modelling draft and frozen attempt."""

from __future__ import annotations

from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
    stored_data_errors,
)

import asyncio
from dataclasses import dataclass
from typing import Literal, cast
from collections.abc import Collection

from datamodel_workflow.core.content_hash import json_sha256
from ..corpus.models import CorpusReadAccessDenied
from ..generation.modelling import PreparedModellingRun
from ..generation.modelling_inputs import (
    evidence_sources,
    require_evidence_scope,
    prepared_workflow,
)
from ..generation.modelling_output import (
    DurableStage,
    ModellingOutput,
    SelectedProposals,
    discovered_documents,
    discovered_sources,
    selected_proposals,
)
from datamodel_workflow.generation.stages.modelling import CQProposal
from datamodel_workflow.core.source import SourceDocument
from ..generation.context import AnnotationDraft
from datamodel_workflow.generation.saved_artifacts import (
    SAVED_PROPOSAL_TYPES,
    SavedProposal,
    annotation_collection,
    saved_artifact_kind,
)
from datamodel_workflow.core.result_kinds import SavedArtifactKind
from datamodel_workflow.core.text_references import DocumentRef
from datamodel_workflow.threads.models import ModellingDraftRef
from datamodel_workflow.core.scopes import ThreadScope
from .prepared import CheckFrozenSources, PreparedWork, prepared_evidence_documents
from .records import AttemptItem, DraftItem, ModelReviewItem, CQReviewItem, ThreadRecord
from .repository import ThreadConflict, ThreadRepository


@dataclass(frozen=True)
class SavedModellingDraft:
    thread: ThreadRecord
    draft: DraftItem
    attempt: AttemptItem
    prepared: PreparedModellingRun
    output: ModellingOutput


@dataclass(frozen=True)
class ProcessingModellingDraft(SavedModellingDraft):
    prepared: PreparedModellingRun


def processing_prepared(saved: SavedModellingDraft) -> PreparedModellingRun:
    prepared_workflow(saved.prepared)
    return saved.prepared


@dataclass(frozen=True)
class VerifiedReusableStage:
    stage: DurableStage
    index: int
    proposal: SavedProposal
    evidence_documents: tuple[DocumentRef, ...]
    evidence_sources: tuple[SourceDocument, ...]


def reusable_stage_proposal(
    prepared: PreparedModellingRun,
    stages: tuple[DurableStage, ...],
    stage_id: str,
    *,
    expected_kinds: Collection[str],
) -> tuple[int, SavedProposal]:
    """Project one complete typed stage from already verified frozen producer facts."""
    workflow = prepared.resolved_workflow
    matching = [
        (index, stage)
        for index, stage in enumerate(stages)
        if stage.stage_id == stage_id
    ]
    if not matching:
        raise InvalidRequest(
            "saved draft does not contain the selected stage",
            code="thread.saved_artifact.stage_missing",
        )
    declared = workflow.proposal_kinds.get(stage_id)
    if declared not in expected_kinds:
        raise InvalidRequest(
            "select a saved stage of the requested kind",
            code="thread.saved_artifact.kind_invalid",
        )
    if any(not stage.report.valid or stage.proposal is None for _, stage in matching):
        raise InvalidRequest(
            "select a technically valid saved stage of the requested kind",
            code="thread.saved_artifact.stage_invalid",
        )
    if any(stage.proposal_kind != declared for _, stage in matching):
        raise IntegrityViolation("saved stage differs from its frozen declared kind")
    if declared == "annotation":
        if tuple(stage.source_id for _, stage in matching) != tuple(
            source.source_id for source in prepared.inputs.evidence.sources
        ):
            raise InvalidRequest(
                "select a complete annotation stage in its exact source order",
                code="thread.saved_artifact.annotation_incomplete",
            )
        rows = []
        for source, (_, stage) in zip(
            prepared.inputs.evidence.sources, matching, strict=True
        ):
            if not isinstance(stage.proposal, AnnotationDraft):
                raise IntegrityViolation(
                    "saved annotation payload differs from its frozen declared kind"
                )
            rows.append((source.source_id, source.document, stage.proposal))
        return matching[-1][0], annotation_collection(rows)
    index, stage = matching[0]
    kind = cast(SavedArtifactKind, saved_artifact_kind(declared or ""))
    proposal_type = SAVED_PROPOSAL_TYPES.get(kind)
    if proposal_type is None or not isinstance(stage.proposal, proposal_type):
        raise IntegrityViolation(
            "saved stage payload differs from its frozen declared kind"
        )
    return index, cast(SavedProposal, stage.proposal)


def verified_reusable_stage(
    prepared: PreparedModellingRun,
    output: ModellingOutput,
    stage_id: str,
    *,
    expected_kinds: Collection[str],
) -> VerifiedReusableStage:
    """Verify frozen producer facts; each caller owns access and reuse policy."""
    prepared_workflow(prepared)
    if (
        output.input_sha256 != prepared.input_sha256
        or output.prompt_sha256 != prepared.prompt_sha256
    ):
        raise IntegrityViolation("saved stage output differs from its frozen producer")
    index, proposal = reusable_stage_proposal(
        prepared, output.stages, stage_id, expected_kinds=expected_kinds
    )
    stage = output.stages[index]
    with stored_data_errors():
        sources = evidence_sources(
            prepared.inputs, discovered_sources(prepared, output.stages[: index + 1])
        )
        references = tuple(
            dict.fromkeys(
                (
                    *prepared_evidence_documents(prepared),
                    *(source.document for source in sources),
                )
            )
        )
        require_evidence_scope(
            references,
            project_id=prepared.inputs.scope.project_id,
            corpus_id=prepared.inputs.evidence.sources[0].document.corpus_id,
            label="saved stage",
        )
    return VerifiedReusableStage(stage, index, proposal, references, sources)


def verified_saved_output(
    prepared: PreparedWork,
    attempt: AttemptItem,
    draft: DraftItem,
    *,
    project_id: str,
    branch: str,
) -> tuple[PreparedModellingRun, ModellingOutput]:
    """Decode one frozen attempt/result pair independently of current source access."""
    with stored_data_errors():
        if draft.body.attempt_id != attempt.item_id:
            raise IntegrityViolation(
                "selected modelling draft differs from its frozen attempt"
            )
        if (
            not isinstance(prepared, PreparedModellingRun)
            or attempt.body.kind != "datamodel"
        ):
            raise IntegrityViolation(
                "selected modelling attempt belongs to another task"
            )
        if (
            prepared.inputs.scope.project_id != project_id
            or prepared.inputs.scope.branch != branch
        ):
            raise IntegrityViolation(
                "selected modelling attempt belongs to another project or branch"
            )
        output = draft.body.content
        if not isinstance(output, ModellingOutput):
            raise IntegrityViolation("selected modelling draft belongs to another task")
        if (
            output.input_sha256 != prepared.input_sha256
            or output.prompt_sha256 != prepared.prompt_sha256
        ):
            raise IntegrityViolation(
                "selected modelling draft differs from its frozen attempt"
            )
        workflow = prepared.resolved_workflow
        if len(output.stages) > len(workflow.execution_units) or any(
            (result.stage_id, result.source_id) != unit
            or (
                result.proposal_kind is not None
                and result.proposal_kind != workflow.proposal_kinds[unit[0]]
            )
            for result, unit in zip(
                output.stages, workflow.execution_units, strict=False
            )
        ):
            raise IntegrityViolation(
                "selected modelling draft stages differ from the frozen recipe"
            )
        return prepared, output


async def load_saved_modelling_audit(
    repository: ThreadRepository,
    scope: ThreadScope,
    draft: ModellingDraftRef,
    branch: str | None,
) -> SavedModellingDraft:
    """Verify one owner's immutable saved output for historical inspection."""
    thread = await repository.get(draft.model_thread_id, scope)
    if thread.task != "datamodel" or (branch is not None and thread.branch != branch):
        raise ThreadConflict(
            "selected modelling draft belongs to another task or branch", thread
        )
    selected_branch = thread.branch
    await repository.recover_item(draft.model_thread_id, scope)
    item = await repository.item_for(thread, draft.draft_item_id)
    if (
        item is None
        or item.type != "draft"
        or item.body.revision != draft.draft_revision
    ):
        raise ResourceNotFound("selected modelling draft not found")
    attempt = await repository.item_for(thread, item.body.attempt_id)
    if attempt is None or attempt.type != "attempt" or attempt.body.kind != "datamodel":
        raise IntegrityViolation("selected modelling draft has no frozen attempt")
    frozen = await repository.prepared_for(thread, attempt.item_id)
    prepared, output = await asyncio.to_thread(
        verified_saved_output,
        frozen,
        attempt,
        item,
        project_id=scope.project_id,
        branch=selected_branch,
    )
    return SavedModellingDraft(thread, item, attempt, prepared, output)


async def load_saved_modelling_draft(
    repository: ThreadRepository,
    scope: ThreadScope,
    draft: ModellingDraftRef,
    branch: str | None,
    *,
    check_frozen_sources: CheckFrozenSources | None = None,
) -> ProcessingModellingDraft:
    """Recheck current source access before new processing or promotion."""
    saved = await load_saved_modelling_audit(repository, scope, draft, branch)
    prepared = processing_prepared(saved)
    await require_draft_sources(
        repository, scope, prepared, saved.output, check_frozen_sources
    )
    return ProcessingModellingDraft(
        saved.thread, saved.draft, saved.attempt, prepared, saved.output
    )


async def require_draft_sources(
    repository: ThreadRepository,
    scope: ThreadScope,
    prepared: PreparedModellingRun,
    output: ModellingOutput,
    check_frozen_sources: CheckFrozenSources | None,
) -> None:
    """Recheck all exact evidence before promoting a saved modelling proposal."""
    references = draft_evidence_documents(prepared, output)
    if check_frozen_sources is None:
        if (
            prepared.inputs.evidence.corpus_search_policy is not None
            or prepared.inputs.reuse.selected_artifacts
        ):
            raise CorpusReadAccessDenied("current corpus check is unavailable")
        return
    await check_frozen_sources(repository, scope, references)


def draft_evidence_documents(
    prepared: PreparedModellingRun,
    output: ModellingOutput,
) -> tuple[DocumentRef, ...]:
    """All frozen exact revisions a saved proposal can carry into new work."""
    with stored_data_errors():
        recorded = prepared_evidence_documents(prepared)
        references = tuple(
            dict.fromkeys(
                (
                    *recorded,
                    *discovered_documents(prepared, output.stages),
                )
            )
        )
        corpus_id = prepared.inputs.evidence.sources[0].document.corpus_id
        require_evidence_scope(
            references,
            project_id=prepared.inputs.scope.project_id,
            corpus_id=corpus_id,
            label="saved modelling",
        )
        return references


@dataclass(frozen=True)
class ReviewedModellingOutput:
    thread: ThreadRecord
    draft: DraftItem
    review: ModelReviewItem | CQReviewItem
    prepared: PreparedModellingRun
    output: ModellingOutput
    output_sha256: str
    evidence_documents: tuple[DocumentRef, ...]


@dataclass(frozen=True)
class ReviewedModelOutput(ReviewedModellingOutput):
    selected: SelectedProposals


@dataclass(frozen=True)
class ReviewedCQOutput(ReviewedModellingOutput):
    proposal: CQProposal


async def reviewed_model_output(
    repository: ThreadRepository,
    thread_id: str,
    scope: ThreadScope,
    *,
    draft_item_id: str,
    draft_revision: int,
    expected_revision: int | None = None,
    check_frozen_sources: CheckFrozenSources | None = None,
) -> ReviewedModelOutput:
    """Resolve a reviewed full model for its publishing or example consumer."""
    reviewed = await _reviewed_output(
        repository,
        scope,
        ModellingDraftRef(
            model_thread_id=thread_id,
            draft_item_id=draft_item_id,
            draft_revision=draft_revision,
        ),
        expected_revision=expected_revision,
        check_frozen_sources=check_frozen_sources,
        kind="datamodel",
        review_kind="model_review",
    )
    selected = selected_proposals(reviewed.prepared, reviewed.output)
    if selected.plan is None or selected.model is None or selected.model_stage is None:
        raise ThreadConflict(
            "reviewed draft lacks a valid terminal model", reviewed.thread
        )
    return ReviewedModelOutput(
        reviewed.thread,
        reviewed.draft,
        reviewed.review,
        reviewed.prepared,
        reviewed.output,
        reviewed.output_sha256,
        reviewed.evidence_documents,
        selected,
    )


async def reviewed_cq_output(
    repository: ThreadRepository,
    thread_id: str,
    scope: ThreadScope,
    *,
    draft_item_id: str,
    draft_revision: int,
    check_frozen_sources: CheckFrozenSources | None,
) -> ReviewedCQOutput:
    """Resolve explicitly reviewed questions without granting query or release authority."""
    reviewed = await _reviewed_output(
        repository,
        scope,
        ModellingDraftRef(
            model_thread_id=thread_id,
            draft_item_id=draft_item_id,
            draft_revision=draft_revision,
        ),
        expected_revision=None,
        check_frozen_sources=check_frozen_sources,
        kind="cqs",
        review_kind="cq_review",
    )
    stage_id = reviewed.output.selected_cq_stage_id
    if stage_id is None:
        raise IntegrityViolation("reviewed CQ output has no selected question stage")
    _, proposal = reusable_stage_proposal(
        reviewed.prepared, reviewed.output.stages, stage_id, expected_kinds={"cq"}
    )
    if (
        not isinstance(proposal, CQProposal)
        or reviewed.review.type != "cq_review"
        or reviewed.review.body.cq_stage_id != stage_id
        or reviewed.review.body.cq_sha256
        != json_sha256(proposal.model_dump(mode="json"))
    ):
        raise IntegrityViolation("CQ review differs from its exact proposed questions")
    return ReviewedCQOutput(
        reviewed.thread,
        reviewed.draft,
        reviewed.review,
        reviewed.prepared,
        reviewed.output,
        reviewed.output_sha256,
        reviewed.evidence_documents,
        proposal,
    )


async def _reviewed_output(
    repository: ThreadRepository,
    scope: ThreadScope,
    reference: ModellingDraftRef,
    *,
    expected_revision: int | None,
    check_frozen_sources: CheckFrozenSources | None,
    kind: Literal["datamodel", "cqs"],
    review_kind: Literal["model_review", "cq_review"],
) -> ReviewedModellingOutput:
    """One current-draft, source and exact owner-receipt boundary for shared examples."""
    loaded = await load_saved_modelling_draft(
        repository,
        scope,
        reference,
        None,
        check_frozen_sources=check_frozen_sources,
    )
    thread, draft = loaded.thread, loaded.draft
    prepared, output = loaded.prepared, loaded.output
    if (
        thread.status != "accepted"
        or not thread.is_current_draft(
            reference.draft_item_id, reference.draft_revision
        )
        or (expected_revision is not None and thread.revision != expected_revision)
    ):
        raise ThreadConflict("reviewed output requires the current owner draft", thread)
    if draft.body.attempt_id != thread.current_attempt_id:
        raise ThreadConflict(
            "reviewed draft belongs to another modelling attempt", thread
        )
    review = await repository.review_decision_item(
        thread, reference.draft_item_id, review_kind
    )
    if (
        review is None
        or review.type not in ("model_review", "cq_review")
        or review.body.draft_revision != reference.draft_revision
        or review.body.decision != "reviewed"
        or review.body.reviewer_id != scope.owner_id
    ):
        raise ThreadConflict("current draft has no exact owner review", thread)
    output_sha256 = json_sha256(
        draft.body.content.model_dump(mode="json", exclude_unset=True)
    )
    body = review.body
    if (
        body.input_sha256 != prepared.input_sha256
        or body.prompt_sha256 != prepared.prompt_sha256
        or (body.output_sha256 is not None and body.output_sha256 != output_sha256)
    ):
        raise IntegrityViolation("review does not bind the saved output")
    if output.kind != kind or output.report.valid is not True:
        raise ThreadConflict(
            "reviewed output does not provide the selected valid result", thread
        )
    return ReviewedModellingOutput(
        thread,
        draft,
        review,
        prepared,
        output,
        output_sha256,
        draft_evidence_documents(prepared, output),
    )
