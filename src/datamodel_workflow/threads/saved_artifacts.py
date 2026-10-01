"""Resolve exact owner-scoped saved stage outputs for a new modelling attempt."""

from __future__ import annotations

from ..generation.modelling_inputs import prepared_prompt_set
from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
    stored_data_errors,
)

import asyncio
import json
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC
from typing import cast

from datamodel_workflow.core.content_hash import json_sha256
from ..corpus.models import CorpusReadAccessDenied
from ..generation.modelling_checkpoint import (
    CheckpointResume,
    ModellingCheckpoint,
    restore_checkpoint_prefix,
)
from ..generation.modelling_inputs import (
    PreparedModellingRun,
    evidence_sources,
    require_prepared_identity,
)
from ..generation.modelling_output import DurableStage, discovered_sources
from datamodel_workflow.generation.saved_artifacts import (
    AnnotationCollection,
    SavedProposal,
    SelectedSavedArtifact,
    saved_artifact_kind,
    saved_proposal_kind,
    SavedArtifactSelector as SavedArtifactSelector,
)
from datamodel_workflow.core.result_kinds import SAVED_ARTIFACT_KINDS, SavedArtifactKind
from datamodel_workflow.core.artifacts import SavedArtifactOrigin
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.core.text_references import DocumentRef
from .modelling_drafts import (
    load_saved_modelling_audit,
    processing_prepared,
    reusable_stage_proposal,
    verified_reusable_stage,
)
from datamodel_workflow.threads.models import ModellingDraftRef
from datamodel_workflow.core.scopes import ThreadScope
from .prepared import CheckFrozenSources, prepared_evidence_documents, PreparedWork
from .repository import ThreadRepository
from .records import AttemptItem, StageCheckpointItem, ThreadItemRecord


@dataclass(frozen=True)
class ResolvedSavedArtifact:
    """A typed value and its original frozen citation text, ready for preparation."""

    selected: SelectedSavedArtifact
    evidence_sources: tuple[SourceDocument, ...]


def _created_at(item: ThreadItemRecord) -> str | None:
    value = item.created_at
    if value is None:
        return None
    return (
        (value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC))
        .isoformat()
        .replace("+00:00", "Z")
    )


async def _verified_checkpoint_prefix(
    repository: ThreadRepository,
    scope: ThreadScope,
    item: StageCheckpointItem,
    branch: str,
    *,
    through_ordinal: int,
) -> tuple[PreparedModellingRun, tuple[ModellingCheckpoint, ...], CheckpointResume]:
    attempt_id = item.body.run_id
    thread = await repository.get(item.thread_id, scope)
    attempt = await repository.item_for(thread, attempt_id)
    if attempt is None or attempt.type != "attempt":
        raise IntegrityViolation("saved checkpoint has no frozen modelling attempt")
    prepared = await repository.prepared_for(thread, attempt_id)
    rows = await repository.checkpoint_items(
        thread, attempt_id, through_ordinal=through_ordinal
    )
    return await asyncio.to_thread(
        _restore_saved_prefix,
        prepared,
        attempt,
        rows,
        scope.project_id,
        branch,
        through_ordinal,
    )


def _restore_saved_prefix(
    prepared: PreparedWork,
    attempt: AttemptItem,
    rows: list[StageCheckpointItem],
    project_id: str,
    branch: str,
    through_ordinal: int,
) -> tuple[PreparedModellingRun, tuple[ModellingCheckpoint, ...], CheckpointResume]:
    if isinstance(prepared, PreparedModellingRun):
        prepared_prompt_set(prepared)
    with stored_data_errors():
        if not isinstance(prepared, PreparedModellingRun) or (
            prepared.inputs.scope.project_id,
            prepared.inputs.scope.branch,
        ) != (project_id, branch):
            raise IntegrityViolation("saved checkpoint is not a modelling stage")
        require_prepared_identity(prepared)
        attempt_id = attempt.item_id
        if (
            not rows
            or len(rows) != through_ordinal + 1
            or any(
                row.item_id != f"{attempt_id}:checkpoint:{index}"
                for index, row in enumerate(rows)
            )
        ):
            raise IntegrityViolation("saved checkpoint is not an exact durable prefix")
        leaves = tuple(row.body for row in rows)
        prompt = prepared_prompt_set(prepared)
        stages = prompt.stages
        restored = restore_checkpoint_prefix(
            prepared,
            prompt,
            stages,
            run_id=attempt_id,
            leaves=leaves,
        )
        return prepared, leaves, restored


