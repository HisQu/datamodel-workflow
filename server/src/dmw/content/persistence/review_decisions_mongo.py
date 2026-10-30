"""Review decisions over the document-collection port (`content_review_decisions`).

Append-only: a decision is written once and never changed (reviews.md R-1). It is first
written inside its change set's record, in that record's conditional write, and copied here
afterwards under its own ID, so copying it again changes nothing (ADR-0026, option A).
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Final, final

from pydantic import Field

from dmw.content.conflicts.model import ConflictCheckId
from dmw.content.domain.project_items import CheckRunId
from dmw.content.project.item_kinds import ItemLocation, ProjectItemKind
from dmw.content.reviews.model import (
    MergeAcknowledgement,
    OpenFindings,
    ReleaseNote,
    ReviewDecision,
    ReviewDecisionId,
    ReviewDecisionKind,
    ThreadAnswer,
)
from dmw.content.versions.semantic_versions import VersionBump
from dmw.kernel.ids import ChangeSetId, ItemId, UserId
from dmw.kernel.persistence.documents import IndexDefinition, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument
from dmw.kernel.refs import GitObjectId, ThreadEntryRef

if TYPE_CHECKING:
    from dmw.kernel.persistence.documents import Document, DocumentCollection

REVIEW_DECISIONS_COLLECTION_NAME: Final = "content_review_decisions"


class _ItemDocument(StoredDocument):
    kind: ProjectItemKind
    item_id: uuid.UUID


class _OpenFindingsDocument(StoredDocument):
    check_run_missing: bool
    failing_check_ids: tuple[str, ...]
    not_runnable_check_ids: tuple[str, ...]
    conflict_check_missing: bool
    conflict_finding_count: int
    # Added with candidate proposals (curation-ui.md CU-6); older decisions have none.
    open_candidate_count: int = 0
    # Added with unchecked questions (reviews.md R-3, D-2); older decisions have none, and it
    # is left out when empty, so an older server still reads every other decision.
    unchecked_question_ids: tuple[str, ...] = Field(default=(), exclude_if=lambda ids: not ids)


class _AcknowledgementDocument(StoredDocument):
    check_run_id: uuid.UUID | None
    conflict_check_id: uuid.UUID | None
    note: str
    open_findings: _OpenFindingsDocument


class _ReleaseDocument(StoredDocument):
    note: str
    version_bump: VersionBump | None
    item_bumps: dict[str, VersionBump] = Field(default_factory=dict)
    """By item ID; absent in decisions recorded before ADR-0033's labels."""


class DecisionDocument(StoredDocument):
    id: uuid.UUID = Field(alias="_id")
    change_set_id: uuid.UUID
    reviewed_head: str
    reviewer: uuid.UUID
    kind: ReviewDecisionKind
    covered_items: tuple[_ItemDocument, ...]
    comment: str
    acknowledgement: _AcknowledgementDocument | None
    at: datetime
    # Added with the permission history (Q-67); older decisions have none.
    reviewer_grants: tuple[str, ...] = ()
    # Added with the merge's release note (curation-ui.md, v1 parity); older ones have none.
    release: _ReleaseDocument | None = None
    # Added with option A of ADR-0026; older decisions have none.
    answer_key: str | None = None
    answered_request: str | None = None


@final
class MongoReviewDecisionRecords:
    __slots__ = ("_collection",)

    INDEXES: Final = (
        IndexDefinition(
            name="change_set_at",
            keys=(("change_set_id", SortDirection.ASCENDING), ("at", SortDirection.ASCENDING)),
        ),
        IndexDefinition(
            name="one_decision_per_answer",
            keys=(
                ("change_set_id", SortDirection.ASCENDING),
                ("answer_key", SortDirection.ASCENDING),
            ),
            unique=True,
            partial_filter={"answer_key": {"$type": "string"}},
        ),
    )

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def insert(self, decision: ReviewDecision) -> None:
        """Copy a decision from its change set's record; one copied before is left as it is."""
        await self._collection.insert_one(decision_document(decision).to_document())

    async def find_by_answer_key(
        self, change_set_id: ChangeSetId, answer_key: str
    ) -> ReviewDecision | None:
        document = await self._collection.find_one(
            {"change_set_id": change_set_id.value, "answer_key": answer_key}
        )
        return None if document is None else _decision(document)

    async def list_for(self, change_set_id: ChangeSetId) -> list[ReviewDecision]:
        documents = await self._collection.find_many(
            {"change_set_id": change_set_id.value},
            sort=[("at", SortDirection.ASCENDING), ("_id", SortDirection.ASCENDING)],
            limit=None,
        )
        return [_decision(document) for document in documents]


