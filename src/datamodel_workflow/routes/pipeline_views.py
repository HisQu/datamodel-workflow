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
)
from .thread_responses import CurrentDraftView, PublicThreadView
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
                "section_spans": [
                    (segment.start, segment.end)
                    for source in prepared.documents
                    for segment in source.segments
                ],
                "status": "valid" if checkpoint.report.valid else "needs_review",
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
                    "transcript": [],
                    "usage_by_call": [
                        item.model_dump(mode="json")
                        for item in checkpoint.usage_by_call
                    ],
                    "sampling_by_call": [
                        item.model_dump(mode="json") if item is not None else None
                        for item in checkpoint.sampling_by_call
                    ],
                    "rounds": [],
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
            stages=(stage,),
            assistant_messages=(),
            selected_model_stage_id=checkpoint.step_id,
            selected_plan_stage_id=checkpoint.step_id,
            selected_cq_stage_id=checkpoint.step_id,
            selected_artifact_stage_id=checkpoint.step_id,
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
                "candidate_sha256": prepared.recipe_sha256,
                "run_input_sha256": prepared.input_sha256,
                "proposal": value.model_dump(mode="json"),
                "report": checkpoint.report.model_dump(mode="json"),
                "checker_report": None,
                "unassessed_cqs": [],
                "interpretation_present": False,
                "turns": [],
            }
        )
    )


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
    prepared = await service.store.prepared_for(thread) if thread.prepared else None
    checkpoints = await service.store.checkpoints(thread) if prepared else ()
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
        if (
            isinstance(body, CheckpointBody)
            and prepared is not None
            and body.run_id == prepared.run_id
        ):
            checkpoint = next(
                (value for value in checkpoints if value.ordinal == body.ordinal), None
            )
            if (
                checkpoint is not None
                and checkpoint.result is not None
                and checkpoint.result.reference.kind in DISPLAYS
            ):
                decoded = service.registry.codec(
                    checkpoint.result.reference.kind
                ).decode(checkpoint.result)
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


_STATUS = {
    "draft": "needs_input",
    "paused": "needs_review",
    "complete": "accepted",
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
    return PublicThreadView.model_validate(
        {
            "_id": thread.thread_id,
            "owner_id": thread.owner_id,
            "project_id": thread.project_id,
            "task": LEGACY_TASKS.get(thread.recipe_id, "datamodel"),
            "branch": thread.branch,
            "documents": thread.documents,
            "status": _STATUS.get(thread.status, thread.status),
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
    items = await displayed_items(service, thread)
    drafts = [item.root for item in items if item.root.type == "draft"]
    return view.model_copy(
        update={
            "current_draft": CurrentDraftView(
                item_id=drafts[-1].item_id, revision=drafts[-1].body.revision
            )
            if drafts
            else None
        }
    )
