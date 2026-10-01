"""Pure typed effective context from immutable audit projections."""

from __future__ import annotations

from collections.abc import Sequence

from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from ..generation.modelling_output import ModellingOutput
from ..generation.stages.artifacts import ABoxProposal, SHACLProposal, TBoxProposal
from ..generation.stages.assessments import AssessedArtifact
from ..generation.verification import VerificationArtifact
from ..generation.stages.modelling import CQProposal, ModelProposal, PlanProposal
from ..generation.modelling_inputs import ArtifactProposal
from ..generation.pipelines import INDEPENDENT_ARTIFACT_PARSERS, IndependentArtifactKind
from .context_items import (
    ContextAuditItem,
    ContextAttemptItem,
    ContextDraftItem,
    ContextMessageItem,
    ContextCheckpointItem,
    ContextReviewItem,
)
from .context_models import (
    CarryContext,
    CarriedDraft,
    CarriedLineage,
    CarriedMessage,
    CarriedQuestion,
)
from .records import ThreadRecord


def _question_proposal(draft: CarriedDraft | None) -> CQProposal | PlanProposal | None:
    if draft is None:
        return None
    return (
        draft.cqs
        or draft.plan
        or (draft.artifact if isinstance(draft.artifact, PlanProposal) else None)
    )


def _draft_proposals(
    thread: ThreadRecord,
    draft: ContextDraftItem,
    by_id: dict[str, ContextAuditItem],
) -> CarriedDraft:
    current = thread.current_draft
    assert current is not None
    content = draft.body.content
    if not isinstance(content, ModellingOutput):
        return CarriedDraft(
            thread_id=thread.thread_id, item_id=draft.item_id, revision=current.revision
        )
    attempt = by_id.get(draft.body.attempt_id)
    if not isinstance(attempt, ContextAttemptItem) or attempt.preparation is None:
        raise IntegrityViolation("modelling draft lacks its frozen recipe")
    prepared = attempt.preparation
    plan = None
    model = None
    cqs = None
    artifact = None
    artifact_kind = None
    if content.kind == "datamodel":
        plan, model = _model_proposals(
            content, prepared.model_stages, prepared.bound_plan
        )
    else:
        cqs, artifact_kind, artifact = _artifact_proposals(
            content, dict(prepared.terminal_artifacts)
        )
    return CarriedDraft(
        thread_id=thread.thread_id,
        item_id=draft.item_id,
        revision=current.revision,
        plan=plan,
        model=model,
        cqs=cqs,
        artifact_kind=artifact_kind,
        artifact=artifact,
    )


def _model_proposals(
    content: ModellingOutput,
    selection: tuple[str, str] | None,
    bound_plan: PlanProposal | None,
) -> tuple[PlanProposal | None, ModelProposal | None]:
    if selection is None or selection != (
        content.selected_plan_stage_id,
        content.selected_model_stage_id,
    ):
        raise IntegrityViolation("model draft differs from its frozen terminal stages")
    plan = bound_plan
    model = None
    for stage in content.stages:
        if stage.stage_id == selection[0] and isinstance(stage.proposal, PlanProposal):
            plan = stage.proposal
        if stage.stage_id == selection[1] and isinstance(stage.proposal, ModelProposal):
            model = stage.proposal
    if content.status == "proposed" and (plan is None or model is None):
        raise IntegrityViolation(
            "modelling draft lacks its bound terminal model and plan"
        )
    return plan, model