def decision_document(decision: ReviewDecision) -> DecisionDocument:
    acknowledgement = decision.acknowledgement
    return DecisionDocument(
        id=decision.decision_id.value,
        change_set_id=decision.change_set_id.value,
        reviewed_head=str(decision.reviewed_head),
        reviewer=decision.reviewer.value,
        kind=decision.kind,
        covered_items=tuple(
            _ItemDocument(kind=item.kind, item_id=item.item_id.value)
            for item in sorted(
                decision.covered_items, key=lambda item: (item.kind.value, str(item.item_id))
            )
        ),
        comment=decision.comment,
        acknowledgement=(
            None
            if acknowledgement is None
            else _AcknowledgementDocument(
                check_run_id=(
                    acknowledgement.check_run_id.value
                    if acknowledgement.check_run_id is not None
                    else None
                ),
                conflict_check_id=(
                    acknowledgement.conflict_check_id.value
                    if acknowledgement.conflict_check_id is not None
                    else None
                ),
                note=acknowledgement.note,
                open_findings=_OpenFindingsDocument(
                    check_run_missing=acknowledgement.open_findings.check_run_missing,
                    failing_check_ids=acknowledgement.open_findings.failing_check_ids,
                    not_runnable_check_ids=acknowledgement.open_findings.not_runnable_check_ids,
                    conflict_check_missing=acknowledgement.open_findings.conflict_check_missing,
                    conflict_finding_count=acknowledgement.open_findings.conflict_finding_count,
                    open_candidate_count=acknowledgement.open_findings.open_candidate_count,
                    unchecked_question_ids=acknowledgement.open_findings.unchecked_question_ids,
                ),
            )
        ),
        at=decision.at,
        reviewer_grants=decision.reviewer_grants,
        release=(
            _ReleaseDocument(
                note=decision.release.note,
                version_bump=decision.release.version_bump,
                item_bumps={
                    str(item_id): bump for item_id, bump in decision.release.item_bumps.items()
                },
            )
            if decision.release is not None
            else None
        ),
        answer_key=decision.answer_key,
        answered_request=(
            str(decision.thread_answer.request) if decision.thread_answer is not None else None
        ),
    )


def _decision(document: Document) -> ReviewDecision:
    return decision_of(DecisionDocument.from_document(document))


def decision_of(stored: DecisionDocument) -> ReviewDecision:
    acknowledgement = stored.acknowledgement
    return ReviewDecision(
        decision_id=ReviewDecisionId(stored.id),
        change_set_id=ChangeSetId(stored.change_set_id),
        reviewed_head=GitObjectId(stored.reviewed_head),
        reviewer=UserId(stored.reviewer),
        kind=stored.kind,
        covered_items=frozenset(
            ItemLocation(kind=item.kind, item_id=ItemId(item.item_id))
            for item in stored.covered_items
        ),
        comment=stored.comment,
        acknowledgement=(
            None
            if acknowledgement is None
            else MergeAcknowledgement(
                check_run_id=(
                    CheckRunId(acknowledgement.check_run_id)
                    if acknowledgement.check_run_id is not None
                    else None
                ),
                conflict_check_id=(
                    ConflictCheckId(acknowledgement.conflict_check_id)
                    if acknowledgement.conflict_check_id is not None
                    else None
                ),
                note=acknowledgement.note,
                open_findings=OpenFindings(
                    check_run_missing=acknowledgement.open_findings.check_run_missing,
                    failing_check_ids=acknowledgement.open_findings.failing_check_ids,
                    not_runnable_check_ids=acknowledgement.open_findings.not_runnable_check_ids,
                    conflict_check_missing=acknowledgement.open_findings.conflict_check_missing,
                    conflict_finding_count=acknowledgement.open_findings.conflict_finding_count,
                    open_candidate_count=acknowledgement.open_findings.open_candidate_count,
                    unchecked_question_ids=acknowledgement.open_findings.unchecked_question_ids,
                ),
            )
        ),
        at=stored.at,
        reviewer_grants=stored.reviewer_grants,
        release=(
            ReleaseNote(
                note=stored.release.note,
                version_bump=stored.release.version_bump,
                item_bumps={
                    ItemId.parse(item_id): bump
                    for item_id, bump in stored.release.item_bumps.items()
                },
            )
            if stored.release is not None
            else None
        ),
        thread_answer=(
            ThreadAnswer(
                key=stored.answer_key, request=ThreadEntryRef.parse(stored.answered_request)
            )
            if stored.answer_key is not None and stored.answered_request is not None
            else None
        ),
    )
