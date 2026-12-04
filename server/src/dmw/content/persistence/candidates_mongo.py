"""Candidate proposals over the document-collection port (`content_term_candidates`).

One record per change set, new term and target: proposals of the same pair merge their
evidence (curation-ui.md CU-6). A record changes only with its next revision.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Final, final

from pydantic import Field

from dmw.content.candidates.model import (
    CandidateId,
    CandidateScores,
    CandidateSource,
    CandidateSourceKind,
    CandidateState,
    Evidence,
    EvidenceKind,
    FieldAction,
    FieldChoice,
    Resolution,
    ResolutionKind,
    ResolutionReport,
    ResolutionRequest,
    RewrittenItem,
    StateChange,
    TermCandidate,
)
from dmw.content.persistence.record_support import require_inserted
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ChangeSetId, ItemId, UserId
from dmw.kernel.persistence.documents import IndexDefinition, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument
from dmw.kernel.refs import GitObjectId, ThreadEntryRef

if TYPE_CHECKING:
    from dmw.kernel.persistence.documents import Document, DocumentCollection

TERM_CANDIDATES_COLLECTION_NAME: Final = "content_term_candidates"


class _ScoresDocument(StoredDocument):
    total: float
    lexical: float | None
    semantic: float | None
    structural: float | None


class _EvidenceDocument(StoredDocument):
    kind: EvidenceKind
    text: str


class _SourceDocument(StoredDocument):
    kind: CandidateSourceKind
    thread_entry: str | None
    person: uuid.UUID | None


class _FieldChoiceDocument(StoredDocument):
    predicate: str
    action: FieldAction


class _RewrittenItemDocument(StoredDocument):
    item_id: uuid.UUID
    kind: str
    name: str
    rewritten_uses: int
    removed_triples: int
    added_triples: int


class _ResolutionDocument(StoredDocument):
    kind: ResolutionKind
    field_choices: tuple[_FieldChoiceDocument, ...]
    narrower: bool
    module: uuid.UUID | None
    reason: str
    target: str
    resolved_head: str
    result_head: str | None
    items: tuple[_RewrittenItemDocument, ...]
    dropped_triples: tuple[str, ...]
    dropped_triple_count: int
    field_outcomes: tuple[_FieldChoiceDocument, ...]
    actor: uuid.UUID
    at: datetime


class _StateChangeDocument(StoredDocument):
    state: CandidateState
    actor: uuid.UUID | None
    at: datetime
    reason: str


class _CandidateDocument(StoredDocument):
    id: uuid.UUID = Field(alias="_id")
    change_set_id: uuid.UUID
    found_at_head: str
    term: str
    target: str
    scores: _ScoresDocument
    evidence: tuple[_EvidenceDocument, ...]
    sources: tuple[_SourceDocument, ...]
    state: CandidateState
    resolution: _ResolutionDocument | None
    history: tuple[_StateChangeDocument, ...]
    revision: int


@final
class MongoTermCandidateRecords:
    __slots__ = ("_collection",)

    INDEXES: Final = (
        IndexDefinition(
            name="change_set_term_target",
            keys=(
                ("change_set_id", SortDirection.ASCENDING),
                ("term", SortDirection.ASCENDING),
                ("target", SortDirection.ASCENDING),
            ),
            unique=True,
        ),
    )

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def insert(self, candidate: TermCandidate) -> None:
        outcome = await self._collection.insert_one(_document(candidate).to_document())
        require_inserted(outcome, "term_candidate")

    async def find(self, candidate_id: CandidateId) -> TermCandidate | None:
        document = await self._collection.find_one({"_id": candidate_id.value})
        return None if document is None else _candidate(document)

    async def list_for(self, change_set_id: ChangeSetId) -> list[TermCandidate]:
        documents = await self._collection.find_many(
            {"change_set_id": change_set_id.value},
            sort=[("term", SortDirection.ASCENDING), ("target", SortDirection.ASCENDING)],
            limit=None,
        )
        return [_candidate(document) for document in documents]

    async def replace(self, candidate: TermCandidate) -> None:
        document = _document(candidate).to_document()
        del document["_id"]
        replaced = await self._collection.update_one(
            {"_id": candidate.candidate_id.value, "revision": candidate.revision - 1},
            {"$set": document},
        )
        if not replaced:
            raise DmwError(
                ErrorCode.CONTENT_VERSION_CONFLICT,
                "The candidate proposal was changed by someone else meanwhile; read it again.",
                details={"candidate_id": str(candidate.candidate_id)},
            )


def _choices(choices: tuple[FieldChoice, ...]) -> tuple[_FieldChoiceDocument, ...]:
    return tuple(_FieldChoiceDocument(predicate=c.predicate, action=c.action) for c in choices)


def _resolution_document(resolution: Resolution) -> _ResolutionDocument:
    request, report = resolution.request, resolution.report
    return _ResolutionDocument(
        kind=request.kind,
        field_choices=_choices(request.field_choices),
        narrower=request.narrower,
        module=request.module.value if request.module is not None else None,
        reason=request.reason,
        target=resolution.target,
        resolved_head=str(resolution.resolved_head),
        result_head=str(resolution.result_head) if resolution.result_head is not None else None,
        items=tuple(
            _RewrittenItemDocument(
                item_id=item.item_id.value,
                kind=item.kind,
                name=item.name,
                rewritten_uses=item.rewritten_uses,
                removed_triples=item.removed_triples,
                added_triples=item.added_triples,
            )
            for item in report.items
        ),
        dropped_triples=report.dropped_triples,
        dropped_triple_count=report.dropped_triple_count,
        field_outcomes=_choices(report.field_outcomes),
        actor=resolution.actor.value,
        at=resolution.at,
    )


def _document(candidate: TermCandidate) -> _CandidateDocument:
    scores = candidate.scores
    return _CandidateDocument(
        id=candidate.candidate_id.value,
        change_set_id=candidate.change_set_id.value,
        found_at_head=str(candidate.found_at_head),
        term=candidate.term,
        target=candidate.target,
        scores=_ScoresDocument(
            total=scores.total,
            lexical=scores.lexical,
            semantic=scores.semantic,
            structural=scores.structural,
        ),
        evidence=tuple(_EvidenceDocument(kind=e.kind, text=e.text) for e in candidate.evidence),
        sources=tuple(
            _SourceDocument(
                kind=source.kind,
                thread_entry=str(source.thread_entry) if source.thread_entry else None,
                person=source.person.value if source.person is not None else None,
            )
            for source in candidate.sources
        ),
        state=candidate.state,
        resolution=(_resolution_document(candidate.resolution) if candidate.resolution else None),
        history=tuple(
            _StateChangeDocument(
                state=change.state,
                actor=change.actor.value if change.actor is not None else None,
                at=change.at,
                reason=change.reason,
            )
            for change in candidate.history
        ),
        revision=candidate.revision,
    )


def _field_choices(documents: tuple[_FieldChoiceDocument, ...]) -> tuple[FieldChoice, ...]:
    return tuple(FieldChoice(predicate=d.predicate, action=d.action) for d in documents)


def _resolution(stored: _ResolutionDocument) -> Resolution:
    return Resolution(
        request=ResolutionRequest(
            kind=stored.kind,
            field_choices=_field_choices(stored.field_choices),
            narrower=stored.narrower,
            module=ItemId(stored.module) if stored.module is not None else None,
            reason=stored.reason,
        ),
        target=stored.target,
        resolved_head=GitObjectId(stored.resolved_head),
        result_head=GitObjectId(stored.result_head) if stored.result_head is not None else None,
        report=ResolutionReport(
            items=tuple(
                RewrittenItem(
                    item_id=ItemId(item.item_id),
                    kind=item.kind,
                    name=item.name,
                    rewritten_uses=item.rewritten_uses,
                    removed_triples=item.removed_triples,
                    added_triples=item.added_triples,
                )
                for item in stored.items
            ),
            dropped_triples=stored.dropped_triples,
            dropped_triple_count=stored.dropped_triple_count,
            field_outcomes=_field_choices(stored.field_outcomes),
        ),
        actor=UserId(stored.actor),
        at=stored.at,
    )


def _candidate(document: Document) -> TermCandidate:
    stored = _CandidateDocument.from_document(document)
    return TermCandidate(
        candidate_id=CandidateId(stored.id),
        change_set_id=ChangeSetId(stored.change_set_id),
        found_at_head=GitObjectId(stored.found_at_head),
        term=stored.term,
        target=stored.target,
        scores=CandidateScores(
            total=stored.scores.total,
            lexical=stored.scores.lexical,
            semantic=stored.scores.semantic,
            structural=stored.scores.structural,
        ),
        evidence=tuple(Evidence(kind=e.kind, text=e.text) for e in stored.evidence),
        sources=tuple(
            CandidateSource(
                kind=source.kind,
                thread_entry=(
                    ThreadEntryRef.parse(source.thread_entry) if source.thread_entry else None
                ),
                person=UserId(source.person) if source.person is not None else None,
            )
            for source in stored.sources
        ),
        state=stored.state,
        resolution=_resolution(stored.resolution) if stored.resolution is not None else None,
        history=tuple(
            StateChange(
                state=change.state,
                actor=UserId(change.actor) if change.actor is not None else None,
                at=change.at,
                reason=change.reason,
            )
            for change in stored.history
        ),
        revision=stored.revision,
    )
