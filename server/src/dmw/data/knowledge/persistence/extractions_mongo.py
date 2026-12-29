"""Extraction results over the document-collection port (`data_extractions`).

A result's `_id` is its output entry's `ThreadEntryRef`, so recording twice finds the
first record (K-1). Its facts and digests never change. A curation decision is appended to
the result in the same write that moves its state, naming the state it moves from: so
there is never a decision without its state, nor a state without its decision.
"""

from __future__ import annotations

import re
import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Final, final

from pydantic import Field, JsonValue

from dmw.data.knowledge.domain.curation import (
    CURATION_STATE_MACHINE,
    AcceptanceSubject,
    CurationDecision,
    CurationState,
    ExtractionRecord,
    GraphDigests,
)
from dmw.data.knowledge.domain.facts import ExtractionFacts
from dmw.data.knowledge.domain.lineages import lineage_of
from dmw.data.knowledge.persistence.stored_values import stored_value
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.persistence.documents import IndexDefinition, InsertOutcome, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.data.knowledge.domain.result_keys import ResultReference
    from dmw.data.knowledge.domain.values import CurationDecisionId
    from dmw.kernel.ids import ItemId, ProjectId, ThreadId
    from dmw.kernel.persistence.documents import Document, DocumentCollection

EXTRACTIONS_COLLECTION_NAME: Final = "data_extractions"


class _ExtractionDocument(StoredDocument):
    id: str = Field(alias="_id")
    project_id: uuid.UUID
    state: CurationState
    recorded_at: datetime
    facts: dict[str, JsonValue]
    digests: dict[str, JsonValue]
    decisions: list[dict[str, JsonValue]]
    lineage: str | None = None
    """The lineage key of an instance-data result (`model/lineages.py`); `None` otherwise."""
    acceptance_subject: dict[str, JsonValue] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    """The step that decides it (ADR-0026-D3); claimed once, never moved. Absent until
    claimed, so a record no step has claimed keeps its bytes; the claim's filter matches the
    missing field as `null`."""


