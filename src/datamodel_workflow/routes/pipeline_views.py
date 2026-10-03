"""Typed result codecs projected into the current harness display contract."""

import json
from datetime import datetime
from collections.abc import Callable
from typing import Literal
from pydantic import BaseModel
from datamodel_workflow.pipeline.catalogue import LEGACY_TASKS
from datamodel_workflow.pipeline.models import Checkpoint, PreparedRun
from datamodel_workflow.runtime.pipeline import PipelineRuntime
from datamodel_workflow.threads.pipeline import (
    ContinuedBody,
    SentToDesignBody,
    StatusBody,
    RecipeThread,
    CheckpointBody,
    MessageBody,
    CreatedBody,
    DocumentsBody,
    HumanBody,
    HumanInputsBody,
    PreparedBody,
    completion_outcome,
)
from .thread_responses import CurrentDraftView, PublicThreadView
from datamodel_workflow.generation.modelling_output import AssistantSummary
from datamodel_workflow.extraction.models import ExtractionProposal
from datamodel_workflow.extraction.release import ExtractionRelease
from datamodel_workflow.steps.kinds.human import AcceptedRecord, Decision
from datamodel_workflow.steps.registry import StepRegistry
from datamodel_workflow.pipeline.recording import portable_checkpoint
from .thread_item_responses import (
    AnnotationOutputView,
    ModellingOutputView,
    ExtractionOutputView,
    StageView,
    DraftView,
    PublicThreadItemView,
)

Display = AnnotationOutputView | ModellingOutputView | ExtractionOutputView


def annotations(
    value: BaseModel, checkpoint: Checkpoint, prepared: PreparedRun
) -> Display:
    return AnnotationOutputView.model_validate_json(
        json.dumps(
            {
                "draft": value.model_dump(mode="json"),
                "report": checkpoint.report.model_dump(mode="json"),
                "check_evidence": checkpoint.check_evidence.model_dump(mode="json")
                if checkpoint.check_evidence
                else None,
                "section_spans": [
                    (segment.start, segment.end)
                    for source in prepared.documents
                    for segment in source.segments
                ],
                "status": "valid" if checkpoint.report.valid else "needs_review",
                "turns": [
                    turn.model_dump(mode="json")
                    for turn in portable_checkpoint(checkpoint).turns
                ],
            }
        )
    )


def modelling(
    wire_kind: Literal[
        "datamodel",
        "cqs",
        "plan",
        "tbox",
        "abox",
        "shacl",
        "verification",
        "assessment",
    ],
    proposal_kind: str,
) -> Callable[[BaseModel, Checkpoint, PreparedRun], Display]:
    def view(
        value: BaseModel, checkpoint: Checkpoint, prepared: PreparedRun
    ) -> Display:
        stage = StageView.model_validate_json(
            json.dumps(
                {
                    "stage_id": checkpoint.step_id,
                    "source_id": None,
                    "proposal_kind": proposal_kind,
                    "proposal": value.model_dump(mode="json"),
                    "report": checkpoint.report.model_dump(mode="json"),
                    "check_evidence": checkpoint.check_evidence.model_dump(mode="json")
                    if checkpoint.check_evidence
                    else None,
                    "transcript": [
                        message.model_dump(mode="json")
                        for message in portable_checkpoint(checkpoint).transcript
                    ],
                    "usage_by_call": [
                        item.model_dump(mode="json")
                        for item in checkpoint.usage_by_call
                    ],
                    "sampling_by_call": [
                        item.model_dump(mode="json") if item is not None else None
                        for item in checkpoint.sampling_by_call
                    ],
                    "rounds": [
                        {
                            "response_index": index,
                            "report": turn.report.model_dump(mode="json"),
                        }
                        for index, turn in enumerate(checkpoint.turns)
                    ],
                    "candidate": None,
                }
            )
        )
        return ModellingOutputView(
            kind=wire_kind,
            schema_version=1,
            status="proposed" if checkpoint.report.valid else "needs_review",
            input_sha256=prepared.input_sha256,
            prompt_sha256=prepared.recipe_sha256,
            report=checkpoint.report,
            check_evidence=checkpoint.check_evidence,
            stages=(stage,),
            assistant_messages=tuple(
                AssistantSummary(
                    stage_id=checkpoint.step_id,
                    source_id=None,
                    provider=prepared.selection.provider,
                    model=prepared.selection.model,
                    text=message.content,
                    text_origin="raw_response",
                )
                for message in portable_checkpoint(checkpoint).transcript
                if prepared.selection is not None
                and message.role == "assistant"
                and message.content
            ),
            selected_model_stage_id=checkpoint.step_id
            if wire_kind == "datamodel"
            else None,
            selected_plan_stage_id=checkpoint.step_id if wire_kind == "plan" else None,
            selected_cq_stage_id=checkpoint.step_id if wire_kind == "cqs" else None,
            selected_artifact_stage_id=checkpoint.step_id
            if wire_kind in {"tbox", "abox", "shacl", "verification", "assessment"}
            else None,
        )

    return view