async def _checkpoint_stage(
    repository: ThreadRepository,
    scope: ThreadScope,
    item: StageCheckpointItem,
    branch: str,
) -> tuple[
    PreparedModellingRun,
    DurableStage,
    SavedProposal,
    tuple[DocumentRef, ...],
    tuple[SourceDocument, ...],
    str,
]:
    prepared, leaves, restored = await _verified_checkpoint_prefix(
        repository,
        scope,
        item,
        branch,
        through_ordinal=item.body.ordinal,
    )
    stage = _verified_checkpoint_stage(item, leaves)
    proposal = _checkpoint_proposal(prepared, leaves, item.body.ordinal, restored)
    references, sources = await asyncio.to_thread(
        _saved_evidence,
        prepared,
        tuple(leaf.stage for leaf in leaves),
    )
    return prepared, stage, proposal, references, sources, item.body.run_id


def _checkpoint_proposal(
    prepared: PreparedModellingRun,
    leaves: tuple[ModellingCheckpoint, ...],
    ordinal: int,
    restored: CheckpointResume,
) -> SavedProposal:
    stage = leaves[ordinal].stage
    index, proposal = reusable_stage_proposal(
        prepared,
        tuple(leaf.stage for leaf in leaves[: ordinal + 1]),
        stage.stage_id,
        expected_kinds={stage.proposal_kind or ""},
    )
    if index != ordinal:
        raise InvalidRequest(
            "select the checkpoint completing the annotation stage",
            code="thread.saved_artifact.annotation_checkpoint_incomplete",
        )
    if isinstance(proposal, AnnotationCollection):
        # Replay already constructs the exact collection consumed by later stages.
        return AnnotationCollection.model_validate_json(
            json.dumps(restored.artifacts[stage.stage_id])
        )
    return proposal


def _verified_checkpoint_stage(
    item: StageCheckpointItem,
    leaves: tuple[ModellingCheckpoint, ...],
) -> DurableStage:
    with stored_data_errors():
        ordinal: int = item.body.ordinal
        attempt_id = item.body.run_id
        if (
            ordinal >= len(leaves)
            or leaves[ordinal].run_id != attempt_id
            or leaves[ordinal].checkpoint_sha256 != item.body.checkpoint_sha256
            or item.item_id != f"{attempt_id}:checkpoint:{ordinal}"
        ):
            raise IntegrityViolation(
                "saved checkpoint differs from its verified prefix"
            )
        return leaves[ordinal].stage


def _saved_evidence(
    prepared: PreparedModellingRun,
    stages: tuple[DurableStage, ...],
) -> tuple[tuple[DocumentRef, ...], tuple[SourceDocument, ...]]:
    with stored_data_errors():
        sources = evidence_sources(
            prepared.inputs, discovered_sources(prepared, stages)
        )
        references = tuple(
            dict.fromkeys(
                (
                    *prepared_evidence_documents(prepared),
                    *(source.document for source in sources),
                )
            )
        )
        return references, sources


@dataclass(frozen=True)
class LoadedSavedArtifact:
    """Verified private producer facts, independent of the consuming use case."""

    prepared: PreparedModellingRun
    kind: SavedArtifactKind
    proposal: SavedProposal
    origin: SavedArtifactOrigin
    evidence_documents: tuple[DocumentRef, ...]
    evidence_sources: tuple[SourceDocument, ...]


