"""Immutable, owner-scoped question decisions over the existing thread audit store."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, cast

from ...content_hash import json_sha256
from ...generation.modelling import SelectedCQs
from ...generation.stages.modelling import CQProposal
from ...text_references import DocumentRef
from ..models import ThreadScope
from ..prepared import CheckFrozenSources
from ..repository import MongoDocument, ThreadConflict
from ..service import ThreadService
from .catalogue import CatalogueReader
from .contracts import CQDecisionRequest
from .sources import require_cq_decision_lineage, resolve_cq_sources
from .transform import transform_questions


@dataclass(frozen=True)
class LoadedCQDecision:
    item: MongoDocument
    evidence_documents: tuple[DocumentRef, ...]


def _same_operation(item: MongoDocument | None, canonical: dict[str, Any]) -> bool:
    """Compare old and current request representations without rewriting stored history."""
    if item is None or item["type"] != "cq_decision":
        return False
    recorded = CQDecisionRequest.model_validate_json(json.dumps(item["body"]["request"]))
    return recorded.model_dump(mode="json") == canonical


async def save_cq_decision(
    service: ThreadService, thread_id: str, scope: ThreadScope,
    *, expected_revision: int, request: CQDecisionRequest,
    check_frozen_sources: CheckFrozenSources | None = None,
    catalogue_reader: CatalogueReader | None = None,
) -> MongoDocument:
    """Replay an existing operation or append one complete decision with revision CAS."""
    repository = service.repository
    await repository.recover_item(thread_id, scope)
    thread = await repository.get(thread_id, scope)
    canonical = request.model_dump(mode="json")
    identity = {"thread_id": thread_id, "item_id": request.operation_id}
    existing = await repository.items.find_one(identity)
    if existing is not None:
        if _same_operation(existing, canonical):
            return cast(MongoDocument, existing)
        raise ThreadConflict("CQ operation ID reused with different request", thread)
    if thread["revision"] != expected_revision:
        raise ThreadConflict("stale thread revision", thread)
    if thread["task"] != "datamodel":
        raise ThreadConflict("thread is not a modelling thread", thread)
    sources = await resolve_cq_sources(
        service, thread_id, scope, thread["branch"], request.source_selections,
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
        existing = await repository.items.find_one(identity)
        if _same_operation(existing, canonical):
            return cast(MongoDocument, existing)
        raise


def selected_cqs_from_item(
    item: MongoDocument, *, evidence_documents: tuple[DocumentRef, ...] = (),
) -> SelectedCQs:
    """Freeze an already scoped decision result for explicit use by a new attempt."""
    if item["type"] != "cq_decision":
        raise ValueError("selected item is not a CQ decision")
    body = item["body"]
    if json_sha256(body["result"]) != body["result_sha256"]:
        raise ValueError("saved CQ decision result differs from its hash")
    proposal = CQProposal.model_validate_json(json.dumps(body["result"]))
    return SelectedCQs(
        thread_id=item["thread_id"], decision_item_id=item["item_id"],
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
    if expected_revision is not None and thread["revision"] != expected_revision:
        raise ThreadConflict("stale thread revision", thread)
    if thread["task"] != "datamodel" or thread["branch"] != branch:
        raise ThreadConflict("selected CQ decision differs from task or branch", thread)
    item = await repository.items.find_one({
        "thread_id": thread_id, "item_id": item_id, "type": "cq_decision",
    })
    if item is None:
        raise LookupError("selected CQ decision not found in this thread")
    references = await require_cq_decision_lineage(
        service, thread_id, scope, branch, item, check_frozen_sources,
        catalogue_reader,
    )
    return LoadedCQDecision(cast(MongoDocument, item), references)