def extraction(
    value: BaseModel, checkpoint: Checkpoint, prepared: PreparedRun
) -> Display:
    return ExtractionOutputView.model_validate_json(
        json.dumps(
            {
                "kind": "extraction",
                "schema_version": 1,
                "status": "proposed" if checkpoint.report.valid else "needs_review",
                "candidate_sha256": _candidate_hash(checkpoint, prepared),
                "run_input_sha256": prepared.input_sha256,
                "proposal": value.model_dump(mode="json"),
                "report": checkpoint.report.model_dump(mode="json"),
                "check_evidence": checkpoint.check_evidence.model_dump(mode="json")
                if checkpoint.check_evidence
                else None,
                "checker_report": checkpoint.check_evidence.model_dump(mode="json")[
                    "dataset_report"
                ]
                if checkpoint.check_evidence
                else None,
                "unassessed_cqs": [
                    cq.cq_id
                    for cq in checkpoint.check_evidence.dataset_report.cqs
                    if cq.comparison.status == "skipped"
                    and cq.comparison.detail.startswith("unassessed:")
                ]
                if checkpoint.check_evidence
                and checkpoint.check_evidence.dataset_report
                else None,
                "interpretation_present": any(
                    claim.basis == "interpretation"
                    for claim in ExtractionProposal.model_validate(value).evidence
                ),
                "turns": [
                    turn.model_dump(mode="json")
                    for turn in portable_checkpoint(checkpoint).turns
                ],
            }
        )
    )


def _candidate_hash(checkpoint: Checkpoint, prepared: PreparedRun) -> str | None:
    alias = prepared.steps[checkpoint.ordinal].inputs.get("model")
    bound = prepared.bound_inputs.get(alias) if alias is not None else None
    if bound is None or bound.reference.kind != "release":
        return None
    release = ExtractionRelease.model_validate_json(json.dumps(bound.payload))
    return release.candidate.candidate_sha256


DISPLAYS: dict[str, Callable[[BaseModel, Checkpoint, PreparedRun], Display]] = {
    "annotations": annotations,
    "model": modelling("datamodel", "model"),
    "cqs": modelling("cqs", "cq"),
    "plan": modelling("plan", "plan"),
    "tbox": modelling("tbox", "tbox"),
    "abox": modelling("abox", "abox"),
    "shacl": modelling("shacl", "shacl"),
    "extraction": extraction,
}


async def displayed_items(
    service: PipelineRuntime, thread: RecipeThread
) -> list[PublicThreadItemView]:
    prepared = None
    checkpoints: tuple[Checkpoint, ...] = ()
    if thread.prepared is not None and any(
        isinstance(item.body, CheckpointBody)
        and item.body.run_id == thread.prepared.run_id
        for item in thread.items
    ):
        recorded = await service.recording(
            thread.thread_id, thread, thread.prepared.run_id
        )
        prepared, checkpoints = recorded.prepared, recorded.checkpoints
    result = []
    for item in thread.items:
        body = item.body
        envelope = {
            "_id": f"{thread.thread_id}:{item.sequence}",
            "item_id": f"{thread.thread_id}:{item.sequence}",
            "thread_id": thread.thread_id,
            "sequence": item.sequence,
            "created_at": item.created_at,
        }
        if isinstance(body, MessageBody):
            result.append(
                PublicThreadItemView.model_validate_json(
                    json.dumps(
                        {
                            **envelope,
                            "item_id": body.message_id,
                            "type": "user_message",
                            "body": {"text": body.text},
                        }
                    )
                )
            )
        if isinstance(
            body,
            (
                CreatedBody,
                DocumentsBody,
                HumanBody,
                HumanInputsBody,
                ContinuedBody,
                SentToDesignBody,
                StatusBody,
            ),
        ):
            result.append(
                PublicThreadItemView.model_validate_json(
                    json.dumps(
                        {
                            **envelope,
                            "type": "recorded_event",
                            "body": {
                                "actor_id": item.actor_id,
                                "event": body.model_dump(mode="json"),
                            },
                        }
                    )
                )
            )
        if isinstance(body, PreparedBody):
            result.append(_recording_reference(envelope, thread.thread_id, body))
        if isinstance(body, CheckpointBody):
            checkpoint = next(
                (
                    value
                    for value in checkpoints
                    if value.ordinal == body.ordinal and value.run_id == body.run_id
                ),
                None,
            )
            if (
                prepared is None
                or body.run_id != prepared.run_id
                or checkpoint is None
                or checkpoint.result is None
                or checkpoint.result.reference.kind not in DISPLAYS
            ):
                result.append(_recording_reference(envelope, thread.thread_id, body))
                continue
            decoded = service.registry.codec(checkpoint.result.reference.kind).decode(
                checkpoint.result
            )
            content = DISPLAYS[checkpoint.result.reference.kind](
                decoded, checkpoint, prepared
            )
            draft = DraftView(
                attempt_id=checkpoint.run_id,
                revision=checkpoint.ordinal + 1,
                content=content,
            )
            result.append(
                PublicThreadItemView.model_validate_json(
                    json.dumps(
                        {
                            **envelope,
                            "item_id": body.item_id,
                            "type": "draft",
                            "body": draft.model_dump(mode="json"),
                        }
                    )
                )
            )
    return result


