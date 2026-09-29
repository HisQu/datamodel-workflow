"""Resolve exact owner-scoped saved stage outputs for a new modelling attempt."""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import cast

from pydantic import Field

from ..content_hash import json_sha256
from ..corpus.models import CorpusReadAccessDenied
from ..generation.modelling_checkpoint import (
    CheckpointResume, ModellingCheckpoint, restore_checkpoint_prefix,
)
from ..generation.modelling_inputs import PreparedModellingRun, evidence_sources, require_prepared_identity
from ..generation.modelling_output import DurableStage, discovered_sources
from ..generation.pipelines import resolve_installed_pipeline
from ..generation.prompts import parse_prompt_set
from ..generation.saved_artifacts import (
    SAVED_ARTIFACT_KINDS, SavedArtifactKind, SavedArtifactOrigin, SavedProposal, SelectedSavedArtifact,
)
from ..generation.stages.modelling import SourceDocument
from ..text_references import DocumentRef, TextSha256
from .modelling_drafts import load_saved_modelling_audit
from .models import FrozenModel, ModellingDraftRef, ThreadScope
from .prepared import CheckFrozenSources, prepared_evidence_documents, prepared_run
from .repository import MongoDocument, ThreadRepository


_PARSER_KIND = {"cq": "cqs", "verify_abox": "verification", "ai_review": "assessment"}


class SavedArtifactSelector(FrozenModel):
    thread_id: str = Field(min_length=1, max_length=120)
    item_id: str = Field(min_length=1, max_length=180)
    stage_id: str = Field(min_length=1, max_length=120)
    sha256: TextSha256


@dataclass(frozen=True)
class ResolvedSavedArtifact:
    """A typed value and its original frozen citation text, ready for preparation."""

    selected: SelectedSavedArtifact
    evidence_sources: tuple[SourceDocument, ...]


def _kind(parser: str) -> str:
    return _PARSER_KIND.get(parser, parser)


def _created_at(item: MongoDocument) -> str | None:
    value = item.get("created_at")
    if not isinstance(value, datetime):
        return None
    return (value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)).isoformat().replace("+00:00", "Z")


async def _verified_checkpoint_prefix(
    repository: ThreadRepository, scope: ThreadScope, item: MongoDocument, branch: str,
    *, through_ordinal: int,
) -> tuple[PreparedModellingRun, tuple[ModellingCheckpoint, ...], CheckpointResume]:
    attempt_id = item["body"].get("run_id")
    attempt = await repository.items.find_one({
        "thread_id": item["thread_id"], "item_id": attempt_id,
        "type": "attempt", "body.prepared.kind": "datamodel",
    })
    if attempt is None:
        raise ValueError("saved checkpoint has no frozen modelling attempt")
    rows = await repository.items.find({
        "thread_id": item["thread_id"], "type": "stage_checkpoint",
        "body.run_id": attempt_id, "body.ordinal": {"$lte": through_ordinal},
    }).sort("sequence", 1).to_list(length=None)
    return await asyncio.to_thread(
        _restore_saved_prefix, attempt, rows, scope.project_id, branch, through_ordinal,
    )


def _restore_saved_prefix(
    attempt: MongoDocument, rows: list[MongoDocument], project_id: str, branch: str,
    through_ordinal: int,
) -> tuple[PreparedModellingRun, tuple[ModellingCheckpoint, ...], CheckpointResume]:
    prepared = prepared_run(attempt["body"]["prepared"])
    if (not isinstance(prepared, PreparedModellingRun)
            or (prepared.inputs.project_id, prepared.inputs.branch) != (project_id, branch)):
        raise ValueError("saved checkpoint is not a modelling stage")
    require_prepared_identity(prepared)
    attempt_id = attempt["item_id"]
    if (not rows or len(rows) != through_ordinal + 1
            or any(row["item_id"] != f"{attempt_id}:checkpoint:{index}"
                   for index, row in enumerate(rows))):
        raise ValueError("saved checkpoint is not an exact durable prefix")
    leaves = tuple(ModellingCheckpoint.model_validate_json(json.dumps(row["body"])) for row in rows)
    prompt = parse_prompt_set(prepared.prompt_yaml)
    stages = resolve_installed_pipeline(prompt, "datamodel")
    restored = restore_checkpoint_prefix(
        prepared, prompt, stages, run_id=attempt_id, leaves=leaves,
    )
    return prepared, leaves, restored


