"""Explicit modelling turns and review receipts over the shared thread repository."""

from __future__ import annotations

from ..generation.prompts import PromptSource

from .queue import QueueSchedule

from .repository import AuditItem

from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    stored_data_errors,
)

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal
from uuid import uuid4

from datamodel_workflow.core.content_hash import json_sha256
from ..corpus.models import CorpusReadAccessDenied
from ..generation.modelling import prepare_modelling
from ..generation.modelling_inputs import (
    PreparedModellingRun,
    PriorModellingProposal,
    SelectedCQs,
)
from ..generation.modelling_output import (
    ModellingOutput,
    selected_artifact_proposal,
    selected_cq_proposal,
    selected_proposals,
)
from datamodel_workflow.core.text_references import DocumentRef
from .carry_forward import carry_forward
from .context_items import context_items
from .context_models import CarryContext, CarriedDraft
from .cq.decisions import load_cq_decision_item
from .cq.catalogue import CatalogueReader
from .extraction_handoff import render_exception_diagnostic
from datamodel_workflow.threads.models import ModellingDraftRef
from datamodel_workflow.core.scopes import ThreadScope
from .modelling_drafts import draft_evidence_documents, load_saved_modelling_draft
from .prepared import (
    CheckFrozenSources,
    make_attempt,
    prepared_documents,
)
from .records import ThreadRecord, may_reselect_after_connection_failure
from .repository import ThreadRepository, ThreadRevisionConflict
from .repository import ThreadConflict
from .service import ThreadService


@dataclass(frozen=True)
class ModellingTurn:
    thread: ThreadRecord
    intent: str
    correction: str | None
    prior: PriorModellingProposal | None
    selected_cqs: SelectedCQs | None = None


def _prior_proposal(
    draft: CarriedDraft,
    evidence_documents: tuple[DocumentRef, ...] = (),
) -> PriorModellingProposal:
    with stored_data_errors():
        return PriorModellingProposal(
            artifact_ref=f"{draft.thread_id}/{draft.item_id}/{draft.revision}",
            cqs=draft.cqs,
            plan=draft.plan,
            model=draft.model,
            artifact_kind=draft.artifact_kind if draft.artifact else None,
            artifact=draft.artifact,
            evidence_documents=evidence_documents,
        )


async def _loaded_prior_proposal(
    service: ThreadService,
    scope: ThreadScope,
    branch: str,
    draft: CarriedDraft,
    check_frozen_sources: CheckFrozenSources | None,
) -> PriorModellingProposal:
    loaded = await load_saved_modelling_draft(
        service.repository,
        scope,
        ModellingDraftRef(
            model_thread_id=draft.thread_id,
            draft_item_id=draft.item_id,
            draft_revision=draft.revision,
        ),
        branch,
        check_frozen_sources=check_frozen_sources,
    )
    prepared, output = loaded.prepared, loaded.output
    return _prior_proposal(draft, draft_evidence_documents(prepared, output))


def _inherited_draft(
    current: CarriedDraft | None,
    prior: CarriedDraft | None,
) -> CarriedDraft | None:
    if (
        current
        and current.artifact_kind
        and current.artifact is None
        and prior
        and prior.artifact_kind == current.artifact_kind
        and prior.artifact is not None
    ):
        return prior
    return current or prior


def _require_modelling_turn(thread: ThreadRecord, expected_revision: int) -> None:
    if thread.revision != expected_revision:
        raise ThreadRevisionConflict("stale thread revision", thread)
    if thread.pending_stage_review is not None:
        raise ThreadConflict(
            "decide the pending stage review before another modelling turn", thread
        )
    if thread.task != "datamodel" or thread.status not in {
        "needs_input",
        "needs_review",
        "failed",
    }:
        raise ThreadConflict("this thread cannot start a modelling turn", thread)


def _correction_text(context: CarryContext, corrections: str) -> str:
    exception = context.extraction_exception
    if exception is not None:
        corrections = "\n\n".join(
            filter(None, (render_exception_diagnostic(exception), corrections))
        )
    if len(corrections) > 16_000:
        raise InvalidRequest(
            "active corrections exceed the modelling input limit",
            code="thread.modelling.corrections_limit",
        )
    return corrections


