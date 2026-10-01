"""Owner corrections to a saved terminal model without another provider call."""

from __future__ import annotations

from datamodel_workflow.core.execution import BoundedExecutor

from ..generation.modelling_inputs import prepared_workflow
from datamodel_workflow.core.errors import InvalidRequest

import asyncio
import json
from dataclasses import dataclass, replace
from typing import Literal

from pydantic import ValidationError

from datamodel_workflow.core.content_hash import json_sha256
from ..generation.modelling_checks import check_candidate
from ..generation.modelling_inputs import evidence_sources
from ..generation.modelling_output import (
    MAX_DURABLE_OUTPUT_BYTES,
    bound_model_plan,
    discovered_sources,
    durable_stage,
    restore_durable_stage,
)
from ..generation.pipelines import terminal_model_stage_ids
from ..generation.stages.modelling import ModelProposal, PlanProposal
from .modelling_drafts import draft_evidence_documents, load_saved_modelling_draft
from datamodel_workflow.threads.models import Draft, HumanModelEdit, ModellingDraftRef
from datamodel_workflow.core.scopes import ThreadScope
from .prepared import CheckFrozenSources
from .records import ThreadRecord
from .repository import ThreadConflict
from .service import ThreadService


@dataclass(frozen=True)
class ModelRdfEdit:
    """Replacement RDF text for a human correction of one terminal model."""

    tbox: str
    abox: str
    shapes: str


async def revise_terminal_model(
    service: ThreadService,
    scope: ThreadScope,
    draft: ModellingDraftRef,
    *,
    expected_revision: int,
    edit: ModelRdfEdit,
    check_frozen_sources: CheckFrozenSources | None,
    bounded_executor: BoundedExecutor,
) -> ThreadRecord:
    """Recheck edited RDF against the exact saved attempt and append a new draft."""
    thread_id, draft_item_id, draft_revision = (
        draft.model_thread_id,
        draft.draft_item_id,
        draft.draft_revision,
    )
    repository = service.repository
    await repository.recover_item(thread_id, scope)
    thread = await repository.get(thread_id, scope)
    if (
        thread.revision != expected_revision
        or thread.task != "datamodel"
        or not thread.is_current_draft(draft_item_id, draft_revision)
        or thread.status not in {"needs_input", "needs_review"}
        or thread.pending_stage_review is not None
    ):
        raise ThreadConflict(
            "edit must select the current open modelling draft", thread
        )
    loaded = await load_saved_modelling_draft(
        repository,
        scope,
        draft,
        thread.branch,
        check_frozen_sources=check_frozen_sources,
    )
    if loaded.draft.body.attempt_id != thread.current_attempt_id:
        raise ThreadConflict("draft belongs to another modelling attempt", thread)
    prepared, output = loaded.prepared, loaded.output
    if output.kind != "datamodel":
        raise ThreadConflict("only a terminal full model can be edited here", thread)
    plan_id, model_id = terminal_model_stage_ids(prepared_workflow(prepared))
    if (
        output.selected_plan_stage_id != plan_id
        or output.selected_model_stage_id != model_id
        or not output.stages
        or output.stages[-1].stage_id != model_id
    ):
        raise ThreadConflict("draft has no frozen terminal full model", thread)
    model_stage = output.stages[-1]
    plan = bound_model_plan(prepared, output)
    if not isinstance(plan, PlanProposal) or not isinstance(
        model_stage.proposal, ModelProposal
    ):
        raise ThreadConflict("draft has no editable plan and terminal model", thread)

    original = model_stage.proposal
    fields: tuple[tuple[Literal["tbox", "abox", "shapes"], str], ...] = (
        ("tbox", edit.tbox),
        ("abox", edit.abox),
        ("shapes", edit.shapes),
    )
    changed = tuple(
        field for field, value in fields if getattr(original, field) != value
    )
    if not changed:
        raise InvalidRequest(
            "model correction contains no RDF changes",
            code="thread.correction.rdf_changes_missing",
        )
    model = original.model_copy(
        update={"tbox": edit.tbox, "abox": edit.abox, "shapes": edit.shapes}
    )
    # model_copy does not validate updates; enforce all ModelProposal bounds before checking.
    try:
        model = ModelProposal.model_validate_json(model.model_dump_json())
    except ValidationError:
        raise InvalidRequest(
            "The edited model exceeds the supported proposal bounds.",
            code="thread.correction.proposal_limit",
        ) from None
    inputs = prepared.inputs
    discovered = discovered_sources(prepared, output.stages)
    checked = await asyncio.to_thread(
        check_candidate,
        plan,
        model,
        base=inputs.target.base,
        sources=evidence_sources(inputs, discovered),
        target_module_id=inputs.target.target_module_id,
        edit=inputs.target.edit,
        shape_modules=inputs.target.shape_modules,
        evidence_requirements=inputs.instruction.evidence,
        bounded_executor=bounded_executor,
    )
    prior_result = restore_durable_stage(
        model_stage, max_triples=inputs.target.base.policy.max_triples
    )
    revised_stage = durable_stage(
        replace(
            prior_result,
            proposal=model,
            report=checked.report,
            candidate=checked,
        )
    )
    revised_output = output.model_copy(
        update={
            "status": "proposed" if checked.report.valid else "needs_review",
            "report": checked.report,
            "stages": (*output.stages[:-1], revised_stage),
        }
    )
    content = revised_output.model_dump(mode="json")
    if (
        len(json.dumps(content, ensure_ascii=False).encode("utf-8"))
        > MAX_DURABLE_OUTPUT_BYTES
    ):
        raise InvalidRequest(
            "durable modelling output exceeds 8 MB",
            code="thread.correction.output_limit",
        )
    await repository.add_draft(
        thread_id,
        scope,
        Draft(
            attempt_id=loaded.draft.body.attempt_id,
            revision=draft_revision + 1,
            content=content,
            human_model_edit=HumanModelEdit(
                parent_draft_item_id=draft_item_id,
                parent_draft_revision=draft_revision,
                parent_output_sha256=json_sha256(
                    loaded.draft.body.content.model_dump(
                        mode="json", exclude_unset=True
                    )
                ),
                editor_id=scope.owner_id,
                evidence_documents=draft_evidence_documents(prepared, output),
                changed_fields=changed,
            ),
        ),
        expected_revision,
        review_status="needs_review" if checked.report.valid else "needs_input",
    )
    return await repository.get(thread_id, scope)