async def _checkpoint_stage(
    repository: ThreadRepository, scope: ThreadScope, item: MongoDocument, branch: str,
) -> tuple[PreparedModellingRun, DurableStage, tuple[DocumentRef, ...], tuple[SourceDocument, ...], str]:
    prepared, leaves, _restored = await _verified_checkpoint_prefix(
        repository, scope, item, branch, through_ordinal=item["body"]["ordinal"],
    )
    stage = _verified_checkpoint_stage(item, leaves)
    references, sources = await asyncio.to_thread(
        _saved_evidence, prepared, tuple(leaf.stage for leaf in leaves),
    )
    return prepared, stage, references, sources, item["body"]["run_id"]


def _verified_checkpoint_stage(
    item: MongoDocument, leaves: tuple[ModellingCheckpoint, ...],
) -> DurableStage:
    ordinal: int = item["body"]["ordinal"]
    attempt_id = item["body"]["run_id"]
    if (ordinal >= len(leaves)
            or leaves[ordinal].run_id != attempt_id
            or leaves[ordinal].checkpoint_sha256 != item["body"]["checkpoint_sha256"]
            or item["item_id"] != f"{attempt_id}:checkpoint:{ordinal}"):
        raise ValueError("saved checkpoint differs from its verified prefix")
    return leaves[ordinal].stage


def _saved_evidence(
    prepared: PreparedModellingRun, stages: tuple[DurableStage, ...],
) -> tuple[tuple[DocumentRef, ...], tuple[SourceDocument, ...]]:
    sources = evidence_sources(prepared.inputs, discovered_sources(prepared, stages))
    references = tuple(dict.fromkeys((
        *prepared_evidence_documents(prepared),
        *(source.document for source in sources),
    )))
    return references, sources


async def resolve_saved_artifact(
    repository: ThreadRepository, scope: ThreadScope, *, branch: str,
    snapshot_sha256: str, primary_sources: tuple[DocumentRef, ...],
    alias: str, kind: SavedArtifactKind, selector: SavedArtifactSelector,
    check_frozen_sources: CheckFrozenSources | None,
) -> ResolvedSavedArtifact:
    """Freeze one original producer, with its original bytes and current source grant."""
    if check_frozen_sources is None:
        raise CorpusReadAccessDenied("current corpus check is unavailable")
    thread = await repository.get(selector.thread_id, scope)
    if thread["task"] != "datamodel" or thread["branch"] != branch:
        raise ValueError("saved artifact belongs to another task or branch")
    await repository.recover_item(selector.thread_id, scope)
    item = await repository.items.find_one({
        "thread_id": selector.thread_id, "item_id": selector.item_id,
        "type": {"$in": ["draft", "stage_checkpoint"]},
    })
    if item is None:
        raise LookupError("selected saved artifact not found")
    if item["type"] == "draft":
        loaded = await load_saved_modelling_audit(
            repository, scope, ModellingDraftRef(
                model_thread_id=selector.thread_id, draft_item_id=selector.item_id,
                draft_revision=item["body"]["revision"],
            ), branch,
        )
        prepared, output = loaded.prepared, loaded.output
        stage_index = next((index for index, stage in enumerate(output.stages)
                            if stage.stage_id == selector.stage_id), None)
        if stage_index is None:
            raise ValueError("saved draft does not contain the selected stage")
        stage = output.stages[stage_index]
        references, sources = await asyncio.to_thread(
            _saved_evidence, prepared, output.stages[:stage_index + 1],
        )
        attempt_id = loaded.attempt["item_id"]
        draft_revision = item["body"]["revision"]
    else:
        prepared, stage, references, sources, attempt_id = await _checkpoint_stage(
            repository, scope, item, branch,
        )
        draft_revision = None
    if (prepared.inputs.snapshot.closure_sha256 != snapshot_sha256
            or tuple(source.document for source in prepared.inputs.sources) != primary_sources):
        raise ValueError("saved artifact differs from selected snapshot or exact primary sources")
    if (stage is None or stage.stage_id != selector.stage_id
            or not stage.report.valid or stage.proposal is None
            or _kind(stage.proposal_kind or "") != kind):
        raise ValueError("saved stage does not provide the selected valid artifact kind")
    proposal = cast(SavedProposal, stage.proposal)
    actual_hash = json_sha256(proposal.model_dump(mode="json"))
    if actual_hash != selector.sha256:
        raise ValueError("saved artifact differs from its selected content hash")
    await check_frozen_sources(repository, scope, references)
    selected = SelectedSavedArtifact(
        alias=alias, kind=kind,
        origin=SavedArtifactOrigin(
            thread_id=selector.thread_id, attempt_id=attempt_id,
            item_id=selector.item_id, stage_id=selector.stage_id,
            sha256=actual_hash, draft_revision=draft_revision,
            created_at=_created_at(item),
        ), proposal=proposal, evidence_documents=references,
    )
    return ResolvedSavedArtifact(selected=selected, evidence_sources=sources)