async def _require_new_failed_attempt_instruction(
    repository: ThreadRepository,
    thread: ThreadRecord,
    instruction_sequence: int,
    prior_draft_item_id: str | None,
) -> None:
    if prior_draft_item_id is not None:
        raise ThreadConflict("there is no current draft to revise", thread)
    attempt = await repository.item_for(thread, thread.require_attempt_id())
    if attempt is None or attempt.type != "attempt":
        raise IntegrityViolation("current frozen attempt audit is missing")
    if (
        instruction_sequence <= attempt.sequence
        and not may_reselect_after_connection_failure(thread)
    ):
        raise InvalidRequest(
            "save a new instruction after the failed attempt, or retry it",
            code="thread.modelling.failed_instruction_required",
        )


async def _initial_modelling_turn(
    service: ThreadService,
    scope: ThreadScope,
    thread: ThreadRecord,
    context: CarryContext,
    *,
    text: str,
    corrections: str,
    selected_cqs: SelectedCQs | None,
    check_frozen_sources: CheckFrozenSources | None,
) -> ModellingTurn:
    """Resolve carried draft authority before a thread's first prepared turn."""
    inherited = _inherited_draft(context.current_draft, context.prior_draft)
    if inherited is not None:
        correction = corrections or None
        prior = await _loaded_prior_proposal(
            service,
            scope,
            thread.branch,
            inherited,
            check_frozen_sources,
        )
        return ModellingTurn(
            thread, context.original_intent.text, correction, prior, selected_cqs
        )
    if context.lineage:
        return ModellingTurn(
            thread,
            context.original_intent.text,
            corrections or None,
            None,
            selected_cqs,
        )
    return ModellingTurn(thread, text, None, None, selected_cqs)


@dataclass(frozen=True)
class ModellingTurnSelection:
    """Explicit saved messages and proposal selected for one revision of a turn."""

    expected_revision: int
    intent_item_id: str
    prior_draft_item_id: str | None
    cq_decision_item_id: str | None = None


async def modelling_context(
    service: ThreadService,
    thread_id: str,
    scope: ThreadScope,
    selection: ModellingTurnSelection,
    *,
    check_frozen_sources: CheckFrozenSources | None = None,
    catalogue_reader: CatalogueReader | None = None,
) -> ModellingTurn:
    """Resolve only explicitly selected owner-scoped messages/artifacts, never all history."""
    expected_revision = selection.expected_revision
    intent_item_id, prior_draft_item_id = (
        selection.intent_item_id,
        selection.prior_draft_item_id,
    )
    cq_decision_item_id = selection.cq_decision_item_id
    repository = service.repository
    await repository.recover_item(thread_id, scope)
    thread = await repository.get(thread_id, scope)
    _require_modelling_turn(thread, expected_revision)
    decision = (
        await load_cq_decision_item(
            service,
            thread_id,
            scope,
            cq_decision_item_id,
            branch=thread.branch,
            check_frozen_sources=check_frozen_sources,
            catalogue_reader=catalogue_reader,
        )
        if cq_decision_item_id is not None
        else None
    )
    selected_cqs = decision.selected_cqs if decision is not None else None
    message = await repository.item_for(thread, intent_item_id)
    if message is None or message.type != "user_message":
        raise InvalidRequest(
            "select a saved message from this thread",
            code="thread.intent.message_invalid",
        )
    text = str(message.body.text)
    items = await context_items(
        repository, thread, scope, selected_message_id=intent_item_id
    )
    context = carry_forward(thread, items, selected_message_id=intent_item_id)
    corrections = "\n\n".join(entry.text for entry in context.active_corrections)
    instruction_sequence = message.sequence
    if decision is not None:
        corrections = "\n\n".join(
            filter(None, (corrections, decision.item.body.request.reason))
        )
        instruction_sequence = max(instruction_sequence, decision.item.sequence)
    corrections = _correction_text(context, corrections)
    if not thread.work:
        if prior_draft_item_id is not None:
            raise InvalidRequest(
                "first modelling turn cannot reference a prior draft",
                code="thread.modelling.prior_draft_forbidden",
            )
        return await _initial_modelling_turn(
            service,
            scope,
            thread,
            context,
            text=text,
            corrections=corrections,
            selected_cqs=selected_cqs,
            check_frozen_sources=check_frozen_sources,
        )
    previous = await repository.prepared_for(thread)
    if not isinstance(previous, PreparedModellingRun):
        raise IntegrityViolation("prior run is not a modelling proposal")
    current = thread.current_draft
    if not current:
        await _require_new_failed_attempt_instruction(
            repository,
            thread,
            instruction_sequence,
            prior_draft_item_id,
        )
        frozen_prior = previous.inputs.instruction.prior_proposal
        if frozen_prior is not None and frozen_prior.evidence_documents:
            if check_frozen_sources is None:
                raise CorpusReadAccessDenied("current corpus check is unavailable")
            await check_frozen_sources(
                service.repository,
                scope,
                frozen_prior.evidence_documents,
            )
        return ModellingTurn(
            thread,
            previous.inputs.instruction.intent,
            corrections or None,
            frozen_prior,
            selected_cqs,
        )
    if current.item_id != prior_draft_item_id:
        raise ThreadConflict(
            "select the current draft to revise, or retry the frozen attempt", thread
        )
    item = await repository.item_for(thread, current.item_id)
    if item is None or item.type != "draft":
        raise IntegrityViolation("prior draft audit is incomplete")
    if instruction_sequence <= item.sequence:
        raise InvalidRequest(
            "save a correction after the selected draft before revising it",
            code="thread.modelling.correction_required",
        )
    if context.current_draft is None:
        raise IntegrityViolation("current draft projection is missing")
    draft = _inherited_draft(context.current_draft, context.prior_draft)
    assert draft is not None
    prior = await _loaded_prior_proposal(
        service,
        scope,
        thread.branch,
        draft,
        check_frozen_sources,
    )
    return ModellingTurn(
        thread, previous.inputs.instruction.intent, corrections, prior, selected_cqs
    )


