"""Owner-scoped lookup of one exact saved modelling draft and frozen attempt."""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from typing import Any

from ..content_hash import json_sha256
from ..corpus.models import CorpusReadAccessDenied
from ..generation.modelling import PreparedModellingRun
from ..generation.modelling_checkpoint import expected_proposal_kind
from ..generation.modelling_inputs import require_prepared_identity
from ..generation.modelling_output import (
    ModellingOutput, SelectedProposals, discovered_documents, selected_proposals,
)
from ..generation.modelling_render import modelling_execution_units
from ..generation.pipelines import resolve_installed_pipeline
from ..generation.prompts import parse_prompt_set
from ..text_references import DocumentRef
from .models import ModellingDraftRef, ThreadScope
from .prepared import CheckFrozenSources, prepared_evidence_documents, prepared_run
from .repository import MongoDocument, ThreadConflict, ThreadRepository


@dataclass(frozen=True)
class SavedModellingDraft:
    thread: MongoDocument
    draft: MongoDocument
    attempt: MongoDocument
    prepared: PreparedModellingRun
    output: ModellingOutput


def verified_saved_output(
    attempt: MongoDocument, draft: MongoDocument, *, project_id: str, branch: str,
) -> tuple[PreparedModellingRun, ModellingOutput]:
    """Decode one frozen attempt/result pair independently of current source access."""
    if draft["body"]["attempt_id"] != attempt["item_id"]:
        raise ValueError("selected modelling draft differs from its frozen attempt")
    prepared = prepared_run(attempt["body"]["prepared"])
    if not isinstance(prepared, PreparedModellingRun) or (
        prepared.inputs.project_id != project_id or prepared.inputs.branch != branch
    ):
        raise ValueError("selected modelling attempt belongs to another project or branch")
    require_prepared_identity(prepared)
    output = ModellingOutput.model_validate_json(json.dumps(draft["body"]["content"]))
    if output.input_sha256 != prepared.input_sha256 or output.prompt_sha256 != prepared.prompt_sha256:
        raise ValueError("selected modelling draft differs from its frozen attempt")
    stages = resolve_installed_pipeline(parse_prompt_set(prepared.prompt_yaml), "datamodel")
    units = modelling_execution_units(prepared, stages)
    if len(output.stages) > len(units) or any(
        (result.stage_id, result.source_id) != (stage.id, source_id)
        or result.proposal_kind is not None
        and result.proposal_kind != expected_proposal_kind(stage)
        for result, (stage, source_id) in zip(output.stages, units, strict=False)
    ):
        raise ValueError("selected modelling draft stages differ from the frozen recipe")
    return prepared, output


async def load_saved_modelling_audit(
    repository: ThreadRepository, scope: ThreadScope, draft: ModellingDraftRef,
    branch: str | None,
) -> SavedModellingDraft:
    """Verify one owner's immutable saved output for historical inspection."""
    thread = await repository.get(draft.model_thread_id, scope)
    if (thread["task"] != "datamodel"
            or (branch is not None and thread["branch"] != branch)):
        raise ThreadConflict("selected modelling draft belongs to another task or branch", thread)
    selected_branch = thread["branch"]
    await repository.recover_item(draft.model_thread_id, scope)
    item = await repository.items.find_one({
        "thread_id": draft.model_thread_id, "item_id": draft.draft_item_id,
        "type": "draft", "body.revision": draft.draft_revision,
    })
    if item is None:
        raise LookupError("selected modelling draft not found")
    attempt = await repository.items.find_one({
        "thread_id": draft.model_thread_id, "item_id": item["body"]["attempt_id"],
        "type": "attempt", "body.prepared.kind": "datamodel",
    })
    if attempt is None:
        raise ValueError("selected modelling draft has no frozen attempt")
    prepared, output = await asyncio.to_thread(
        verified_saved_output, attempt, item,
        project_id=scope.project_id, branch=selected_branch,
    )
    return SavedModellingDraft(thread, item, attempt, prepared, output)


async def load_saved_modelling_draft(
    repository: ThreadRepository, scope: ThreadScope, draft: ModellingDraftRef,
    branch: str | None,
    *, check_frozen_sources: CheckFrozenSources | None = None,
) -> SavedModellingDraft:
    """Recheck current source access before new processing or promotion."""
    saved = await load_saved_modelling_audit(repository, scope, draft, branch)
    await require_draft_sources(repository, scope, saved.prepared, saved.output,
                                check_frozen_sources)
    return saved


