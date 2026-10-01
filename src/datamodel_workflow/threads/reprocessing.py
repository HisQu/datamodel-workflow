"""Advisory reprocessing selection over an explicit prior extraction batch."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from ..corpus.models import CorpusScope
from ..corpus.repository import CorpusRepository
from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
)
from ..extraction.candidate import ExtractionCandidate
from ..extraction.prepared import PreparedExtractionRun, extraction_configuration_sha256
from ..extraction.release import (
    ExtractionReleaseRef,
    release_reference,
    require_current_provenance_mapping,
)
from ..generation.context import CompletionSelection
from ..generation.limits import OutputChoice
from datamodel_workflow.core.text_references import DocumentRef, ReferenceId, TextSha256
from .batches import BatchService, batch_thread_id
from .extraction_releases import ExtractionReleases
from datamodel_workflow.core.scopes import AcceptedScope, ThreadScope
from .prepared import CheckFrozenSources
from .records import ThreadRecord
from .repository import ThreadRepository

ReprocessingReason = Literal[
    "release_changed",
    "configuration_changed",
    "source_changed",
    "source_unavailable",
    "missing_prior",
    "prior_not_accepted",
    "unknown_prior",
]


class ReprocessingRequest(BaseModel):
    """Explicit source set and frozen target selected for advisory reprocessing."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    corpus_id: ReferenceId = Field(max_length=120)
    document_ids: list[Annotated[str, Field(min_length=1, max_length=120)]] = Field(
        min_length=1
    )
    target_thread_id: ReferenceId = Field(max_length=120)
    target_release_sha256: TextSha256