async def load_saved_artifact(
    repository: ThreadRepository,
    scope: ThreadScope,
    *,
    branch: str,
    selector: SavedArtifactSelector,
    expected_kinds: frozenset[SavedArtifactKind],
    check_frozen_sources: CheckFrozenSources | None,
) -> LoadedSavedArtifact:
    """Read an exact successful stage and recheck its private source access."""
    if check_frozen_sources is None:
        raise CorpusReadAccessDenied("current corpus check is unavailable")
    thread = await repository.get(selector.thread_id, scope)
    if thread.task != "datamodel" or thread.branch != branch:
        raise InvalidRequest(
            "saved artifact belongs to another task or branch",
            code="thread.saved_artifact.scope_mismatch",
        )
    await repository.recover_item(selector.thread_id, scope)
    item = await repository.item_for(thread, selector.item_id)
    if item is None or item.type not in {"draft", "stage_checkpoint"}:
        raise ResourceNotFound("selected saved artifact not found")
    if item.type == "draft":
        loaded = await load_saved_modelling_audit(
            repository,
            scope,
            ModellingDraftRef(
                model_thread_id=selector.thread_id,
                draft_item_id=selector.item_id,
                draft_revision=item.body.revision,
            ),
            branch,
        )
        prepared, output = processing_prepared(loaded), loaded.output
        verified = await asyncio.to_thread(
            verified_reusable_stage,
            prepared,
            output,
            selector.stage_id,
            expected_kinds={saved_proposal_kind(kind) for kind in expected_kinds},
        )
        stage, references, sources = (
            verified.stage,
            verified.evidence_documents,
            verified.evidence_sources,
        )
        proposal = verified.proposal
        attempt_id = loaded.attempt.item_id
        draft_revision = item.body.revision
    else:
        (
            prepared,
            stage,
            proposal,
            references,
            sources,
            attempt_id,
        ) = await _checkpoint_stage(
            repository,
            scope,
            item,
            branch,
        )
        if (
            stage.stage_id != selector.stage_id
            or not stage.report.valid
            or stage.proposal is None
            or saved_artifact_kind(stage.proposal_kind or "") not in expected_kinds
        ):
            raise InvalidRequest(
                "saved stage does not provide the selected valid artifact kind",
                code="thread.saved_artifact.kind_invalid",
            )
        draft_revision = None
    actual_hash = json_sha256(proposal.model_dump(mode="json"))
    if actual_hash != selector.sha256:
        raise InvalidRequest(
            "saved artifact differs from its selected content hash",
            code="thread.saved_artifact.hash_mismatch",
        )
    await check_frozen_sources(repository, scope, references)
    return LoadedSavedArtifact(
        prepared=prepared,
        kind=cast(SavedArtifactKind, saved_artifact_kind(stage.proposal_kind or "")),
        proposal=proposal,
        origin=SavedArtifactOrigin(
            thread_id=selector.thread_id,
            attempt_id=attempt_id,
            item_id=selector.item_id,
            stage_id=selector.stage_id,
            sha256=actual_hash,
            draft_revision=draft_revision,
            created_at=_created_at(item),
        ),
        evidence_documents=references,
        evidence_sources=sources,
    )


@dataclass(frozen=True)
class SavedArtifactContext:
    """Exact consumer source scope and snapshot against which reuse is checked."""

    branch: str
    snapshot_sha256: str
    primary_sources: tuple[DocumentRef, ...]


async def resolve_saved_artifact(
    repository: ThreadRepository,
    scope: ThreadScope,
    context: SavedArtifactContext,
    *,
    alias: str,
    kind: SavedArtifactKind,
    selector: SavedArtifactSelector,
    check_frozen_sources: CheckFrozenSources | None,
) -> ResolvedSavedArtifact:
    """Bind a verified producer only to a compatible snapshot and primary sources."""
    loaded = await load_saved_artifact(
        repository,
        scope,
        branch=context.branch,
        selector=selector,
        expected_kinds=frozenset({kind}),
        check_frozen_sources=check_frozen_sources,
    )
    if loaded.prepared.inputs.scope.snapshot.closure_sha256 != context.snapshot_sha256:
        raise InvalidRequest(
            "saved artifact differs from selected snapshot",
            code="thread.saved_artifact.snapshot_mismatch",
        )
    if (
        tuple(source.document for source in loaded.prepared.inputs.evidence.sources)
        != context.primary_sources
    ):
        raise InvalidRequest(
            "saved artifact differs from exact primary sources",
            code="thread.saved_artifact.source_mismatch",
        )
    return ResolvedSavedArtifact(
        selected=SelectedSavedArtifact(
            alias=alias,
            kind=kind,
            origin=loaded.origin,
            proposal=loaded.proposal,
            evidence_documents=loaded.evidence_documents,
        ),
        evidence_sources=loaded.evidence_sources,
    )


