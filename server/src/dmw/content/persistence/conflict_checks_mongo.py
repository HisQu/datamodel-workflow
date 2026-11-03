"""Conflict check runs over the document-collection port (`content_conflict_checks`).

A run is written once and never changed. Its findings are already bounded by
`content.maximum_listed_conflict_findings`; the counts are complete.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Final, final

from pydantic import Field

from dmw.content.conflicts.model import (
    ConflictCheckId,
    ConflictCheckRun,
    ConflictFinding,
    ConflictLevel,
    ConflictOutcome,
    ConflictRules,
    FindingItem,
    FindingKind,
    TermChange,
    TermChangeKind,
)
from dmw.content.ontology.model_graph import TermLabel
from dmw.content.persistence.record_support import require_inserted
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.ids import ChangeSetId, CollectionId, ItemId
from dmw.kernel.persistence.documents import IndexDefinition, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef

if TYPE_CHECKING:
    from dmw.kernel.persistence.documents import Document, DocumentCollection

CONFLICT_CHECKS_COLLECTION_NAME: Final = "content_conflict_checks"


class _RulesDocument(StoredDocument):
    rules_version: str
    term_levels: dict[TermChangeKind, ConflictLevel]
    check_regressed: ConflictLevel
    unused_term_changed: ConflictLevel


class _TermLabelDocument(StoredDocument):
    text: str
    language: str | None


class _TermChangeDocument(StoredDocument):
    iri: str
    kinds: tuple[TermChangeKind, ...]
    labels: tuple[_TermLabelDocument | str, ...]
    """A plain string in runs stored before labels kept their language (R3-1): read as untagged."""
    renamed_to: str | None


class _FindingItemDocument(StoredDocument):
    kind: ProjectItemKind
    item_id: uuid.UUID
    name: str
    reference: str


class _FindingDocument(StoredDocument):
    message: str | None = None
    level: ConflictLevel
    kind: FindingKind
    item: _FindingItemDocument | None
    term: str | None
    term_change_kinds: tuple[TermChangeKind, ...]
    renamed_to: str | None
    via: str | None
    check_id: str | None


class _ConflictCheckDocument(StoredDocument):
    id: uuid.UUID = Field(alias="_id")
    change_set_id: uuid.UUID
    collection_id: uuid.UUID
    commit: str
    base_commit: str
    ran_at: datetime
    rules: _RulesDocument
    term_changes: tuple[_TermChangeDocument, ...]
    findings: tuple[_FindingDocument, ...]
    counts: dict[ConflictLevel, int]
    regression_counts: dict[ConflictLevel, int] = Field(
        default_factory=dict, exclude_if=lambda counts: not counts
    )
    """Written only where a check regressed, so a server from before it still reads the rest;
    a document stored before it has none."""
    base_checked: bool


@final
class MongoConflictCheckRecords:
    __slots__ = ("_collection",)

    INDEXES: Final = (
        IndexDefinition(
            name="change_set_commit_ran_at",
            keys=(
                ("change_set_id", SortDirection.ASCENDING),
                ("commit", SortDirection.ASCENDING),
                ("ran_at", SortDirection.DESCENDING),
            ),
        ),
    )

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def insert(self, run: ConflictCheckRun) -> None:
        outcome = await self._collection.insert_one(_document(run).to_document())
        require_inserted(outcome, "conflict_check")

    async def latest_for(
        self, change_set_id: ChangeSetId, commit: GitObjectId
    ) -> ConflictCheckRun | None:
        documents = await self._collection.find_many(
            {"change_set_id": change_set_id.value, "commit": str(commit)},
            sort=[("ran_at", SortDirection.DESCENDING), ("_id", SortDirection.DESCENDING)],
            limit=1,
        )
        return _run(documents[0]) if documents else None


def _label(stored: _TermLabelDocument | str) -> TermLabel:
    if isinstance(stored, str):
        return TermLabel(text=stored, language=None)
    return TermLabel(text=stored.text, language=stored.language)


def _document(run: ConflictCheckRun) -> _ConflictCheckDocument:
    rules = run.rules
    outcome = run.outcome
    return _ConflictCheckDocument(
        id=run.conflict_check_id.value,
        change_set_id=run.change_set_id.value,
        collection_id=run.version.collection_id.value,
        commit=str(run.version.commit),
        base_commit=str(run.base_commit),
        ran_at=run.ran_at,
        rules=_RulesDocument(
            rules_version=rules.rules_version,
            term_levels=dict(rules.term_levels),
            check_regressed=rules.check_regressed,
            unused_term_changed=rules.unused_term_changed,
        ),
        term_changes=tuple(
            _TermChangeDocument(
                iri=change.iri,
                kinds=change.kinds,
                labels=tuple(
                    _TermLabelDocument(text=label.text, language=label.language)
                    for label in change.labels
                ),
                renamed_to=change.renamed_to,
            )
            for change in outcome.term_changes
        ),
        findings=tuple(
            _FindingDocument(
                level=finding.level,
                kind=finding.kind,
                item=(
                    None
                    if finding.item is None
                    else _FindingItemDocument(
                        kind=finding.item.kind,
                        item_id=finding.item.item_id.value,
                        name=finding.item.name,
                        reference=str(finding.item.reference),
                    )
                ),
                term=finding.term,
                term_change_kinds=finding.term_change_kinds,
                renamed_to=finding.renamed_to,
                via=str(finding.via) if finding.via is not None else None,
                check_id=finding.check_id,
                message=finding.message,
            )
            for finding in outcome.findings
        ),
        counts=dict(outcome.counts),
        regression_counts=dict(outcome.regression_counts),
        base_checked=run.base_checked,
    )


def _run(document: Document) -> ConflictCheckRun:
    stored = _ConflictCheckDocument.from_document(document)
    return ConflictCheckRun(
        conflict_check_id=ConflictCheckId(stored.id),
        change_set_id=ChangeSetId(stored.change_set_id),
        version=CollectionVersionRef(
            collection_id=CollectionId(stored.collection_id), commit=GitObjectId(stored.commit)
        ),
        base_commit=GitObjectId(stored.base_commit),
        ran_at=stored.ran_at,
        rules=ConflictRules(
            rules_version=stored.rules.rules_version,
            term_levels=stored.rules.term_levels,
            check_regressed=stored.rules.check_regressed,
            unused_term_changed=stored.rules.unused_term_changed,
        ),
        outcome=ConflictOutcome(
            term_changes=tuple(
                TermChange(
                    iri=change.iri,
                    kinds=change.kinds,
                    labels=tuple(_label(stored_label) for stored_label in change.labels),
                    renamed_to=change.renamed_to,
                )
                for change in stored.term_changes
            ),
            findings=tuple(
                ConflictFinding(
                    level=finding.level,
                    kind=finding.kind,
                    item=(
                        None
                        if finding.item is None
                        else FindingItem(
                            kind=finding.item.kind,
                            item_id=ItemId(finding.item.item_id),
                            name=finding.item.name,
                            reference=VersionRef.parse(finding.item.reference),
                        )
                    ),
                    term=finding.term,
                    term_change_kinds=finding.term_change_kinds,
                    renamed_to=finding.renamed_to,
                    via=VersionRef.parse(finding.via) if finding.via is not None else None,
                    check_id=finding.check_id,
                    message=finding.message,
                )
                for finding in stored.findings
            ),
            counts=stored.counts,
            regression_counts=stored.regression_counts,
        ),
        base_checked=stored.base_checked,
    )