def bind_modelling_turn(
    prepared: PreparedModellingRun,
    *,
    correction: str | None,
    prior: PriorModellingProposal | None,
    reader: Callable[[PromptSource], str] | None = None,
) -> PreparedModellingRun:
    """Freeze the exact review context consumed by preview and queued execution."""
    return prepare_modelling(
        prepared.inputs.model_copy(
            update={
                "instruction": prepared.inputs.instruction.model_copy(
                    update={
                        "correction": correction,
                        "prior_proposal": prior,
                    }
                ),
            }
        ),
        prompt_yaml=prepared.prompt_yaml,
        source=prepared.prompt_source,
        reader=reader,
    )


async def enqueue_modelling(
    service: ThreadService,
    thread_id: str,
    scope: ThreadScope,
    *,
    prepared: PreparedModellingRun,
    expected_revision: int,
    intent_item_id: str,
) -> ThreadRecord:
    thread = await service.repository.get(thread_id, scope)
    if (
        prepared.inputs.scope.project_id != scope.project_id
        or prepared.inputs.scope.branch != thread.branch
    ):
        raise IntegrityViolation("prepared model belongs to another project or branch")
    if any(doc not in thread.documents for doc in prepared_documents(prepared)):
        raise ThreadConflict("source changed since the thread linked it", thread)
    await service.queue.enqueue(
        thread_id,
        scope,
        make_attempt(prepared, (intent_item_id,)),
        prepared,
        expected_revision,
        schedule=QueueSchedule(policy=service.policy),
    )
    return await service.repository.get(thread_id, scope)


async def continue_modelling(
    service: ThreadService,
    thread_id: str,
    scope: ThreadScope,
    expected_revision: int,
) -> ThreadRecord:
    repository = service.repository
    thread = await repository.get(thread_id, scope)
    if thread.task != "datamodel" or thread.status not in {
        "accepted",
        "discarded",
        "cancelled",
    }:
        raise ThreadConflict("only a closed modelling thread needs continuing", thread)
    await repository.record_item(
        thread_id,
        scope,
        item=AuditItem(
            item_id=uuid4().hex,
            kind="status",
            body={
                "from": thread.status,
                "to": "needs_input",
                "reason": "owner_continue",
            },
        ),
        expected_revision=expected_revision,
        changes={"status": "needs_input"},
        required={
            "task": "datamodel",
            "status": thread.status,
            "accept_operation_id": None,
        },
    )
    return await repository.get(thread_id, scope)


