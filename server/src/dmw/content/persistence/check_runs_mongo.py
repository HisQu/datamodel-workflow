"""Check runs of change-set heads over the document-collection port (`content_check_runs`).

A run is written once and never changed. The report is stored whole; its findings are
already bounded by the check engine's listing limit.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Final, final

from pydantic import Field

from dmw.content.domain.project_items import CheckRun, CheckRunId
from dmw.kernel.checks import (
    CannotRunReason,
    CheckFinding,
    CheckKind,
    CheckReport,
    CheckResult,
    CheckStatus,
    FindingSeverity,
    InvolvedTriple,
    RuleSet,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId, CollectionId
from dmw.kernel.persistence.documents import IndexDefinition, InsertOutcome, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument
from dmw.kernel.refs import CollectionVersionRef, GitObjectId

if TYPE_CHECKING:
    from dmw.kernel.persistence.documents import DocumentCollection

CHECK_RUNS_COLLECTION_NAME: Final = "content_check_runs"


class _InvolvedTripleDocument(StoredDocument):
    n_triples: str
    asserted: bool


class _FindingDocument(StoredDocument):
    message: str
    severity: FindingSeverity
    focus: str | None
    rule: str | None
    involved_triples: tuple[_InvolvedTripleDocument, ...]


class _RuleSetDocument(StoredDocument):
    name: str
    rules: tuple[str, ...]


class _ResultDocument(StoredDocument):
    check_id: str
    kind: CheckKind
    status: CheckStatus
    summary: str
    cannot_run_reason: CannotRunReason | None
    findings: tuple[_FindingDocument, ...]
    finding_count: int
    solution_count: int | None
    rule_set: _RuleSetDocument | None = None
    """Absent in runs stored before the engine named its rules."""
    title: str | None = None
    """Absent in runs stored before results carried a title (H-01)."""
    violation_count: int | None = None
    """Absent in runs stored before the engine counted violations (reviews.md R-3)."""


class _ReportDocument(StoredDocument):
    engine: str
    asserted_triple_count: int
    inferred_triple_count: int | None
    results: tuple[_ResultDocument, ...]


class _CheckRunDocument(_ReportDocument):
    """The model's report inline, as before PG-3; the process report nested."""

    id: uuid.UUID = Field(alias="_id")
    change_set_id: uuid.UUID
    collection_id: uuid.UUID
    commit: str
    ran_at: datetime
    process_report: _ReportDocument | None = None


@final
class MongoCheckRunRecords:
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

    async def insert(self, run: CheckRun) -> None:
        outcome = await self._collection.insert_one(_check_run_document(run).to_document())
        if outcome is InsertOutcome.DUPLICATE_KEY:
            raise DmwError(
                ErrorCode.RESOURCE_ALREADY_EXISTS,
                "A check run with this ID already exists.",
                details={"resource_kind": "check_run"},
            )

    async def latest_for(self, change_set_id: ChangeSetId, commit: GitObjectId) -> CheckRun | None:
        documents = await self._collection.find_many(
            {"change_set_id": change_set_id.value, "commit": str(commit)},
            sort=[("ran_at", SortDirection.DESCENDING), ("_id", SortDirection.DESCENDING)],
            limit=1,
        )
        return _check_run(documents[0]) if documents else None

    async def list_for_change_set(self, change_set_id: ChangeSetId) -> list[CheckRun]:
        documents = await self._collection.find_many(
            {"change_set_id": change_set_id.value},
            sort=[("ran_at", SortDirection.ASCENDING), ("_id", SortDirection.ASCENDING)],
            limit=None,
        )
        return [_check_run(document) for document in documents]


def _check_run_document(run: CheckRun) -> _CheckRunDocument:
    report = _report_document(run.report)
    return _CheckRunDocument(
        id=run.check_run_id.value,
        change_set_id=run.change_set_id.value,
        collection_id=run.version.collection_id.value,
        commit=str(run.version.commit),
        ran_at=run.ran_at,
        engine=report.engine,
        asserted_triple_count=report.asserted_triple_count,
        inferred_triple_count=report.inferred_triple_count,
        results=report.results,
        process_report=(
            _report_document(run.process_report) if run.process_report is not None else None
        ),
    )


def _report_document(report: CheckReport) -> _ReportDocument:
    return _ReportDocument(
        engine=report.engine,
        asserted_triple_count=report.asserted_triple_count,
        inferred_triple_count=report.inferred_triple_count,
        results=tuple(
            _ResultDocument(
                check_id=result.check_id,
                kind=result.kind,
                status=result.status,
                summary=result.summary,
                cannot_run_reason=result.cannot_run_reason,
                findings=tuple(
                    _FindingDocument(
                        message=finding.message,
                        severity=finding.severity,
                        focus=finding.focus,
                        rule=finding.rule,
                        involved_triples=tuple(
                            _InvolvedTripleDocument(
                                n_triples=triple.n_triples, asserted=triple.asserted
                            )
                            for triple in finding.involved_triples
                        ),
                    )
                    for finding in result.findings
                ),
                finding_count=result.finding_count,
                solution_count=result.solution_count,
                rule_set=(
                    _RuleSetDocument(name=result.rule_set.name, rules=result.rule_set.rules)
                    if result.rule_set is not None
                    else None
                ),
                title=result.title,
                violation_count=result.violation_count,
            )
            for result in report.results
        ),
    )


def _check_run(document: dict[str, object]) -> CheckRun:
    stored = _CheckRunDocument.from_document(document)
    return CheckRun(
        check_run_id=CheckRunId(stored.id),
        change_set_id=ChangeSetId(stored.change_set_id),
        version=CollectionVersionRef(
            collection_id=CollectionId(stored.collection_id), commit=GitObjectId(stored.commit)
        ),
        ran_at=stored.ran_at,
        report=_report(stored),
        process_report=_report(stored.process_report) if stored.process_report else None,
    )


def _report(stored: _ReportDocument) -> CheckReport:
    return CheckReport(
        engine=stored.engine,
        asserted_triple_count=stored.asserted_triple_count,
        inferred_triple_count=stored.inferred_triple_count,
        results=tuple(
            CheckResult(
                check_id=result.check_id,
                kind=result.kind,
                status=result.status,
                summary=result.summary,
                cannot_run_reason=result.cannot_run_reason,
                findings=tuple(
                    CheckFinding(
                        message=finding.message,
                        severity=finding.severity,
                        focus=finding.focus,
                        rule=finding.rule,
                        involved_triples=tuple(
                            InvolvedTriple(n_triples=triple.n_triples, asserted=triple.asserted)
                            for triple in finding.involved_triples
                        ),
                    )
                    for finding in result.findings
                ),
                finding_count=result.finding_count,
                solution_count=result.solution_count,
                rule_set=(
                    RuleSet(name=result.rule_set.name, rules=result.rule_set.rules)
                    if result.rule_set is not None
                    else None
                ),
                title=result.title,
                violation_count=result.violation_count,
            )
            for result in stored.results
        ),
    )
