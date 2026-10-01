"""Immutable, owner-scoped question decisions over the existing thread audit store."""

from __future__ import annotations

from ..repository import AuditItem

from datamodel_workflow.core.errors import (
    IntegrityViolation,
    ResourceNotFound,
    stored_data_errors,
)

from dataclasses import dataclass
from typing import TYPE_CHECKING

from datamodel_workflow.core.content_hash import json_sha256
from ...generation.modelling import SelectedCQs
from ...generation.stages.modelling import CQProposal
from datamodel_workflow.core.text_references import DocumentRef
from ..item_bodies import CQDecisionBody
from datamodel_workflow.core.scopes import ThreadScope
from ..prepared import CheckFrozenSources
from ..repository import ThreadRevisionConflict
from ..repository import ThreadConflict
from ..records import CQDecisionItem, ThreadItemRecord
from .catalogue import CatalogueReader
from .contracts import CQDecisionRequest
from .sources import require_cq_decision_lineage, resolve_cq_sources
from .transform import transform_questions


if TYPE_CHECKING:
    from ..service import ThreadService


@dataclass(frozen=True)
class LoadedCQDecision:
    item: CQDecisionItem
    evidence_documents: tuple[DocumentRef, ...]

    @property
    def selected_cqs(self) -> SelectedCQs:
        return selected_cqs_from_item(
            self.item, evidence_documents=self.evidence_documents
        )


def _same_operation(item: ThreadItemRecord | None, request: CQDecisionRequest) -> bool:
    """Compare old and current request representations without rewriting stored history."""
    with stored_data_errors():
        if item is None or item.type != "cq_decision":
            return False
        return item.body.request == request


async def save_cq_decision(
    service: ThreadService,
    thread_id: str,
    scope: ThreadScope,
    *,
    expected_revision: int,
    request: CQDecisionRequest,
    check_frozen_sources: CheckFrozenSources | None = None,
    catalogue_reader: CatalogueReader | None = None,
) -> CQDecisionItem:
    """Replay an existing operation or append one complete decision with revision CAS."""
    repository = service.repository
    await repository.recover_item(thread_id, scope)
    thread = await repository.get(thread_id, scope)
    existing = await repository.item_for(thread, request.operation_id)
    if existing is not None:
        if _same_operation(existing, request):
            assert existing.type == "cq_decision"
            return existing
        raise ThreadConflict("CQ operation ID reused with different request", thread)
    if thread.revision != expected_revision:
        raise ThreadRevisionConflict("stale thread revision", thread)
    if thread.task != "datamodel":
        raise ThreadConflict("thread is not a modelling thread", thread)
    sources = await resolve_cq_sources(
        service,
        thread_id,
        scope,
        thread.branch,
        request.source_selections,
        check_frozen_sources,
        catalogue_reader,
    )
    result, links = transform_questions(
        [source.collection for source in sources], request
    )
    body = CQDecisionBody(
        request=request,
        sources=sources,
        links=links,
        result=result,
        result_sha256=json_sha256(result.model_dump(mode="json")),
        actor_id=scope.owner_id,
    )
    try:
        saved = await repository.record_item(
            thread_id,
            scope,
            item=AuditItem(
                item_id=request.operation_id,
                kind="cq_decision",
                body=body.model_dump(mode="json"),
            ),
            expected_revision=expected_revision,
            required={"task": "datamodel", "accept_operation_id": None},
        )
        if saved.type != "cq_decision":
            raise IntegrityViolation("saved CQ operation has an unexpected item type")
        return saved
    except ThreadConflict:
        existing = await repository.item_for(thread, request.operation_id)
        if existing is not None and _same_operation(existing, request):
            assert existing.type == "cq_decision"
            return existing
        raise


def selected_cqs_from_item(
    item: ThreadItemRecord,
    *,
    evidence_documents: tuple[DocumentRef, ...] = (),
) -> SelectedCQs:
    """Freeze an already scoped decision result for explicit use by a new attempt."""
    with stored_data_errors():
        if item.type != "cq_decision":
            raise IntegrityViolation("selected item is not a CQ decision")
        body = item.body
        if json_sha256(body.result.model_dump(mode="json")) != body.result_sha256:
            raise IntegrityViolation("saved CQ decision result differs from its hash")
        proposal = CQProposal(
            questions=body.result.questions, unresolved=body.result.unresolved
        )
        return SelectedCQs(
            thread_id=item.thread_id,
            decision_item_id=item.item_id,
            result_sha256=body.result_sha256,
            proposal=proposal,
            evidence_documents=evidence_documents,
        )


async def load_cq_decision_item(
    service: ThreadService,
    thread_id: str,
    scope: ThreadScope,
    item_id: str,
    *,
    branch: str,
    expected_revision: int | None = None,
    check_frozen_sources: CheckFrozenSources | None = None,
    catalogue_reader: CatalogueReader | None = None,
) -> LoadedCQDecision:
    """Read an exact private decision and check the evidence behind its source history."""
    repository = service.repository
    await repository.recover_item(thread_id, scope)
    thread = await repository.get(thread_id, scope)
    if expected_revision is not None and thread.revision != expected_revision:
        raise ThreadRevisionConflict("stale thread revision", thread)
    if thread.task != "datamodel" or thread.branch != branch:
        raise ThreadConflict("selected CQ decision differs from task or branch", thread)
    item = await repository.item_for(thread, item_id)
    if item is None or item.type != "cq_decision":
        raise ResourceNotFound("selected CQ decision not found in this thread")
    references = await require_cq_decision_lineage(
        service,
        thread_id,
        scope,
        branch,
        item,
        check_frozen_sources,
        catalogue_reader,
    )
    return LoadedCQDecision(item, references)
