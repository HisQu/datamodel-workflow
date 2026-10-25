"""Append-only impact decisions and merge acknowledgements in MongoDB (M3-3)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Final, Literal, final

from pydantic import Field

from dmw.content.impact.model import (
    ImpactAcknowledgementRecord,
    ImpactDecision,
    ImpactDecisionKind,
    ImpactRecord,
)
from dmw.content.persistence.record_support import require_inserted
from dmw.kernel.anchor_impact import AnchorImpact
from dmw.kernel.ids import ChangeSetId, UserId
from dmw.kernel.persistence.documents import IndexDefinition, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument
from dmw.kernel.refs import GitObjectId

if TYPE_CHECKING:
    from dmw.kernel.persistence.documents import Document, DocumentCollection

IMPACT_DECISIONS_COLLECTION_NAME: Final = "content_impact_decisions"


class _RecordDocument(StoredDocument):
    id: uuid.UUID = Field(alias="_id")
    change_set_id: uuid.UUID
    decided_by: uuid.UUID
    decided_at: datetime
    note: str


class _DecisionDocument(_RecordDocument):
    record_type: Literal["decision"] = "decision"
    module: str
    kind: str
    identifier: str
    anchor: str
    impact: AnchorImpact
    decision: ImpactDecisionKind
    new_anchor: str | None
    new_span: tuple[int, int] | None


class _AcknowledgementDocument(_RecordDocument):
    record_type: Literal["acknowledgement"] = "acknowledgement"
    kind: Literal["acknowledgement"] = "acknowledgement"
    head: str
    changed: int
    removed: int


@final
class MongoImpactDecisionRecords:
    __slots__ = ("_collection",)

    INDEXES: Final = (
        IndexDefinition(
            name="one_decision_per_dependent",
            keys=tuple(
                (key, SortDirection.ASCENDING)
                for key in ("change_set_id", "module", "kind", "identifier")
            ),
            unique=True,
            partial_filter={"record_type": "decision"},
        ),
        IndexDefinition(
            name="one_acknowledgement_per_head",
            keys=(("change_set_id", SortDirection.ASCENDING), ("head", SortDirection.ASCENDING)),
            unique=True,
            partial_filter={"record_type": "acknowledgement"},
        ),
        IndexDefinition(
            name="change_set_decided_at",
            keys=(
                ("change_set_id", SortDirection.ASCENDING),
                ("decided_at", SortDirection.ASCENDING),
            ),
        ),
    )

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def insert(self, decision: ImpactRecord) -> None:
        require_inserted(
            await self._collection.insert_one(_document(decision).to_document()), "impact_decision"
        )

    async def list_for(self, change_set_id: ChangeSetId) -> list[ImpactRecord]:
        documents = await self._collection.find_many(
            {"change_set_id": change_set_id.value},
            sort=[("decided_at", SortDirection.ASCENDING), ("_id", SortDirection.ASCENDING)],
            limit=None,
        )
        return [_record(document) for document in documents]


def _document(record: ImpactRecord) -> _RecordDocument:
    if isinstance(record, ImpactAcknowledgementRecord):
        return _AcknowledgementDocument(
            id=uuid.uuid4(),
            change_set_id=record.change_set_id.value,
            decided_by=record.decided_by.value,
            decided_at=record.decided_at,
            note=record.note,
            head=str(record.head),
            changed=record.changed,
            removed=record.removed,
        )
    return _DecisionDocument(
        id=uuid.uuid4(),
        change_set_id=record.change_set_id.value,
        decided_by=record.decided_by.value,
        decided_at=record.decided_at,
        note=record.note,
        module=record.module,
        kind=record.kind,
        identifier=record.identifier,
        anchor=record.anchor,
        impact=record.impact,
        decision=record.decision,
        new_anchor=record.new_anchor,
        new_span=record.new_span,
    )


def _record(document: Document) -> ImpactRecord:
    if document.get("record_type") == "acknowledgement":
        ack = _AcknowledgementDocument.from_document(document)
        return ImpactAcknowledgementRecord(
            change_set_id=ChangeSetId(ack.change_set_id),
            head=GitObjectId(ack.head),
            changed=ack.changed,
            removed=ack.removed,
            decided_by=UserId(ack.decided_by),
            decided_at=ack.decided_at,
            note=ack.note,
        )
    stored = _DecisionDocument.from_document(document)
    return ImpactDecision(
        change_set_id=ChangeSetId(stored.change_set_id),
        module=stored.module,
        kind=stored.kind,
        identifier=stored.identifier,
        anchor=stored.anchor,
        impact=stored.impact,
        decision=stored.decision,
        new_anchor=stored.new_anchor,
        new_span=stored.new_span,
        decided_by=UserId(stored.decided_by),
        decided_at=stored.decided_at,
        note=stored.note,
    )