def _review_output_identity(
    prepared: PreparedModellingRun,
    output: ModellingOutput,
    kind: str,
    decision: Literal["reviewed", "changes_requested"],
    thread: ThreadRecord,
) -> dict[str, Any]:
    """Bind the review receipt to the decoded terminal output and selected proposal."""
    if kind == "datamodel":
        with stored_data_errors():
            selected = selected_proposals(prepared, output)
        if decision == "reviewed" and (selected.plan is None or selected.model is None):
            raise ThreadConflict("draft lacks a valid bound terminal model", thread)
        return {
            "output_sha256": json_sha256(
                output.model_dump(mode="json", exclude_unset=True)
            )
        }
    with stored_data_errors():
        proposal = (
            selected_cq_proposal(prepared, output)
            if kind == "cqs"
            else selected_artifact_proposal(prepared, output)
        )
    if decision == "reviewed" and proposal is None:
        raise ThreadConflict("draft lacks a valid bound terminal proposal", thread)
    identity: dict[str, Any] = {
        "output_sha256": json_sha256(output.model_dump(mode="json", exclude_unset=True))
    }
    if kind == "cqs":
        identity["cq_stage_id"] = output.selected_cq_stage_id
    else:
        identity.update(
            artifact_kind=kind, artifact_stage_id=output.selected_artifact_stage_id
        )
    if proposal is not None:
        identity["cq_sha256" if kind == "cqs" else "proposal_sha256"] = json_sha256(
            proposal.model_dump(mode="json")
        )
    return identity


async def review_modelling(
    service: ThreadService,
    thread_id: str,
    scope: ThreadScope,
    *,
    expected_revision: int,
    draft_item_id: str,
    draft_revision: int,
    decision: Literal["reviewed", "changes_requested"],
) -> ThreadRecord:
    repository = service.repository
    await repository.recover_item(thread_id, scope)
    thread = await repository.get(thread_id, scope)
    current = {"item_id": draft_item_id, "revision": draft_revision}
    if (
        thread.task != "datamodel"
        or not thread.is_current_draft(draft_item_id, draft_revision)
        or thread.status not in {"needs_input", "needs_review"}
    ):
        raise ThreadConflict("review must select the current modelling draft", thread)
    item = await repository.item_for(thread, draft_item_id)
    if item is None or item.type != "draft" or item.body.revision != draft_revision:
        raise IntegrityViolation("draft audit is incomplete")
    content = item.body.content
    prepared = await repository.prepared_for(thread)
    if not isinstance(content, ModellingOutput):
        raise IntegrityViolation("saved draft is not a modelling proposal")
    kind = content.kind
    review_kind: Literal["model_review", "cq_review", "artifact_review"] = (
        "model_review"
        if kind == "datamodel"
        else "cq_review"
        if kind == "cqs"
        else "artifact_review"
    )
    if await repository.review_decision_item(
        thread,
        draft_item_id=draft_item_id,
        kind=review_kind,
    ):
        raise ThreadConflict(
            "this draft already has a review decision; create a new revision", thread
        )
    if (
        not isinstance(prepared, PreparedModellingRun)
        or item.body.attempt_id != thread.current_attempt_id
        or content.input_sha256 != prepared.input_sha256
        or content.prompt_sha256 != prepared.prompt_sha256
    ):
        raise IntegrityViolation(
            "draft identities differ from the current prepared run"
        )
    if decision == "reviewed" and content.report.valid is not True:
        raise ThreadConflict(
            "resolve the technical validation failures before review", thread
        )
    partial_identity = _review_output_identity(
        prepared, content, kind, decision, thread
    )
    # This receipt records the owner's interpretation. It never publishes files or
    # inserts a single-document annotation into the accepted-example collection.
    await repository.record_item(
        thread_id,
        scope,
        item=AuditItem(
            item_id=uuid4().hex,
            kind=review_kind,
            body={
                "draft_item_id": draft_item_id,
                "draft_revision": draft_revision,
                "decision": decision,
                "input_sha256": content.input_sha256,
                "prompt_sha256": content.prompt_sha256,
                "reviewer_id": scope.owner_id,
                **partial_identity,
            },
        ),
        expected_revision=expected_revision,
        changes={"status": "accepted" if decision == "reviewed" else "needs_input"},
        required={
            "current_draft": current,
            "status": thread.status,
            "task": "datamodel",
            "accept_operation_id": None,
        },
    )
    return await repository.get(thread_id, scope)
