"""In-memory content records, with the same contracts as the MongoDB adapters.

Lets the Git-side tests run without a database. The MongoDB adapters are tested against
the same expectations in `test_content_records_mongo.py`.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from dmw.content.impact.model import ImpactAcknowledgementRecord, ImpactRecord
from dmw.content.public.versioning import CollectionKind
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Sequence
    from datetime import datetime

    from dmw.content.public.corpus import DerivedRecord, RecordIdentity, RecordSet
    from dmw.content.public.project import CheckRun
    from dmw.content.public.reviews import (
        CandidateId,
        Comment,
        ConflictCheckRun,
        DiscussionSubject,
        Issue,
        IssueId,
        IssueState,
        ReviewDecision,
        ReviewDecisionId,
        ReviewMark,
        ReviewRequest,
        ReviewRequestId,
        ReviewSubject,
        TermCandidate,
    )
    from dmw.content.public.versioning import ChangeSetRecord, ChangeSetState, CollectionRecord
    from dmw.kernel.ids import ChangeSetId, CollectionId, ItemId, ProjectId, UserId
    from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef


class InMemoryCollectionRecords:
    def __init__(self) -> None:
        self.records: dict[CollectionId, CollectionRecord] = {}

    async def insert(self, record: CollectionRecord) -> None:
        one_per_project = {CollectionKind.PROJECT_CONTENT, CollectionKind.WORKSPACE}
        second_of_a_kind = record.kind in one_per_project and any(
            stored.kind is record.kind and stored.project_id == record.project_id
            for stored in self.records.values()
        )
        if record.collection_id in self.records or second_of_a_kind:
            raise DmwError(ErrorCode.RESOURCE_ALREADY_EXISTS, "Taken.")
        self.records[record.collection_id] = record

    async def archive(self, collection_id: CollectionId, at: datetime) -> bool:
        record = self.records.get(collection_id)
        if record is None or record.archived_at is not None:
            return False
        self.records[collection_id] = replace(record, archived_at=at)
        return True

    async def find(self, collection_id: CollectionId) -> CollectionRecord | None:
        return self.records.get(collection_id)

    async def list_for_project(
        self, project_id: ProjectId, kind: CollectionKind
    ) -> list[CollectionRecord]:
        return sorted(
            (
                record
                for record in self.records.values()
                if record.project_id == project_id and record.kind is kind
            ),
            key=lambda record: record.created_at,
        )


class InMemoryItemLocations:
    def __init__(self) -> None:
        self.locations: dict[ItemId, CollectionId] = {}

    async def register(self, collection_id: CollectionId, item_ids: Sequence[ItemId]) -> None:
        for item_id in item_ids:
            self.locations.setdefault(item_id, collection_id)

    async def collection_of(self, item_id: ItemId) -> CollectionId | None:
        return self.locations.get(item_id)


class InMemoryChangeSetRecords:
    def __init__(self) -> None:
        self.records: dict[ChangeSetId, ChangeSetRecord] = {}

    async def insert(self, record: ChangeSetRecord) -> None:
        if record.change_set_id in self.records or (
            record.client_key is not None
            and await self.find_by_client_key(
                record.collection_id, record.opened_by, record.client_key
            )
            is not None
        ):
            raise DmwError(ErrorCode.RESOURCE_ALREADY_EXISTS, "Taken.")
        self.records[record.change_set_id] = record

    async def find(self, change_set_id: ChangeSetId) -> ChangeSetRecord | None:
        return self.records.get(change_set_id)

    async def find_by_client_key(
        self, collection_id: CollectionId, actor: UserId, client_key: str
    ) -> ChangeSetRecord | None:
        return next(
            (
                record
                for record in self.records.values()
                if record.collection_id == collection_id
                and record.opened_by == actor
                and record.client_key == client_key
            ),
            None,
        )

    async def find_by_client_key_any_author(
        self, collection_id: CollectionId, client_key: str
    ) -> ChangeSetRecord | None:
        return next(
            (
                record
                for record in self.records.values()
                if record.collection_id == collection_id and record.client_key == client_key
            ),
            None,
        )

    async def list_for_collection(
        self,
        collection_id: CollectionId,
        state: ChangeSetState | None,
        limit: int,
        *,
        with_pending_proposals: bool = False,
    ) -> list[ChangeSetRecord]:
        matching = [
            record
            for record in self.records.values()
            if record.collection_id == collection_id
            and (state is None or record.state is state)
            and (with_pending_proposals or not record.proposal_pending)
        ]
        return sorted(matching, key=lambda record: record.opened_at, reverse=True)[:limit]

    async def find_merged_at(
        self, collection_id: CollectionId, merge_commit: GitObjectId
    ) -> ChangeSetRecord | None:
        return next(
            (
                record
                for record in self.records.values()
                if record.collection_id == collection_id
                and record.merge is not None
                and record.merge.merge_commit == merge_commit
            ),
            None,
        )

    async def replace(self, record: ChangeSetRecord) -> None:
        stored = self.records.get(record.change_set_id)
        if stored is None or stored.revision != record.revision - 1:
            raise DmwError(ErrorCode.CONTENT_VERSION_CONFLICT, "Moved.")
        self.records[record.change_set_id] = record

    async def list_with_outbox(self, limit: int) -> list[ChangeSetRecord]:
        matching = [
            record
            for record in self.records.values()
            if record.pending_decisions or record.undelivered_outcomes or record.undelivered_answers
        ]
        return sorted(matching, key=lambda record: record.opened_at)[:limit]

    async def clear_pending_decisions(
        self, change_set_id: ChangeSetId, decision_ids: Sequence[ReviewDecisionId]
    ) -> None:
        stored = self.records[change_set_id]
        self.records[change_set_id] = replace(
            stored,
            pending_decisions=tuple(
                d for d in stored.pending_decisions if d.decision_id not in decision_ids
            ),
        )

    async def clear_delivered(
        self, change_set_id: ChangeSetId, *, outcomes: Sequence[int], answers: Sequence[str]
    ) -> None:
        stored = self.records[change_set_id]
        self.records[change_set_id] = replace(
            stored,
            undelivered_outcomes=tuple(p for p in stored.undelivered_outcomes if p not in outcomes),
            undelivered_answers=tuple(k for k in stored.undelivered_answers if k not in answers),
        )


class InMemoryCheckRunRecords:
    def __init__(self) -> None:
        self.runs: list[CheckRun] = []

    async def insert(self, run: CheckRun) -> None:
        self.runs.append(run)

    async def latest_for(self, change_set_id: ChangeSetId, commit: GitObjectId) -> CheckRun | None:
        matching = [
            run
            for run in self.runs
            if run.change_set_id == change_set_id and run.version.commit == commit
        ]
        return matching[-1] if matching else None


class InMemoryConflictCheckRecords:
    def __init__(self) -> None:
        self.runs: list[ConflictCheckRun] = []

    async def insert(self, run: ConflictCheckRun) -> None:
        self.runs.append(run)

    async def latest_for(
        self, change_set_id: ChangeSetId, commit: GitObjectId
    ) -> ConflictCheckRun | None:
        matching = [
            run
            for run in self.runs
            if run.change_set_id == change_set_id and run.version.commit == commit
        ]
        return matching[-1] if matching else None


class InMemoryReviewDecisionRecords:
    def __init__(self) -> None:
        self.decisions: list[ReviewDecision] = []

    async def insert(self, decision: ReviewDecision) -> None:
        if all(d.decision_id != decision.decision_id for d in self.decisions):
            self.decisions.append(decision)

    async def find_by_answer_key(
        self, change_set_id: ChangeSetId, answer_key: str
    ) -> ReviewDecision | None:
        return next(
            (
                d
                for d in self.decisions
                if d.change_set_id == change_set_id and d.answer_key == answer_key
            ),
            None,
        )

    async def list_for(self, change_set_id: ChangeSetId) -> list[ReviewDecision]:
        return [decision for decision in self.decisions if decision.change_set_id == change_set_id]


class InMemoryImpactDecisionRecords:
    def __init__(self) -> None:
        self.decisions: list[ImpactRecord] = []

    async def insert(self, decision: ImpactRecord) -> None:
        def key(record: ImpactRecord) -> tuple[str, ...]:
            if isinstance(record, ImpactAcknowledgementRecord):
                return (str(record.change_set_id), "acknowledgement", str(record.head))
            return (
                str(record.change_set_id),
                "decision",
                record.module,
                record.kind,
                record.identifier,
            )

        if any(key(d) == key(decision) for d in self.decisions):
            raise DmwError(ErrorCode.RESOURCE_ALREADY_EXISTS, "This impact decision is recorded.")
        self.decisions.append(decision)

    async def list_for(self, change_set_id: ChangeSetId) -> list[ImpactRecord]:
        return sorted(
            (d for d in self.decisions if d.change_set_id == change_set_id),
            key=lambda d: d.decided_at,
        )


class InMemoryCommentRecords:
    def __init__(self) -> None:
        self.comments: list[Comment] = []

    async def insert(self, comment: Comment) -> None:
        self.comments.append(comment)

    async def list_for(
        self, project_id: ProjectId, subjects: Sequence[DiscussionSubject], limit: int
    ) -> list[Comment]:
        return [
            comment
            for comment in self.comments
            if comment.project_id == project_id and comment.subject in subjects
        ][:limit]


class InMemoryIssueRecords:
    def __init__(self) -> None:
        self.issues: dict[IssueId, Issue] = {}

    async def insert(self, issue: Issue) -> None:
        self.issues[issue.issue_id] = issue

    async def find(self, issue_id: IssueId) -> Issue | None:
        return self.issues.get(issue_id)

    async def list_for(
        self,
        project_id: ProjectId,
        subjects: Sequence[DiscussionSubject] | None,
        state: IssueState | None,
        limit: int,
    ) -> list[Issue]:
        return [
            issue
            for issue in self.issues.values()
            if issue.project_id == project_id
            and (subjects is None or issue.subject in subjects)
            and (state is None or issue.state is state)
        ][:limit]

    async def replace(self, issue: Issue) -> None:
        stored = self.issues.get(issue.issue_id)
        if stored is None or stored.revision != issue.revision - 1:
            raise DmwError(ErrorCode.CONTENT_VERSION_CONFLICT, "Moved.")
        self.issues[issue.issue_id] = issue


class InMemoryTermCandidateRecords:
    def __init__(self) -> None:
        self.candidates: dict[CandidateId, TermCandidate] = {}

    async def insert(self, candidate: TermCandidate) -> None:
        taken = any(
            (stored.change_set_id, stored.term, stored.target)
            == (candidate.change_set_id, candidate.term, candidate.target)
            for stored in self.candidates.values()
        )
        if candidate.candidate_id in self.candidates or taken:
            raise DmwError(ErrorCode.RESOURCE_ALREADY_EXISTS, "Taken.")
        self.candidates[candidate.candidate_id] = candidate

    async def find(self, candidate_id: CandidateId) -> TermCandidate | None:
        return self.candidates.get(candidate_id)

    async def list_for(self, change_set_id: ChangeSetId) -> list[TermCandidate]:
        return sorted(
            (c for c in self.candidates.values() if c.change_set_id == change_set_id),
            key=lambda c: (c.term, c.target),
        )

    async def replace(self, candidate: TermCandidate) -> None:
        stored = self.candidates.get(candidate.candidate_id)
        if stored is None or stored.revision != candidate.revision - 1:
            raise DmwError(ErrorCode.CONTENT_VERSION_CONFLICT, "Moved.")
        self.candidates[candidate.candidate_id] = candidate


class InMemoryReviewMarkRecords:
    def __init__(self) -> None:
        self.marks: dict[tuple[ChangeSetId, UserId, str], ReviewMark] = {}

    async def store(self, mark: ReviewMark) -> None:
        self.marks[mark.change_set_id, mark.reviewer, mark.unit_key] = mark

    async def find(
        self, change_set_id: ChangeSetId, reviewer: UserId, unit_key: str
    ) -> ReviewMark | None:
        return self.marks.get((change_set_id, reviewer, unit_key))

    async def list_for(self, change_set_id: ChangeSetId) -> list[ReviewMark]:
        return sorted(
            (m for m in self.marks.values() if m.change_set_id == change_set_id),
            key=lambda m: m.at,
        )


class InMemoryReviewRequestRecords:
    def __init__(self) -> None:
        self.requests: dict[ReviewRequestId, ReviewRequest] = {}

    async def insert(self, request: ReviewRequest) -> None:
        if request.request_id in self.requests:
            raise DmwError(ErrorCode.RESOURCE_ALREADY_EXISTS, "Taken.")
        self.requests[request.request_id] = request

    async def find(self, request_id: ReviewRequestId) -> ReviewRequest | None:
        return self.requests.get(request_id)

    async def list_for(self, change_set_id: ChangeSetId) -> list[ReviewRequest]:
        return sorted(
            (r for r in self.requests.values() if r.change_set_id == change_set_id),
            key=lambda r: r.at,
        )

    async def list_open_to(self, user: UserId, limit: int) -> list[ReviewRequest]:
        open_to = [r for r in self.requests.values() if r.asked == user and r.state == "open"]
        return sorted(open_to, key=lambda r: r.at, reverse=True)[:limit]

    async def replace(self, request: ReviewRequest) -> None:
        stored = self.requests.get(request.request_id)
        if stored is None or stored.revision != request.revision - 1:
            raise DmwError(ErrorCode.CONTENT_VERSION_CONFLICT, "Moved.")
        self.requests[request.request_id] = request


class InMemoryReviewSubjectRecords:
    def __init__(self) -> None:
        self.subjects: dict[ChangeSetId, ReviewSubject] = {}

    async def claim(self, subject: ReviewSubject) -> ReviewSubject:
        return self.subjects.setdefault(subject.change_set_id, subject)

    async def find(self, change_set_id: ChangeSetId) -> ReviewSubject | None:
        return self.subjects.get(change_set_id)


class InMemoryDerivedRecordRecords:
    def __init__(self) -> None:
        self.records: dict[tuple[str, str, VersionRef], DerivedRecord] = {}
        self.identities: dict[tuple[CollectionId, str], RecordIdentity] = {}
        self.sets: list[RecordSet] = []

    async def put_many(
        self,
        corpus_id: CollectionId,
        identity: RecordIdentity,
        records: Sequence[DerivedRecord],
        at: datetime,
    ) -> None:
        del at
        for record in records:
            self.records.setdefault((identity.kind, identity.digest, record.document), record)
        self.identities[corpus_id, identity.kind] = identity

    async def stored(
        self, kind: str, identity_digest: str, documents: Sequence[VersionRef]
    ) -> frozenset[VersionRef]:
        return frozenset(
            document for document in documents if (kind, identity_digest, document) in self.records
        )

    async def read(
        self, kind: str, identity_digest: str, document: VersionRef
    ) -> DerivedRecord | None:
        return self.records.get((kind, identity_digest, document))

    async def latest_identity(self, corpus_id: CollectionId, kind: str) -> RecordIdentity | None:
        return self.identities.get((corpus_id, kind))

    async def add_set(self, record_set: RecordSet) -> RecordSet:
        for existing in self.sets:
            if (existing.corpus_version, existing.kind, existing.identity_digest) == (
                record_set.corpus_version,
                record_set.kind,
                record_set.identity_digest,
            ):
                return existing
        self.sets.append(record_set)
        return record_set

    async def latest_set(self, corpus_version: CollectionVersionRef, kind: str) -> RecordSet | None:
        matching = [
            record_set
            for record_set in self.sets
            if record_set.corpus_version == corpus_version and record_set.kind == kind
        ]
        return max(matching, key=lambda record_set: record_set.published_at, default=None)


class InMemoryContentRecords:
    def __init__(self) -> None:
        self._derived_records = InMemoryDerivedRecordRecords()
        self._collections = InMemoryCollectionRecords()
        self._item_locations = InMemoryItemLocations()
        self._change_sets = InMemoryChangeSetRecords()
        self._check_runs = InMemoryCheckRunRecords()
        self._conflict_checks = InMemoryConflictCheckRecords()
        self.impact_decisions = InMemoryImpactDecisionRecords()
        self._review_decisions = InMemoryReviewDecisionRecords()
        self._comments = InMemoryCommentRecords()
        self._issues = InMemoryIssueRecords()
        self._term_candidates = InMemoryTermCandidateRecords()
        self._review_marks = InMemoryReviewMarkRecords()
        self._review_requests = InMemoryReviewRequestRecords()
        self._review_subjects = InMemoryReviewSubjectRecords()

    @property
    def collections(self) -> InMemoryCollectionRecords:
        return self._collections

    @property
    def item_locations(self) -> InMemoryItemLocations:
        return self._item_locations

    @property
    def change_sets(self) -> InMemoryChangeSetRecords:
        return self._change_sets

    @property
    def check_runs(self) -> InMemoryCheckRunRecords:
        return self._check_runs

    @property
    def conflict_checks(self) -> InMemoryConflictCheckRecords:
        return self._conflict_checks

    @property
    def review_decisions(self) -> InMemoryReviewDecisionRecords:
        return self._review_decisions

    @property
    def term_candidates(self) -> InMemoryTermCandidateRecords:
        return self._term_candidates

    @property
    def review_marks(self) -> InMemoryReviewMarkRecords:
        return self._review_marks

    @property
    def review_requests(self) -> InMemoryReviewRequestRecords:
        return self._review_requests

    @property
    def review_subjects(self) -> InMemoryReviewSubjectRecords:
        return self._review_subjects

    @property
    def comments(self) -> InMemoryCommentRecords:
        return self._comments

    @property
    def issues(self) -> InMemoryIssueRecords:
        return self._issues

    @property
    def derived_records(self) -> InMemoryDerivedRecordRecords:
        return self._derived_records

    async def ensure_ready(self) -> None:
        return None