def _artifact_proposals(
    content: ModellingOutput,
    terminals: dict[str, str],
) -> tuple[CQProposal | None, IndependentArtifactKind | None, ArtifactProposal | None]:
    from ..generation.saved_artifacts import SAVED_PROPOSAL_TYPES

    selected = (
        content.selected_cq_stage_id
        if content.kind == "cqs"
        else content.selected_artifact_stage_id
    )
    if selected is None or selected != terminals.get(content.kind):
        raise IntegrityViolation(
            "artifact draft differs from its frozen terminal stage"
        )
    stage = next(
        (value for value in content.stages if value.stage_id == selected), None
    )
    cqs = None
    artifact = None
    kind = content.kind if content.kind in INDEPENDENT_ARTIFACT_PARSERS else None
    if stage is not None and stage.report.valid:
        if content.kind == "cqs" and isinstance(stage.proposal, CQProposal):
            cqs = stage.proposal
        elif (
            content.kind in INDEPENDENT_ARTIFACT_PARSERS
            and isinstance(
                stage.proposal,
                (
                    PlanProposal,
                    TBoxProposal,
                    ABoxProposal,
                    SHACLProposal,
                    VerificationArtifact,
                    AssessedArtifact,
                ),
            )
            and isinstance(stage.proposal, SAVED_PROPOSAL_TYPES[content.kind])
        ):
            artifact = stage.proposal
    if content.status == "proposed" and cqs is None and artifact is None:
        raise IntegrityViolation("artifact draft lacks its bound terminal proposal")
    return cqs, kind, artifact


def _instructions(
    thread_id: str,
    initial: ContextMessageItem,
    inherited: CarryContext | None,
    ordered: list[ContextAuditItem],
    by_id: dict[str, ContextAuditItem],
    selected_message_id: str | None,
) -> tuple[CarriedMessage, tuple[CarriedMessage, ...], tuple[CarriedMessage, ...]]:
    original = (
        inherited.original_intent
        if inherited
        else CarriedMessage(
            thread_id=thread_id,
            item_id=initial.item_id,
            text=initial.body.text,
        )
    )
    active = list(inherited.active_corrections) if inherited else []
    active_ids = {(value.thread_id, value.item_id) for value in active}
    selected_ids = [
        message_id
        for item in ordered
        if isinstance(item, ContextAttemptItem)
        for message_id in item.body.intent_item_ids
    ]
    if selected_message_id is not None:
        selected_ids.append(selected_message_id)
    for message_id in selected_ids:
        if message_id == initial.item_id:
            continue
        message = by_id.get(message_id)
        if not isinstance(message, ContextMessageItem):
            raise IntegrityViolation("selected correction audit is missing")
        identity = (thread_id, message.item_id)
        if identity not in active_ids:
            active.append(
                CarriedMessage(
                    thread_id=identity[0], item_id=identity[1], text=message.body.text
                )
            )
            active_ids.add(identity)
    pending = list(inherited.pending_notes) if inherited else []
    pending.extend(
        CarriedMessage(thread_id=thread_id, item_id=item.item_id, text=item.body.text)
        for item in ordered
        if isinstance(item, ContextMessageItem)
        and item.item_id != initial.item_id
        and (thread_id, item.item_id) not in active_ids
    )
    return (
        original,
        tuple(active),
        tuple(
            entry
            for entry in pending
            if (entry.thread_id, entry.item_id) not in active_ids
        ),
    )


def _prior_draft(
    attempt: ContextAuditItem | None, inherited: CarryContext | None
) -> CarriedDraft | None:
    prior = inherited.prior_draft if inherited else None
    if not isinstance(attempt, ContextAttemptItem) or attempt.preparation is None:
        return prior
    frozen = attempt.preparation.prior_proposal
    if frozen is None:
        return prior
    parts = frozen.artifact_ref.rsplit("/", 2)
    if len(parts) != 3 or not parts[2].isdigit():
        raise IntegrityViolation("frozen prior draft reference is incomplete")
    return CarriedDraft(
        thread_id=parts[0],
        item_id=parts[1],
        revision=int(parts[2]),
        plan=frozen.plan,
        model=frozen.model,
        cqs=frozen.cqs,
        artifact_kind=frozen.artifact_kind,
        artifact=frozen.artifact,
    )


def _reviewed_draft(
    thread: ThreadRecord,
    draft: ContextAuditItem | None,
    prior: CarriedDraft | None,
    by_id: dict[str, ContextAuditItem],
    ordered: list[ContextAuditItem],
) -> CarriedDraft | None:
    if not isinstance(draft, ContextDraftItem):
        return prior
    projected = _draft_proposals(thread, draft, by_id)
    reviewed = [
        item
        for item in ordered
        if isinstance(item, ContextReviewItem)
        and item.body.draft_item_id == draft.item_id
        and thread.current_draft is not None
        and item.body.draft_revision == thread.current_draft.revision
    ]
    review = (
        reviewed[-1].body.decision
        if reviewed
        else (prior.review if prior and prior.item_id == draft.item_id else None)
    )
    return projected.model_copy(update={"review": review})