async def saved_artifact_candidates(
    repository: ThreadRepository, scope: ThreadScope, thread_id: str, *,
    branch: str, kind: SavedArtifactKind | None, after_sequence: int, limit: int,
) -> dict[str, object]:
    """Page exact successful stage identities from one authorized source thread."""
    thread = await repository.get(thread_id, scope)
    if thread["task"] != "datamodel" or thread["branch"] != branch:
        raise ValueError("saved artifact source belongs to another task or branch")
    await repository.recover_item(thread_id, scope)
    rows = await repository.items.find({
        "thread_id": thread_id, "sequence": {"$gt": after_sequence},
        "type": {"$in": ["draft", "stage_checkpoint"]},
    }).sort("sequence", 1).limit(limit + 1).to_list(limit + 1)
    page = rows[:limit]
    candidates: list[dict[str, object]] = []
    max_checkpoint: dict[str, MongoDocument] = {}
    for item in page:
        if item["type"] == "stage_checkpoint":
            attempt_id = item["body"]["run_id"]
            if (attempt_id not in max_checkpoint or item["body"]["ordinal"]
                    > max_checkpoint[attempt_id]["body"]["ordinal"]):
                max_checkpoint[attempt_id] = item
    verified_prefixes = {
        attempt_id: await _verified_checkpoint_prefix(
            repository, scope, item, branch, through_ordinal=item["body"]["ordinal"],
        ) for attempt_id, item in max_checkpoint.items()
    }
    for item in page:
        if item["type"] == "draft":
            loaded = await load_saved_modelling_audit(
                repository, scope, ModellingDraftRef(
                    model_thread_id=thread_id, draft_item_id=item["item_id"],
                    draft_revision=item["body"]["revision"],
                ), branch,
            )
            stages = loaded.output.stages
        else:
            _, leaves, _ = verified_prefixes[item["body"]["run_id"]]
            stages = (_verified_checkpoint_stage(item, leaves),)
        for stage in stages:
            if (stage is None or not stage.report.valid or stage.proposal is None
                    or _kind(stage.proposal_kind or "") not in SAVED_ARTIFACT_KINDS
                    or kind is not None and _kind(stage.proposal_kind or "") != kind):
                continue
            candidates.append({
                "selector": SavedArtifactSelector(
                    thread_id=thread_id, item_id=item["item_id"],
                    stage_id=stage.stage_id,
                    sha256=json_sha256(stage.proposal.model_dump(mode="json")),
                ).model_dump(mode="json"),
                "kind": _kind(stage.proposal_kind or ""), "source_type": item["type"],
                **({"created_at": at} if (at := _created_at(item)) is not None else {}),
                **({"draft_revision": item["body"]["revision"]} if item["type"] == "draft" else {}),
                "summary": f"{_kind(stage.proposal_kind or '')}: {stage.stage_id}",
            })
    return {"items": candidates,
            "next_after_sequence": page[-1]["sequence"] if len(rows) > limit else None}
