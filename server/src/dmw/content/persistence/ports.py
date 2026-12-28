"""Ports for the app records of project content: what lives in MongoDB, not in Git.

Git holds the versioned content itself. These records hold what is not content: which
collections exist and to which project they belong, where each item lives, the state of
each change set, the check and conflict check runs on change-set heads, review decisions,
comments and issues (reviews.md).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Sequence
    from datetime import datetime

    from dmw.content.candidates.model import CandidateId, TermCandidate
    from dmw.content.conflicts.model import ConflictCheckRun
    from dmw.content.derived_records.model import DerivedRecord, RecordIdentity, RecordSet
    from dmw.content.discussions.model import (
        Comment,
        DiscussionImage,
        DiscussionImageId,
        DiscussionSubject,
        Issue,
        IssueId,
        IssueState,
    )
    from dmw.content.domain.change_sets import ChangeSetRecord, ChangeSetState
    from dmw.content.domain.collections import CollectionKind, CollectionRecord
    from dmw.content.domain.project_items import CheckRun
    from dmw.content.impact.model import ImpactRecord
    from dmw.content.reviews.marks import ReviewMark
    from dmw.content.reviews.model import ReviewDecision, ReviewDecisionId
    from dmw.content.reviews.requests import ReviewRequest, ReviewRequestId
    from dmw.content.reviews.subjects import ReviewSubject
    from dmw.kernel.ids import ChangeSetId, CollectionId, ItemId, ProjectId, ThreadId, UserId
    from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef


class CollectionRecords(Protocol):
    async def insert(self, record: CollectionRecord) -> None:
        """Store a new record; `RESOURCE_ALREADY_EXISTS` if its ID is taken, or if it is a
        second project content collection of its project (D-8)."""
        ...

    async def find(self, collection_id: CollectionId) -> CollectionRecord | None: ...

    async def list_for_project(
        self, project_id: ProjectId, kind: CollectionKind
    ) -> list[CollectionRecord]:
        """The project's collections of `kind`, oldest first."""
        ...

    async def archive(self, collection_id: CollectionId, at: datetime) -> bool:
        """Mark the collection archived; false if it is archived already or unknown."""
        ...

    async def list_of_kind(self, kind: CollectionKind) -> list[CollectionRecord]:
        """Every project's collections of `kind`, archived ones too, oldest first."""
        ...


class ItemLocations(Protocol):
    """Which collection each item lives in, so a bare `VersionRef` resolves (D-3)."""

    async def register(self, collection_id: CollectionId, item_ids: Sequence[ItemId]) -> None:
        """Record that the items live in the collection. Idempotent."""
        ...

    async def collection_of(self, item_id: ItemId) -> CollectionId | None: ...

    async def lives_in(self, item_id: ItemId, collection_ids: Sequence[CollectionId]) -> bool:
        """Whether the item lives in one of these collections. Where an item outside them
        lives is never returned: it answers as for an item that does not exist."""
        ...


class ChangeSetRecords(Protocol):
    async def find_by_client_key(
        self, collection_id: CollectionId, actor: UserId, client_key: str
    ) -> ChangeSetRecord | None:
        """`actor`'s own keyed proposal; never one under a key module B shares."""
        ...

    async def find_by_client_key_any_author(
        self, collection_id: CollectionId, client_key: str
    ) -> ChangeSetRecord | None:
        """A keyed proposal whoever opened it, for keys one module shares across curators."""
        ...

    async def find_by_shared_key(
        self, collection_id: CollectionId, client_key: str
    ) -> ChangeSetRecord | None:
        """The proposal under a key module B shares (`ChangeSetRecord.key_shared`)."""
        ...

    async def insert(self, record: ChangeSetRecord) -> None:
        """Store a new record; `RESOURCE_ALREADY_EXISTS` if its ID is taken."""
        ...

    async def find(self, change_set_id: ChangeSetId) -> ChangeSetRecord | None: ...

    async def list_from_threads(self, thread_ids: Sequence[ThreadId]) -> list[ChangeSetRecord]:
        """The change sets proposed from entries of these Threads (their origin)."""
        ...

    async def list_for_collection(
        self,
        collection_id: CollectionId,
        state: ChangeSetState | None,
        limit: int,
        *,
        with_pending_proposals: bool = False,
    ) -> list[ChangeSetRecord]:
        """The collection's change sets (in `state`, if given), newest first, without those
        whose proposal is pending (`ChangeSetRecord.proposal_pending`) unless
        `with_pending_proposals`; `limit` counts the change sets returned."""
        ...

    async def find_merged_at(
        self, collection_id: CollectionId, merge_commit: GitObjectId
    ) -> ChangeSetRecord | None:
        """The change set whose merge made `merge_commit`, if one did."""
        ...

    async def replace(self, record: ChangeSetRecord) -> None:
        """Store `record` if the stored one has revision `record.revision - 1`; otherwise
        raise `CONTENT_VERSION_CONFLICT` and change nothing."""
        ...

    async def delete_erasing(self, change_set_id: ChangeSetId) -> bool:
        """Delete the record only while it carries its erasure marker; True if it did."""
        ...

    async def list_with_outbox(self, limit: int) -> list[ChangeSetRecord]:
        """Records with pending decisions or undelivered notices, oldest first."""
        ...

    async def list_open(self, limit: int) -> list[ChangeSetRecord]:
        """Change sets that take commits (open or sent back), of every collection, oldest
        first: what the maintained items' rebuild sweep looks at (ADR-0044)."""
        ...

    async def clear_pending_decisions(
        self, change_set_id: ChangeSetId, decision_ids: Sequence[ReviewDecisionId]
    ) -> None:
        """Drop decisions copied to the decision log, the revision as it is. A write from an
        older read that still holds them has them copied again, which changes nothing."""
        ...

    async def clear_delivered(
        self, change_set_id: ChangeSetId, *, outcomes: Sequence[int], answers: Sequence[str]
    ) -> None:
        """Drop notices module C confirmed, the revision as it is. At worst a write from an
        older read has one delivered again, which its key makes harmless."""
        ...