def carry_forward(
    thread: ThreadRecord,
    items: Sequence[ContextAuditItem],
    *,
    selected_message_id: str | None = None,
) -> CarryContext:
    """Only selected messages become instructions; proposals remain unassessed."""
    history = sorted(items, key=lambda item: item.sequence)
    by_id = {item.item_id: item for item in history}
    initial = by_id.get(f"{thread.thread_id}:initial")
    if not isinstance(initial, ContextMessageItem):
        raise IntegrityViolation("original intent audit is missing")
    checkpoint = next(
        (item for item in reversed(history) if isinstance(item, ContextCheckpointItem)),
        None,
    )
    inherited = checkpoint.body.context if checkpoint else None
    ordered = [
        item
        for item in history
        if checkpoint is None or item.sequence > checkpoint.sequence
    ]
    original, active, pending = _instructions(
        thread.thread_id,
        initial,
        inherited,
        ordered,
        by_id,
        selected_message_id,
    )
    current = thread.current_draft
    draft = by_id.get(current.item_id) if current else None
    if current is not None and not isinstance(draft, ContextDraftItem):
        raise IntegrityViolation("current draft audit is missing")
    attempt = (
        by_id.get(thread.current_attempt_id) if thread.current_attempt_id else None
    )
    if thread.current_attempt_id and not isinstance(attempt, ContextAttemptItem):
        raise IntegrityViolation("current attempt audit is missing")
    prior = inherited.current_draft if inherited else None
    prior_draft = _prior_draft(attempt, inherited)
    current_draft = _reviewed_draft(thread, draft, prior, by_id, ordered)
    question_plan = _question_proposal(current_draft) or _question_proposal(prior_draft)
    question_model = (
        None
        if current_draft and (current_draft.cqs or current_draft.artifact_kind)
        else (current_draft.model if current_draft else None)
        or (prior_draft.model if prior_draft else None)
    )
    query_ids = (
        {query.question_id for query in question_model.queries}
        if question_model
        else set()
    )
    content = draft.body.content if isinstance(draft, ContextDraftItem) else None
    changes = (
        content.cq_changes
        if isinstance(content, ModellingOutput)
        else inherited.cq_changes
        if inherited
        else ()
    )
    metadata = (
        attempt.frozen_attempt if isinstance(attempt, ContextAttemptItem) else None
    )
    source_refs = (
        metadata.documents
        if metadata
        else inherited.source_refs
        if inherited
        else thread.documents
    )
    lineage = list(inherited.lineage) if inherited else []
    if checkpoint and checkpoint.type == "carry_forward":
        lineage.append(
            CarriedLineage(thread_id=thread.thread_id, item_id=checkpoint.item_id)
        )
    context = CarryContext(
        project_id=thread.project_id,
        owner_id=thread.owner_id,
        branch=thread.branch,
        task=thread.task,
        original_intent=original,
        active_corrections=tuple(active),
        pending_notes=tuple(pending),
        current_draft=current_draft,
        prior_draft=prior_draft,
        questions=tuple(
            CarriedQuestion(
                question=value,
                status="linked_unassessed"
                if value.id in query_ids
                else "unlinked_unassessed",
            )
            for value in question_plan.questions
        )
        if question_plan
        else inherited.questions
        if inherited
        else (),
        unresolved=question_plan.unresolved
        if question_plan
        else inherited.unresolved
        if inherited
        else (),
        cq_changes=changes,
        source_refs=source_refs,
        frozen_attempt=metadata or (inherited.frozen_attempt if inherited else None),
        lineage=tuple(lineage),
        extraction_exception=inherited.extraction_exception if inherited else None,
    )
    if len(context.model_dump_json().encode("utf-8")) > 8_000_000:
        raise InvalidRequest(
            "effective context exceeds the carry-forward size limit",
            code="thread.continuation.context_limit",
        )
    return context