def _recording_reference(
    envelope: dict[str, object], thread_id: str, body: PreparedBody | CheckpointBody
) -> PublicThreadItemView:
    return PublicThreadItemView.model_validate_json(
        json.dumps(
            {
                **envelope,
                "type": "run_recording",
                "body": {
                    "run_id": body.run_id,
                    "ordinal": body.ordinal
                    if isinstance(body, CheckpointBody)
                    else None,
                    "recording_url": f"/api/runs/{thread_id}/recording?run_id={body.run_id}",
                },
            }
        )
    )


_STATUS = {
    "changes_requested": "needs_input",
    "draft": "needs_input",
    "paused": "needs_review",
    "complete": "completed",
    "invalid": "needs_input",
}


def _source_link(thread: RecipeThread) -> dict[str, object] | None:
    """A thread opened from another one links back to its exact source revision."""
    first = thread.items[0].body if thread.items else None
    if isinstance(first, (ContinuedBody, SentToDesignBody)):
        return {"thread_id": first.source_thread_id, "revision": first.source_revision}
    return None


def _last_reason(thread: RecipeThread) -> str | None:
    """Why a run returned to the owner, from its latest recorded status."""
    if thread.status not in {"draft", "failed"}:
        return None
    return next(
        (
            item.body.reason
            for item in reversed(thread.items)
            if isinstance(item.body, StatusBody)
        ),
        None,
    )


def public_thread(thread: RecipeThread) -> PublicThreadView:
    stamp = datetime.fromisoformat(thread.created_at)
    status = (
        thread.terminal_outcome
        if thread.status == "complete" and thread.terminal_outcome is not None
        else thread.status
    )
    return PublicThreadView.model_validate(
        {
            "_id": thread.thread_id,
            "owner_id": thread.owner_id,
            "project_id": thread.project_id,
            "task": LEGACY_TASKS.get(thread.recipe_id, "datamodel"),
            "branch": thread.branch,
            "documents": thread.documents,
            "status": _STATUS.get(status, status),
            "lane": "batch" if thread.batch_id else "interactive",
            "revision": thread.revision,
            "current_draft": None,
            "current_attempt_id": thread.prepared.run_id if thread.prepared else None,
            "last_error": _last_reason(thread),
            "continuation_source": _source_link(thread),
            "created_at": stamp,
            "updated_at": datetime.fromisoformat(thread.updated_at),
            "intent_preview": thread.intent,
        }
    )


async def public_view(
    service: PipelineRuntime, thread: RecipeThread
) -> PublicThreadView:
    view = public_thread(thread)
    latest = await service.store.latest_checkpoint(thread) if thread.prepared else None
    return view.model_copy(
        update={
            "status": _completed_status(thread, latest, service.registry)
            if thread.status == "complete"
            else _STATUS.get(thread.status, thread.status),
            "current_draft": _current_draft(latest, service.registry)
            if latest
            else None,
        }
    )


def _completed_status(
    thread: RecipeThread, checkpoint: Checkpoint | None, registry: StepRegistry
) -> str:
    if thread.status != "complete":
        return _STATUS.get(thread.status, thread.status)
    outcome = thread.terminal_outcome or completion_outcome(checkpoint, registry)
    return _STATUS.get(outcome, outcome)


def _current_draft(
    checkpoint: Checkpoint, registry: StepRegistry
) -> CurrentDraftView | None:
    if checkpoint.result is None:
        return None
    value = registry.codec(checkpoint.result.reference.kind).decode(checkpoint.result)
    reference = (
        value.target
        if isinstance(value, (AcceptedRecord, Decision))
        else checkpoint.result.reference
    )
    origin = reference.origin
    if origin is None:
        return None
    return CurrentDraftView(
        item_id=origin.item_id, revision=origin.draft_revision or checkpoint.ordinal + 1
    )