class CheckRunRecords(Protocol):
    async def insert(self, run: CheckRun) -> None: ...

    async def latest_for(self, change_set_id: ChangeSetId, commit: GitObjectId) -> CheckRun | None:
        """The newest run on exactly this head of the change set."""
        ...

    async def list_for_change_set(self, change_set_id: ChangeSetId) -> list[CheckRun]:
        """Every run stored for the change set, oldest first: on its heads, and on its base
        where a review asked for the base's checks."""
        ...


class ConflictCheckRecords(Protocol):
    async def insert(self, run: ConflictCheckRun) -> None: ...

    async def latest_for(
        self, change_set_id: ChangeSetId, commit: GitObjectId
    ) -> ConflictCheckRun | None:
        """The newest conflict check on exactly this head of the change set."""
        ...


class ReviewDecisionRecords(Protocol):
    async def insert(self, decision: ReviewDecision) -> None:
        """Copy a decision from its change set's record; one copied before stays as it is."""
        ...

    async def find_by_answer_key(
        self, change_set_id: ChangeSetId, answer_key: str
    ) -> ReviewDecision | None: ...

    async def list_for(self, change_set_id: ChangeSetId) -> list[ReviewDecision]:
        """The change set's decisions, oldest first."""
        ...


class ImpactDecisionRecords(Protocol):
    """Append-only impact decisions and merge acknowledgements."""

    async def insert(self, decision: ImpactRecord) -> None:
        """Refuse a second decision for the same change set, module, kind and dependent."""
        ...

    async def list_for(self, change_set_id: ChangeSetId) -> list[ImpactRecord]:
        """Decisions and acknowledgements, oldest first."""
        ...


class TermCandidateRecords(Protocol):
    """Candidate proposals (curation-ui.md CU-6): one per change set, term and target."""

    async def insert(self, candidate: TermCandidate) -> None:
        """Store a new proposal; `RESOURCE_ALREADY_EXISTS` if its ID, or its change set, term
        and target, are taken."""
        ...

    async def find(self, candidate_id: CandidateId) -> TermCandidate | None: ...

    async def list_for(self, change_set_id: ChangeSetId) -> list[TermCandidate]:
        """The change set's proposals, by term, then target."""
        ...

    async def replace(self, candidate: TermCandidate) -> None:
        """Store `candidate` if the stored one has revision `candidate.revision - 1`;
        otherwise raise `CONTENT_VERSION_CONFLICT` and change nothing."""
        ...


class ReviewMarkRecords(Protocol):
    """Review marks (curation-ui.md CU-5): one per change set, reviewer and unit."""

    async def store(self, mark: ReviewMark) -> None:
        """Insert the mark, or replace the reviewer's mark on the same unit."""
        ...

    async def find(
        self, change_set_id: ChangeSetId, reviewer: UserId, unit_key: str
    ) -> ReviewMark | None: ...

    async def list_for(self, change_set_id: ChangeSetId) -> list[ReviewMark]:
        """The change set's marks, oldest first."""
        ...


class ReviewRequestRecords(Protocol):
    """Review requests (curation-ui.md CU-10): who asked whom to look at a change set."""

    async def insert(self, request: ReviewRequest) -> None:
        """Store a new request; `RESOURCE_ALREADY_EXISTS` if its ID is taken."""
        ...

    async def find(self, request_id: ReviewRequestId) -> ReviewRequest | None: ...

    async def list_for(self, change_set_id: ChangeSetId) -> list[ReviewRequest]:
        """The change set's requests, oldest first."""
        ...

    async def list_open_to(self, user: UserId, limit: int) -> list[ReviewRequest]:
        """The open requests to `user`, in every project, newest first."""
        ...

    async def replace(self, request: ReviewRequest) -> None:
        """Store `request` if the stored one has revision `request.revision - 1`; otherwise
        raise `CONTENT_VERSION_CONFLICT` and change nothing."""
        ...


