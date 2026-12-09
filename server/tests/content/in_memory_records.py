"""In-memory content records, with the same contracts as the MongoDB adapters.

Lets the Git-side tests run without a database. The MongoDB adapters are tested against
the same expectations in `test_content_records_mongo.py`.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from dmw.content.public.reviews import DiscussionSubject, SubjectKind
from dmw.content.public.versioning import STATES_THAT_TAKE_COMMITS, CollectionKind
from dmw.kernel.errors import DmwError, ErrorCode
from tests.content.in_memory_derived_records import InMemoryDerivedRecordRecords
from tests.content.in_memory_review_records import (
    InMemoryImpactDecisionRecords,
    InMemoryReviewDecisionRecords,
    InMemoryReviewMarkRecords,
    InMemoryReviewRequestRecords,
    InMemoryReviewSubjectRecords,
)

if TYPE_CHECKING:
    from collections.abc import Sequence
    from datetime import datetime

    from dmw.content.public.project import CheckRun
    from dmw.content.public.reviews import (
        CandidateId,
        Comment,
        ConflictCheckRun,
        DiscussionImage,
        DiscussionImageId,
        Issue,
        IssueId,
        IssueState,
        ReviewDecisionId,
        TermCandidate,
    )
    from dmw.content.public.versioning import ChangeSetRecord, ChangeSetState, CollectionRecord
    from dmw.kernel.ids import ChangeSetId, CollectionId, ItemId, ProjectId, ThreadId, UserId
    from dmw.kernel.refs import GitObjectId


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

    async def list_of_kind(self, kind: CollectionKind) -> list[CollectionRecord]:
        return sorted(
            (record for record in self.records.values() if record.kind is kind),
            key=lambda record: record.created_at,
        )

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

    async def lives_in(self, item_id: ItemId, collection_ids: Sequence[CollectionId]) -> bool:
        return self.locations.get(item_id) in collection_ids


class InMemoryChangeSetRecords:
    def __init__(self) -> None:
        self.records: dict[ChangeSetId, ChangeSetRecord] = {}

    async def insert(self, record: ChangeSetRecord) -> None:
        key = record.client_key
        same_key = [  # as the indexes `one_proposal_per_caller_key` and `..._shared_key` see it
            stored
            for stored in self.records.values()
            if key is not None
            and stored.collection_id == record.collection_id
            and stored.client_key == key
            and (stored.opened_by == record.opened_by or (record.key_shared and stored.key_shared))
        ]
        if record.change_set_id in self.records or same_key:
            raise DmwError(ErrorCode.RESOURCE_ALREADY_EXISTS, "Taken.")
        self.records[record.change_set_id] = record

    async def find(self, change_set_id: ChangeSetId) -> ChangeSetRecord | None:
        return self.records.get(change_set_id)

    async def list_from_threads(self, thread_ids: Sequence[ThreadId]) -> list[ChangeSetRecord]:
        return sorted(
            (
                record
                for record in self.records.values()
                if record.origin is not None
                and any(entry.thread_id in thread_ids for entry in record.origin.thread_entries)
            ),
            key=lambda record: str(record.change_set_id),
        )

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
                and not record.key_shared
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

    async def find_by_shared_key(
        self, collection_id: CollectionId, client_key: str
    ) -> ChangeSetRecord | None:
        shared = (r for r in self.records.values() if r.key_shared and r.client_key == client_key)
        return next((r for r in shared if r.collection_id == collection_id), None)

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

    async def delete_erasing(self, change_set_id: ChangeSetId) -> bool:
        stored = self.records.get(change_set_id)
        if stored is None or stored.erasing is None:
            return False
        del self.records[change_set_id]
        return True

    async def list_with_outbox(self, limit: int) -> list[ChangeSetRecord]:
        matching = [
            record
            for record in self.records.values()
            if record.pending_decisions or record.undelivered_outcomes or record.undelivered_answers
        ]
        return sorted(matching, key=lambda record: record.opened_at)[:limit]

    async def list_open(self, limit: int) -> list[ChangeSetRecord]:
        matching = [r for r in self.records.values() if r.state in STATES_THAT_TAKE_COMMITS]
        return sorted(matching, key=lambda r: r.opened_at)[:limit]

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

    async def list_for_change_set(self, change_set_id: ChangeSetId) -> list[CheckRun]:
        return [run for run in self.runs if run.change_set_id == change_set_id]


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


class InMemoryDiscussionImageRecords:
    def __init__(self) -> None:
        self.images: dict[DiscussionImageId, tuple[DiscussionImage, bytes]] = {}

    async def insert(self, image: DiscussionImage, content: bytes) -> None:
        self.images[image.image_id] = (image, content)

    async def count_for(self, issue_id: IssueId) -> int:
        return sum(image.issue_id == issue_id for image, _ in self.images.values())

    async def list_for(self, issue_ids: Sequence[IssueId]) -> list[DiscussionImage]:
        return [image for image, _ in self.images.values() if image.issue_id in issue_ids]

    async def find(self, image_id: DiscussionImageId) -> tuple[DiscussionImage, bytes] | None:
        return self.images.get(image_id)

    async def delete(self, image_id: DiscussionImageId) -> bool:
        return self.images.pop(image_id, None) is not None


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
        self._discussion_images = InMemoryDiscussionImageRecords()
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
    def discussion_images(self) -> InMemoryDiscussionImageRecords:
        return self._discussion_images

    @property
    def derived_records(self) -> InMemoryDerivedRecordRecords:
        return self._derived_records

    async def ensure_ready(self) -> None:
        return None

    async def discussion_in(self, change_set_id: ChangeSetId) -> tuple[str, ...]:
        about = DiscussionSubject(kind=SubjectKind.CHANGE_SET, value=str(change_set_id))
        return (
            *(
                str(c.comment_id)
                for c in self._comments.comments
                if c.change_set_id == change_set_id or c.subject == about
            ),
            *(
                str(i.issue_id)
                for i in self._issues.issues.values()
                if i.change_set_id == change_set_id or i.subject == about
            ),
        )

    async def remove_review_records(
        self, change_set_id: ChangeSetId, *, claimed_by: Sequence[ThreadId]
    ) -> None:
        subjects = self._review_subjects.subjects
        if (subject := subjects.get(change_set_id)) and subject.thread_id in claimed_by:
            del subjects[change_set_id]
        decisions = self._review_decisions
        decisions.decisions = [d for d in decisions.decisions if d.change_set_id != change_set_id]
        impacts = self.impact_decisions
        impacts.decisions = [d for d in impacts.decisions if d.change_set_id != change_set_id]
        marks = self._review_marks.marks
        for mark_key in [mark_key for mark_key in marks if mark_key[0] == change_set_id]:
            del marks[mark_key]
        requests = self._review_requests.requests
        for request_id in [i for i, r in requests.items() if r.change_set_id == change_set_id]:
            del requests[request_id]
        self._check_runs.runs = [
            r for r in self._check_runs.runs if r.change_set_id != change_set_id
        ]
        conflicts = self._conflict_checks
        conflicts.runs = [r for r in conflicts.runs if r.change_set_id != change_set_id]
        candidates = self._term_candidates.candidates
        for candidate_id in [i for i, c in candidates.items() if c.change_set_id == change_set_id]:
            del candidates[candidate_id]