async def _verified_page_prefixes(
    repository: ThreadRepository,
    scope: ThreadScope,
    page: Sequence[ThreadItemRecord],
    branch: str,
) -> dict[
    str, tuple[PreparedModellingRun, tuple[ModellingCheckpoint, ...], CheckpointResume]
]:
    """Verify each attempt once through its last checkpoint on this candidate page."""
    max_checkpoint: dict[str, StageCheckpointItem] = {}
    for item in page:
        if item.type == "stage_checkpoint":
            attempt_id = item.body.run_id
            if (
                attempt_id not in max_checkpoint
                or item.body.ordinal > max_checkpoint[attempt_id].body.ordinal
            ):
                max_checkpoint[attempt_id] = item
    verified_prefixes = {}
    for attempt_id, item in max_checkpoint.items():
        verified_prefixes[attempt_id] = await _verified_checkpoint_prefix(
            repository,
            scope,
            item,
            branch,
            through_ordinal=item.body.ordinal,
        )
    return verified_prefixes


async def saved_artifact_candidates(
    repository: ThreadRepository,
    scope: ThreadScope,
    thread_id: str,
    *,
    branch: str,
    kind: SavedArtifactKind | None,
    after_sequence: int,
    limit: int,
) -> dict[str, object]:
    """Page exact successful stage identities from one authorized source thread."""
    thread = await repository.get(thread_id, scope)
    if thread.task != "datamodel" or thread.branch != branch:
        raise InvalidRequest(
            "saved artifact source belongs to another task or branch",
            code="thread.saved_artifact.scope_mismatch",
        )
    await repository.recover_item(thread_id, scope)
    rows = await repository.saved_artifact_items(
        thread, after_sequence=after_sequence, limit=limit
    )
    page = rows[:limit]
    candidates: list[dict[str, object]] = []
    verified_prefixes = await _verified_page_prefixes(repository, scope, page, branch)
    for item in page:
        if item.type == "draft":
            loaded = await load_saved_modelling_audit(
                repository,
                scope,
                ModellingDraftRef(
                    model_thread_id=thread_id,
                    draft_item_id=item.item_id,
                    draft_revision=item.body.revision,
                ),
                branch,
            )
            try:
                prepared = processing_prepared(loaded)
            except InvalidRequest:
                continue
            stages = loaded.output.stages
            stage_ids = tuple(dict.fromkeys(stage.stage_id for stage in stages))
            proposals = []
            for stage_id in stage_ids:
                try:
                    index, proposal = reusable_stage_proposal(
                        prepared,
                        stages,
                        stage_id,
                        expected_kinds={
                            saved_proposal_kind(value) for value in SAVED_ARTIFACT_KINDS
                        },
                    )
                except InvalidRequest:
                    continue
                proposals.append((stages[index], proposal))
        elif item.type == "stage_checkpoint":
            if item.body.run_id not in verified_prefixes:
                continue
            prepared, leaves, restored = verified_prefixes[item.body.run_id]
            stage = _verified_checkpoint_stage(item, leaves)
            try:
                proposal = _checkpoint_proposal(
                    prepared, leaves, item.body.ordinal, restored
                )
            except InvalidRequest:
                continue
            proposals = [(stage, proposal)]
        else:
            raise IntegrityViolation(
                "saved artifact query returned an unexpected item type"
            )
        for stage, proposal in proposals:
            artifact_kind = saved_artifact_kind(stage.proposal_kind or "")
            if artifact_kind not in SAVED_ARTIFACT_KINDS or (
                kind is not None and artifact_kind != kind
            ):
                continue
            candidates.append(
                {
                    "selector": SavedArtifactSelector(
                        thread_id=thread_id,
                        item_id=item.item_id,
                        stage_id=stage.stage_id,
                        sha256=json_sha256(proposal.model_dump(mode="json")),
                    ).model_dump(mode="json"),
                    "kind": artifact_kind,
                    "source_type": item.type,
                    **(
                        {"created_at": at}
                        if (at := _created_at(item)) is not None
                        else {}
                    ),
                    **(
                        {"draft_revision": item.body.revision}
                        if item.type == "draft"
                        else {}
                    ),
                    "summary": f"{artifact_kind}: {stage.stage_id}",
                }
            )
    return {
        "items": candidates,
        "next_after_sequence": page[-1].sequence if len(rows) > limit else None,
    }