@final
class MongoExtractionRecords:
    __slots__ = ("_collection",)

    INDEXES: Final = (
        IndexDefinition(
            name="project_state_recorded",
            keys=(
                ("project_id", SortDirection.ASCENDING),
                ("state", SortDirection.ASCENDING),
                ("recorded_at", SortDirection.DESCENDING),
            ),
        ),
        IndexDefinition(
            name="lineage_recorded",
            keys=(("lineage", SortDirection.ASCENDING), ("recorded_at", SortDirection.ASCENDING)),
        ),
        IndexDefinition(
            name="project_recorded",
            keys=(
                ("project_id", SortDirection.ASCENDING),
                ("recorded_at", SortDirection.DESCENDING),
            ),
        ),
        # A document's results (`list_of_document`): an anchored prefix of a version
        # reference is a range of either index.
        IndexDefinition(
            name="project_document",
            keys=(
                ("project_id", SortDirection.ASCENDING),
                ("facts.document", SortDirection.ASCENDING),
            ),
        ),
        IndexDefinition(
            name="project_documents",
            keys=(
                ("project_id", SortDirection.ASCENDING),
                ("facts.documents", SortDirection.ASCENDING),
            ),
        ),
        IndexDefinition(
            name="decision_id",
            keys=(("decisions.decision_id", SortDirection.ASCENDING),),
        ),
    )

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def insert(self, record: ExtractionRecord) -> bool:
        """True if written; False if a result for the same output entry exists."""
        outcome = await self._collection.insert_one(_document(record).to_document())
        return outcome is InsertOutcome.INSERTED

    async def find(self, source: ResultReference) -> ExtractionRecord | None:
        document = await self._collection.find_one({"_id": str(source)})
        return _record(document) if document is not None else None

    async def find_by_decision(self, decision_id: CurationDecisionId) -> ExtractionRecord | None:
        document = await self._collection.find_one({"decisions.decision_id": str(decision_id)})
        return _record(document) if document is not None else None

    async def find_many(self, sources: Sequence[ResultReference]) -> list[ExtractionRecord]:
        documents = await self._collection.find_many(
            {"_id": {"$in": [str(source) for source in sources]}},
            sort=[("_id", SortDirection.ASCENDING)],
            limit=None,
        )
        return [_record(document) for document in documents]

    async def list_of_project(
        self,
        project_id: ProjectId,
        *,
        state: CurationState | None,
        limit: int | None,
        instance_data_only: bool = False,
        unclaimed: bool = False,
    ) -> list[ExtractionRecord]:
        query: Document = {"project_id": project_id.value}
        if state is not None:
            query["state"] = state.value
        if instance_data_only:
            query["facts.instance_data"] = {"$ne": None}
        if unclaimed:
            # Matches a stored null and a record written before the field existed.
            query["acceptance_subject"] = None
        documents = await self._collection.find_many(
            query,
            sort=[("recorded_at", SortDirection.DESCENDING), ("_id", SortDirection.ASCENDING)],
            limit=limit,
        )
        return [_record(document) for document in documents]

    async def list_of_document(
        self, project_id: ProjectId, document_id: ItemId, *, limit: int | None
    ) -> list[ExtractionRecord]:
        """Every result on any version of the document, a batch's included, newest first.
        A version reference starts with its item ID and `@`, so the match is a prefix."""
        prefix = {"$regex": f"^{re.escape(str(document_id))}@"}
        documents = await self._collection.find_many(
            {
                "project_id": project_id.value,
                "$or": [{"facts.document": prefix}, {"facts.documents": prefix}],
            },
            sort=[("recorded_at", SortDirection.DESCENDING), ("_id", SortDirection.ASCENDING)],
            limit=limit,
        )
        return [_record(document) for document in documents]

    async def list_of_lineage(self, project_id: ProjectId, lineage: str) -> list[ExtractionRecord]:
        """The project's results of one lineage, oldest first: the first result is found by its
        `_id`, which is the lineage key, the revisions by their `lineage` field."""
        documents = await self._collection.find_many(
            {
                "$or": [
                    {"_id": lineage, "project_id": project_id.value},
                    {"lineage": lineage, "project_id": project_id.value},
                ]
            },
            sort=[("recorded_at", SortDirection.ASCENDING), ("_id", SortDirection.ASCENDING)],
            limit=None,
        )
        return [_record(document) for document in documents]

    async def list_of_threads(
        self, project_id: ProjectId, thread_ids: Sequence[ThreadId]
    ) -> list[ExtractionRecord]:
        documents = await self._collection.find_many(
            {
                "project_id": project_id.value,
                "facts.thread_id": {"$in": [str(thread_id) for thread_id in thread_ids]},
            },
            sort=[("recorded_at", SortDirection.ASCENDING), ("_id", SortDirection.ASCENDING)],
            limit=None,
        )
        return [_record(document) for document in documents]

    async def delete(self, sources: Sequence[ResultReference]) -> None:
        await self._collection.delete_many({"_id": {"$in": [str(source) for source in sources]}})

    async def claim_acceptance(
        self, source: ResultReference, subject: AcceptanceSubject
    ) -> AcceptanceSubject | None:
        """The result's acceptance subject: `subject` if no step had claimed it, else the
        one that did; `None` if no result has this key. One conditional write."""
        claimed = await self._collection.find_one_and_update(
            {"_id": str(source), "acceptance_subject": None},
            {"$set": {"acceptance_subject": subject.model_dump(mode="json")}},
        )
        found = (
            claimed
            if claimed is not None
            else await self._collection.find_one({"_id": str(source)})
        )
        return _record(found).acceptance_subject if found is not None else None

    async def decide(
        self, record: ExtractionRecord, decision: CurationDecision
    ) -> ExtractionRecord:
        """Apply `decision` along the curation machine and append it, in one write;
        `illegal_state_transition` if the state moved meanwhile or allows no such event."""
        target = CURATION_STATE_MACHINE.apply(record.state, decision.kind)
        updated = await self._collection.find_one_and_update(
            {"_id": str(record.facts.key), "state": record.state.value},
            {
                "$set": {"state": target.value},
                "$push": {"decisions": decision.model_dump(mode="json")},
            },
        )
        if updated is None:
            raise DmwError(
                ErrorCode.ILLEGAL_STATE_TRANSITION,
                "Another decision on this extraction result came first; read it again.",
                details={"state_machine": "extraction_curation", "state": record.state.value},
            )
        return _record(updated)


def _document(record: ExtractionRecord) -> _ExtractionDocument:
    return _ExtractionDocument(
        id=str(record.facts.key),
        project_id=uuid.UUID(record.facts.project_id),
        state=record.state,
        recorded_at=record.recorded_at,
        facts=record.facts.model_dump(mode="json"),
        digests=record.digests.model_dump(mode="json"),
        decisions=[decision.model_dump(mode="json") for decision in record.decisions],
        lineage=lineage_of(record.facts),
        acceptance_subject=(
            record.acceptance_subject.model_dump(mode="json")
            if record.acceptance_subject is not None
            else None
        ),
    )


def _record(document: Document) -> ExtractionRecord:
    stored = _ExtractionDocument.from_document(document)
    return ExtractionRecord(
        facts=stored_value(ExtractionFacts, stored.facts),
        state=stored.state,
        digests=stored_value(GraphDigests, stored.digests),
        recorded_at=stored.recorded_at,
        decisions=tuple(stored_value(CurationDecision, decision) for decision in stored.decisions),
        acceptance_subject=(
            stored_value(AcceptanceSubject, stored.acceptance_subject)
            if stored.acceptance_subject is not None
            else None
        ),
    )