async def require_draft_sources(
    repository: ThreadRepository, scope: ThreadScope, prepared: PreparedModellingRun,
    output: ModellingOutput, check_frozen_sources: CheckFrozenSources | None,
) -> None:
    """Recheck all exact evidence before promoting a saved modelling proposal."""
    references = draft_evidence_documents(prepared, output)
    if check_frozen_sources is None:
        if (prepared.inputs.corpus_search_policy is not None
                or prepared.inputs.selected_artifacts):
            raise CorpusReadAccessDenied("current corpus check is unavailable")
        return
    await check_frozen_sources(repository, scope, references)


def draft_evidence_documents(
    prepared: PreparedModellingRun, output: ModellingOutput,
) -> tuple[DocumentRef, ...]:
    """All frozen exact revisions a saved proposal can carry into new work."""
    references = tuple(dict.fromkeys((
        *prepared_evidence_documents(prepared), *discovered_documents(prepared, output.stages),
    )))
    corpus_id = prepared.inputs.sources[0].document.corpus_id
    if any((reference.project_id, reference.corpus_id) !=
           (prepared.inputs.project_id, corpus_id) for reference in references):
        raise ValueError("saved modelling evidence is outside the prepared corpus")
    return references


@dataclass(frozen=True)
class ReviewedModelOutput:
    thread: MongoDocument
    draft: MongoDocument
    review: MongoDocument
    prepared: PreparedModellingRun
    output: ModellingOutput
    selected: SelectedProposals
    output_sha256: str
    evidence_documents: tuple[DocumentRef, ...]


async def reviewed_model_output(
    repository: ThreadRepository, thread_id: str, scope: ThreadScope, *,
    draft_item_id: str, draft_revision: int,
    expected_revision: int | None = None,
    check_frozen_sources: CheckFrozenSources | None = None,
) -> ReviewedModelOutput:
    """Resolve the current immutable draft and its exact owner review receipt."""
    loaded = await load_saved_modelling_draft(
        repository, scope,
        ModellingDraftRef(model_thread_id=thread_id, draft_item_id=draft_item_id,
                          draft_revision=draft_revision),
        None, check_frozen_sources=check_frozen_sources,
    )
    thread, draft = loaded.thread, loaded.draft
    prepared, output = loaded.prepared, loaded.output
    current = {"item_id": draft_item_id, "revision": draft_revision}
    if (thread.get("status") != "accepted" or thread.get("current_draft") != current
            or (expected_revision is not None and thread["revision"] != expected_revision)):
        raise ThreadConflict("reviewed model requires the current owner draft", thread)
    if draft.get("body", {}).get("attempt_id") != thread.get("current_attempt_id"):
        raise ThreadConflict("reviewed draft belongs to another modelling attempt", thread)
    review = await repository.items.find_one({
        "thread_id": thread_id, "type": "model_review",
        "body.draft_item_id": draft_item_id,
        "body.draft_revision": draft_revision,
        "body.decision": "reviewed",
        "body.reviewer_id": scope.owner_id,
    })
    if review is None:
        raise ThreadConflict("current draft has no exact owner model review", thread)
    content: dict[str, Any] = draft["body"]["content"]
    output_sha256 = json_sha256(content)
    body = review["body"]
    if (body.get("input_sha256") != prepared.input_sha256
            or body.get("prompt_sha256") != prepared.prompt_sha256
            or (body.get("output_sha256") is not None
                and body["output_sha256"] != output_sha256)):
        raise ThreadConflict("model review does not bind the saved output", thread)
    if output.kind != "datamodel" or output.report.valid is not True:
        raise ThreadConflict("reviewed model output is not valid", thread)
    selected = selected_proposals(prepared, output)
    if selected.plan is None or selected.model is None or selected.model_stage is None:
        raise ThreadConflict("reviewed draft lacks a valid terminal model", thread)
    return ReviewedModelOutput(
        thread, draft, review, prepared, output, selected, output_sha256,
        draft_evidence_documents(prepared, output),
    )
