"""Immutable, owner-scoped question decisions over the existing thread audit store."""

from __future__ import annotations

from ...errors import IntegrityViolation, ResourceNotFound, stored_data_errors

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from ...content_hash import json_sha256
from ...generation.modelling import SelectedCQs
from ...generation.stages.modelling import CQProposal
from ...text_references import DocumentRef
from ..models import ThreadScope
from ..prepared import CheckFrozenSources
from ..repository import ThreadRevisionConflict
from ..repository import ThreadConflict
from ..records import ThreadItemRecord
from .catalogue import CatalogueReader
from .contracts import CQDecisionRequest, recorded_decision_request
from .sources import require_cq_decision_lineage, resolve_cq_sources
from .transform import transform_questions


if TYPE_CHECKING:
    from ..service import ThreadService


@dataclass(frozen=True)
class LoadedCQDecision:
    item: ThreadItemRecord
    evidence_documents: tuple[DocumentRef, ...]

    @property
    def selected_cqs(self) -> SelectedCQs:
        return selected_cqs_from_item(self.item, evidence_documents=self.evidence_documents)


def _same_operation(item: ThreadItemRecord | None, canonical: dict[str, Any]) -> bool:
    """Compare old and current request representations without rewriting stored history."""
    with stored_data_errors():
        if item is None or item.type != "cq_decision":
            return False
        recorded = recorded_decision_request(item.body["request"])
        return recorded.model_dump(mode="json") == canonical


async def save_cq_decision(
    service: ThreadService, thread_id: str, scope: ThreadScope,
    *, expected_revision: int, request: CQDecisionRequest,
    check_frozen_sources: CheckFrozenSources | None = None,
    catalogue_reader: CatalogueReader | None = None,
) -> ThreadItemRecord:
    """Replay an existing operation or append one complete decision with revision CAS."""
    repository = service.repository
    await repository.recover_item(thread_id, scope)
    thread = await repository.get(thread_id, scope)
    canonical = request.model_dump(mode="json")
    existing = await repository.item_for(thread, request.operation_id)
    if existing is not None:
        if _same_operation(existing, canonical):
            return existing
        raise ThreadConflict("CQ operation ID reused with different request", thread)
    if thread.revision != expected_revision:
        raise ThreadRevisionConflict("stale thread revision", thread)
    if thread.task != "datamodel":
        raise ThreadConflict("thread is not a modelling thread", thread)
    sources = await resolve_cq_sources(
        service, thread_id, scope, thread.branch, request.source_selections,
        check_frozen_sources, catalogue_reader,
    )
    result, links = transform_questions([source["collection"] for source in sources], request)
    body = {
        "request": canonical, "sources": list(sources), "links": links,
        "result": result, "result_sha256": json_sha256(result), "actor_id": scope.owner_id,
    }
    try:
        return await repository._record(
            thread_id, scope, item_id=request.operation_id, kind="cq_decision",
            body=body, expected_revision=expected_revision,
            required={"task": "datamodel", "accept_operation_id": None},
        )
    except ThreadConflict:
        existing = await repository.item_for(thread, request.operation_id)
        if existing is not None and _same_operation(existing, canonical):
            return existing
        raise


def selected_cqs_from_item(
    item: ThreadItemRecord, *, evidence_documents: tuple[DocumentRef, ...] = (),
) -> SelectedCQs:
    """Freeze an already scoped decision result for explicit use by a new attempt."""
    with stored_data_errors():
        if item.type != "cq_decision":
            raise IntegrityViolation("selected item is not a CQ decision")
        body = item.body
        if json_sha256(body["result"]) != body["result_sha256"]:
            raise IntegrityViolation("saved CQ decision result differs from its hash")
        proposal = CQProposal.model_validate_json(json.dumps(body["result"]))
        return SelectedCQs(
            thread_id=item.thread_id, decision_item_id=item.item_id,
            result_sha256=body["result_sha256"], proposal=proposal,
            evidence_documents=evidence_documents,
        )


async def load_cq_decision_item(
    service: ThreadService, thread_id: str, scope: ThreadScope, item_id: str,
    *, branch: str, expected_revision: int | None = None,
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
        service, thread_id, scope, branch, item, check_frozen_sources,
        catalogue_reader,
    )
    return LoadedCQDecision(item, references)