class ReprocessingPins(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    source: DocumentRef
    release: ExtractionReleaseRef
    configuration_sha256: TextSha256
    input_sha256: TextSha256


class ReprocessingMember(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    document_id: str
    current_source: DocumentRef | None
    prior: ReprocessingPins | None
    status: Literal["unavailable", "reprocess", "unchanged"]
    reasons: tuple[ReprocessingReason, ...]


class ReprocessingBatchFields(BaseModel):
    """Existing batch request fields; fresh preparation still owns effective limits."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    task: Literal["extraction"] = "extraction"
    branch: str
    document_ids: tuple[str, ...]
    intent: str
    selection: CompletionSelection | None
    output_choice: OutputChoice | None
    candidate_sha256: TextSha256
    release_sha256: TextSha256


class ReprocessingPreview(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    prior_batch_id: str
    target_thread_id: str
    branch: str
    corpus_id: str
    corpus_version: int
    target_release: ExtractionReleaseRef
    target_configuration_sha256: TextSha256
    members: tuple[ReprocessingMember, ...]
    document_ids: tuple[str, ...]
    batch_request: ReprocessingBatchFields | None


async def _extraction(
    repository: ThreadRepository, thread: ThreadRecord
) -> PreparedExtractionRun | None:
    if thread.work is None:
        return None
    prepared = await repository.prepared_for(thread)
    if not isinstance(prepared, PreparedExtractionRun) or prepared.release is None:
        return None
    if (
        isinstance(prepared.candidate, ExtractionCandidate)
        and prepared.messages is None
    ):
        return None
    return prepared


def _pins(prepared: PreparedExtractionRun) -> ReprocessingPins:
    assert prepared.release is not None
    return ReprocessingPins(
        source=prepared.source.document,
        release=prepared.release,
        configuration_sha256=extraction_configuration_sha256(prepared),
        input_sha256=prepared.input_sha256,
    )


async def _accepted(
    batch: BatchService,
    thread: ThreadRecord,
    prepared: PreparedExtractionRun,
    owner: ThreadScope,
) -> bool:
    if (
        thread.status != "accepted"
        or thread.accept_operation_id is None
        or thread.current_draft is None
        or thread.accepted_revision is None
    ):
        return False
    assert prepared.release is not None
    state = await batch.service.acceptance.accepted_state(
        AcceptedScope(
            project_id=owner.project_id,
            branch=thread.branch,
            task="extraction",
            snapshot_sha256=prepared.release.release_sha256,
            document=prepared.source.document,
        )
    )
    if state is None or state["revision"] != thread.accepted_revision:
        return False
    provenance = state["provenance"]
    if provenance.get("operation_id") != thread.accept_operation_id:
        return False
    # A public example slot cannot substitute another owner's private producer.
    operation = await batch.service.acceptance.operations.find_one(
        {
            "_id": thread.accept_operation_id,
            **owner.model_dump(),
            "state": "complete",
            "scope.task": "extraction",
            "scope.branch": thread.branch,
            "scope.document": prepared.source.document.model_dump(mode="json"),
            "scope.snapshot_sha256": prepared.release.release_sha256,
            "result.accepted_revision": thread.accepted_revision,
            "record.provenance.thread_id": thread.thread_id,
            "record.provenance.attempt_id": thread.current_attempt_id,
            "record.provenance.draft_item_id": thread.current_draft.item_id,
            "record.provenance.draft_revision": thread.current_draft.revision,
        },
        {"_id": 1},
    )
    return operation is not None


def _reasons(
    current: DocumentRef | None,
    prior: ReprocessingPins | None,
    target: ReprocessingPins,
    prior_reason: ReprocessingReason | None,
) -> tuple[ReprocessingReason, ...]:
    reasons: list[ReprocessingReason] = []
    if current is None:
        reasons.append("source_unavailable")
    if prior_reason is not None:
        reasons.append(prior_reason)
    if prior is not None:
        if prior.release != target.release:
            reasons.append("release_changed")
        if prior.configuration_sha256 != target.configuration_sha256:
            reasons.append("configuration_changed")
        if current is not None and current != prior.source:
            reasons.append("source_changed")
    return tuple(reasons)


async def preview_reprocessing(
    batch: BatchService,
    owner: ThreadScope,
    request: ReprocessingRequest,
    *,
    batch_id: str,
    check_sources: CheckFrozenSources,
    check_branch: Callable[[str], Awaitable[None]],
) -> ReprocessingPreview:
    corpus_id, document_ids = request.corpus_id, request.document_ids
    target_thread_id, target_release_sha256 = (
        request.target_thread_id,
        request.target_release_sha256,
    )
    if not 1 <= len(document_ids) <= batch.max_batch_documents or len(
        set(document_ids)
    ) != len(document_ids):
        raise InvalidRequest(
            "Select a bounded set of distinct source documents.",
            code="extraction.reprocessing.documents_selection",
        )
    baseline = await batch.summary(batch_id, owner)
    await check_branch(baseline["branch"])
    target_thread = await batch.service.repository.get(target_thread_id, owner)
    target = await _extraction(batch.service.repository, target_thread)
    if (
        baseline["task"] != "extraction"
        or target is None
        or target_thread.task != "extraction"
    ):
        raise InvalidRequest(
            "Select an extraction batch and a frozen released extraction preparation.",
            code="extraction.reprocessing.release_required",
        )
    if (
        baseline["branch"] != target_thread.branch
        or target.release is None
        or target.release.release_sha256 != target_release_sha256
        or target.source.document.corpus_id != corpus_id
    ):
        raise InvalidRequest(
            "Target preparation differs from the selected branch, corpus or release.",
            code="extraction.reprocessing.target_mismatch",
        )
    release = await ExtractionReleases(batch.service.repository.threads.database).get(
        owner, target_release_sha256, branch=target_thread.branch
    )
    require_current_provenance_mapping(release)
    if release_reference(release) != target.release:
        raise IntegrityViolation(
            "Target preparation differs from its exact reviewed release."
        )
    await check_sources(batch.service.repository, owner, (target.source.document,))
    version, sources = await CorpusRepository(
        batch.service.repository.threads.database
    ).current_references(
        CorpusScope(owner.project_id, corpus_id),
        tuple(dict.fromkeys([*document_ids, target.source.document.document_id])),
    )
    target_pins = _pins(target)
    positions = {
        identifier: position
        for position, identifier in enumerate(baseline["document_ids"])
    }
    members = []
    evidence = [*sources.values(), target.source.document]
    for identifier in document_ids:
        prior, reason = await _prior(
            batch, owner, baseline, positions.get(identifier), corpus_id
        )
        current = sources.get(identifier)
        if prior is not None and current is not None:
            evidence.append(prior.source)
        reasons = _reasons(current, prior, target_pins, reason)
        members.append(
            ReprocessingMember(
                document_id=identifier,
                current_source=current,
                prior=prior if current is not None else None,
                status="unavailable"
                if current is None
                else "reprocess"
                if reasons
                else "unchanged",
                reasons=reasons,
            )
        )
    await check_sources(batch.service.repository, owner, tuple(dict.fromkeys(evidence)))
    selected = tuple(
        member.document_id for member in members if member.status == "reprocess"
    )
    output = (
        OutputChoice(
            max_output_tokens=target.max_output_tokens,
            estimated_output_tokens=target.estimated_output_tokens,
        )
        if target.selection is not None or target.max_output_tokens is not None
        else None
    )
    fields = ReprocessingBatchFields(
        branch=target_thread.branch,
        document_ids=selected,
        intent=target.intent,
        selection=target.selection,
        output_choice=output,
        candidate_sha256=target.candidate.candidate_sha256,
        release_sha256=target.release.release_sha256,
    )
    return ReprocessingPreview(
        prior_batch_id=batch_id,
        target_thread_id=target_thread_id,
        branch=target_thread.branch,
        corpus_id=corpus_id,
        corpus_version=version,
        target_release=target.release,
        target_configuration_sha256=target_pins.configuration_sha256,
        members=tuple(members),
        document_ids=selected,
        batch_request=fields if selected else None,
    )


async def _prior(
    batch: BatchService,
    owner: ThreadScope,
    baseline: dict[str, object],
    position: int | None,
    corpus_id: str,
) -> tuple[ReprocessingPins | None, ReprocessingReason | None]:
    if position is None:
        return None, "missing_prior"
    try:
        thread = await batch.service.repository.get(
            batch_thread_id(str(baseline["_id"]), position), owner
        )
    except ResourceNotFound:
        return None, "missing_prior"
    if (
        thread.batch_id != baseline["_id"]
        or thread.branch != baseline["branch"]
        or thread.task != "extraction"
        or thread.lane != "batch"
    ):
        raise IntegrityViolation("Prior producer differs from its selected batch.")
    prepared = await _extraction(batch.service.repository, thread)
    if prepared is None:
        return None, "unknown_prior"
    if prepared.source.document.corpus_id != corpus_id:
        raise InvalidRequest(
            "Prior batch member belongs to another corpus.",
            code="extraction.reprocessing.corpus_mismatch",
        )
    identifiers = baseline["document_ids"]
    if (
        not isinstance(identifiers, list)
        or prepared.source.document.document_id != identifiers[position]
    ):
        raise IntegrityViolation("Prior source differs from its batch member identity.")
    return _pins(prepared), None if await _accepted(
        batch, thread, prepared, owner
    ) else "prior_not_accepted"