class ReviewSubjectRecords(Protocol):
    """Each change set's review subject (ADR-0026-D3)."""

    async def claim(self, subject: ReviewSubject) -> ReviewSubject:
        """Store `subject` if its change set has none; return the stored one either way."""
        ...

    async def find(self, change_set_id: ChangeSetId) -> ReviewSubject | None: ...

    async def list_of_threads(self, thread_ids: Sequence[ThreadId]) -> list[ReviewSubject]:
        """The subjects these Threads' review steps claimed."""
        ...


class CommentRecords(Protocol):
    async def insert(self, comment: Comment) -> None: ...

    async def list_for(
        self, project_id: ProjectId, subjects: Sequence[DiscussionSubject], limit: int
    ) -> list[Comment]:
        """Comments on any of the subjects, oldest first."""
        ...


class IssueRecords(Protocol):
    async def insert(self, issue: Issue) -> None: ...

    async def find(self, issue_id: IssueId) -> Issue | None: ...

    async def list_for(
        self,
        project_id: ProjectId,
        subjects: Sequence[DiscussionSubject] | None,
        state: IssueState | None,
        limit: int,
        *,
        after: Issue | None = None,
    ) -> list[Issue]:
        """Issues on any of the subjects (all subjects if `None`), oldest first; with
        `after`, only those that follow that issue."""
        ...

    async def replace(self, issue: Issue) -> None:
        """Store `issue` if the stored one has revision `issue.revision - 1`; otherwise
        raise `CONTENT_VERSION_CONFLICT` and change nothing."""
        ...


class DiscussionImageRecords(Protocol):
    async def insert(self, image: DiscussionImage, content: bytes) -> None: ...

    async def count_for(self, issue_id: IssueId) -> int: ...

    async def list_for(self, issue_ids: Sequence[IssueId]) -> list[DiscussionImage]:
        """The pictures on these issues, oldest first, without their bytes."""
        ...

    async def find(self, image_id: DiscussionImageId) -> tuple[DiscussionImage, bytes] | None: ...

    async def delete(self, image_id: DiscussionImageId) -> bool: ...


class DerivedRecordRecords(Protocol):
    """Derived records and their complete sets (`content/derived_records`)."""

    async def put_many(
        self,
        corpus_id: CollectionId,
        identity: RecordIdentity,
        records: Sequence[DerivedRecord],
        at: datetime,
    ) -> None:
        """Store records not stored yet; a record already stored under its key stays as it
        was, so a repeat upload is harmless. Records the identity as the corpus's latest
        identity of its kind, also when `records` is empty."""
        ...

    async def stored(
        self, kind: str, identity_digest: str, documents: Sequence[VersionRef]
    ) -> frozenset[VersionRef]:
        """Which of `documents` have a record of this kind and identity."""
        ...

    async def read(
        self, kind: str, identity_digest: str, document: VersionRef
    ) -> DerivedRecord | None: ...

    async def latest_identity(self, corpus_id: CollectionId, kind: str) -> RecordIdentity | None:
        """The identity the corpus's records of this kind were last stored under."""
        ...

    async def add_set(self, record_set: RecordSet) -> RecordSet:
        """Record a complete set; if one is recorded for the same corpus version, kind and
        identity, that one stays and is returned."""
        ...

    async def latest_set(self, corpus_version: CollectionVersionRef, kind: str) -> RecordSet | None:
        """The complete set of this kind published last for exactly this corpus version."""
        ...


class ContentRecords(Protocol):
    """All record stores of project content, and their one-time setup."""

    @property
    def collections(self) -> CollectionRecords: ...

    @property
    def item_locations(self) -> ItemLocations: ...

    @property
    def change_sets(self) -> ChangeSetRecords: ...

    @property
    def check_runs(self) -> CheckRunRecords: ...

    @property
    def conflict_checks(self) -> ConflictCheckRecords: ...

    @property
    def review_decisions(self) -> ReviewDecisionRecords: ...

    @property
    def impact_decisions(self) -> ImpactDecisionRecords: ...

    @property
    def term_candidates(self) -> TermCandidateRecords: ...

    @property
    def review_marks(self) -> ReviewMarkRecords: ...

    @property
    def review_requests(self) -> ReviewRequestRecords: ...

    @property
    def review_subjects(self) -> ReviewSubjectRecords: ...

    @property
    def comments(self) -> CommentRecords: ...

    @property
    def issues(self) -> IssueRecords: ...

    @property
    def discussion_images(self) -> DiscussionImageRecords: ...

    @property
    def derived_records(self) -> DerivedRecordRecords: ...

    async def ensure_ready(self) -> None:
        """Prepare storage (indexes) once; cheap after the first call."""
        ...

    async def discussion_in(self, change_set_id: ChangeSetId) -> tuple[str, ...]:
        """The IDs of the comments and issues about the change set or written in its review."""
        ...

    async def remove_review_records(
        self, change_set_id: ChangeSetId, *, claimed_by: Sequence[ThreadId]
    ) -> None:
        """Remove what the change set's review recorded about it: its review subject, if one
        of `claimed_by` claimed it, its decisions, marks, requests, check runs, conflict
        checks, impact decisions and term candidates; never its comments or issues, nor its
        own record. Only for a change set being erased; what is gone changes nothing."""
        ...
