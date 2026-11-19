"""Content records over the kernel's document-collection port (MongoDB in the MVP).

Collections: `content_collections` (`collections_mongo.py`), `content_item_locations`,
`content_change_sets` (`change_sets_mongo.py`),
`content_check_runs` (`check_runs_mongo.py`), `content_conflict_checks`,
`content_review_decisions`, `content_comments`, `content_issues` and
`content_discussion_images` (their own modules), and
the derived derived records (`derived_records_mongo.py`).
Indexes are created once by `ensure_ready`, which the content service calls before it reads
or writes, so a database that was down at startup is prepared on first use.
"""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Final, final

from dmw.content.discussions.model import SubjectKind
from dmw.content.persistence.candidates_mongo import (
    TERM_CANDIDATES_COLLECTION_NAME,
    MongoTermCandidateRecords,
)
from dmw.content.persistence.change_sets_mongo import (
    CHANGE_SETS_COLLECTION_NAME,
    MongoChangeSetRecords,
)
from dmw.content.persistence.check_runs_mongo import (
    CHECK_RUNS_COLLECTION_NAME,
    MongoCheckRunRecords,
)
from dmw.content.persistence.collections_mongo import (
    COLLECTIONS_COLLECTION_NAME,
    MongoCollectionRecords,
)
from dmw.content.persistence.conflict_checks_mongo import (
    CONFLICT_CHECKS_COLLECTION_NAME,
    MongoConflictCheckRecords,
)
from dmw.content.persistence.derived_records_mongo import (
    DERIVED_RECORDS_COLLECTION_NAME,
    RECORD_IDENTITIES_COLLECTION_NAME,
    RECORD_SETS_COLLECTION_NAME,
    MongoDerivedRecordRecords,
)
from dmw.content.persistence.discussion_images_mongo import (
    DISCUSSION_IMAGES_COLLECTION_NAME,
    MongoDiscussionImageRecords,
)
from dmw.content.persistence.discussions_mongo import (
    COMMENTS_COLLECTION_NAME,
    ISSUES_COLLECTION_NAME,
    MongoCommentRecords,
    MongoIssueRecords,
)
from dmw.content.persistence.impact_decisions_mongo import (
    IMPACT_DECISIONS_COLLECTION_NAME,
    MongoImpactDecisionRecords,
)
from dmw.content.persistence.item_locations_mongo import MongoItemLocations
from dmw.content.persistence.review_decisions_mongo import (
    REVIEW_DECISIONS_COLLECTION_NAME,
    MongoReviewDecisionRecords,
)
from dmw.content.persistence.review_marks_mongo import (
    REVIEW_MARKS_COLLECTION_NAME,
    MongoReviewMarkRecords,
)
from dmw.content.persistence.review_requests_mongo import (
    REVIEW_REQUESTS_COLLECTION_NAME,
    MongoReviewRequestRecords,
)
from dmw.content.persistence.review_subjects_mongo import (
    REVIEW_SUBJECTS_COLLECTION_NAME,
    MongoReviewSubjectRecords,
)
from dmw.kernel.persistence.documents import SortDirection

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.kernel.ids import ChangeSetId, ThreadId
    from dmw.kernel.persistence.documents import Document
    from dmw.kernel.persistence.ports import DatabaseConnection

ITEM_LOCATIONS_COLLECTION_NAME: Final = "content_item_locations"


@final
class MongoContentRecords:
    """The record stores over one database connection, and their index setup."""

    __slots__ = (
        "_collections",
        "_discussions",
        "_ready",
        "_ready_lock",
        "_review_records",
        "_subjects",
        "change_sets",
        "check_runs",
        "collections",
        "comments",
        "conflict_checks",
        "derived_records",
        "discussion_images",
        "impact_decisions",
        "issues",
        "item_locations",
        "review_decisions",
        "review_marks",
        "review_requests",
        "review_subjects",
        "term_candidates",
    )

    def __init__(self, connection: DatabaseConnection) -> None:
        collections_collection = connection.document_collection(COLLECTIONS_COLLECTION_NAME)
        change_sets_collection = connection.document_collection(CHANGE_SETS_COLLECTION_NAME)
        check_runs_collection = connection.document_collection(CHECK_RUNS_COLLECTION_NAME)
        conflict_checks_collection = connection.document_collection(CONFLICT_CHECKS_COLLECTION_NAME)
        impact_decisions_collection = connection.document_collection(
            IMPACT_DECISIONS_COLLECTION_NAME
        )
        decisions_collection = connection.document_collection(REVIEW_DECISIONS_COLLECTION_NAME)
        comments_collection = connection.document_collection(COMMENTS_COLLECTION_NAME)
        issues_collection = connection.document_collection(ISSUES_COLLECTION_NAME)
        images_collection = connection.document_collection(DISCUSSION_IMAGES_COLLECTION_NAME)
        candidates_collection = connection.document_collection(TERM_CANDIDATES_COLLECTION_NAME)
        marks_collection = connection.document_collection(REVIEW_MARKS_COLLECTION_NAME)
        requests_collection = connection.document_collection(REVIEW_REQUESTS_COLLECTION_NAME)
        subjects_collection = connection.document_collection(REVIEW_SUBJECTS_COLLECTION_NAME)
        records_collection = connection.document_collection(DERIVED_RECORDS_COLLECTION_NAME)
        identities_collection = connection.document_collection(RECORD_IDENTITIES_COLLECTION_NAME)
        record_sets_collection = connection.document_collection(RECORD_SETS_COLLECTION_NAME)
        self._collections: Final = (
            (collections_collection, MongoCollectionRecords.INDEXES),
            (change_sets_collection, MongoChangeSetRecords.INDEXES),
            (check_runs_collection, MongoCheckRunRecords.INDEXES),
            (conflict_checks_collection, MongoConflictCheckRecords.INDEXES),
            (decisions_collection, MongoReviewDecisionRecords.INDEXES),
            (impact_decisions_collection, MongoImpactDecisionRecords.INDEXES),
            (comments_collection, MongoCommentRecords.INDEXES),
            (issues_collection, MongoIssueRecords.INDEXES),
            (images_collection, MongoDiscussionImageRecords.INDEXES),
            (candidates_collection, MongoTermCandidateRecords.INDEXES),
            (marks_collection, MongoReviewMarkRecords.INDEXES),
            (requests_collection, MongoReviewRequestRecords.INDEXES),
            (subjects_collection, MongoReviewSubjectRecords.INDEXES),
            (records_collection, MongoDerivedRecordRecords.RECORD_INDEXES),
            (identities_collection, MongoDerivedRecordRecords.IDENTITY_INDEXES),
            (record_sets_collection, MongoDerivedRecordRecords.SET_INDEXES),
        )
        self.collections: Final = MongoCollectionRecords(collections_collection)
        self.item_locations: Final = MongoItemLocations(
            connection.document_collection(ITEM_LOCATIONS_COLLECTION_NAME)
        )
        self.change_sets: Final = MongoChangeSetRecords(change_sets_collection)
        self.check_runs: Final = MongoCheckRunRecords(check_runs_collection)
        self.conflict_checks: Final = MongoConflictCheckRecords(conflict_checks_collection)
        self.impact_decisions: Final = MongoImpactDecisionRecords(impact_decisions_collection)
        self.review_decisions: Final = MongoReviewDecisionRecords(decisions_collection)
        self.comments: Final = MongoCommentRecords(comments_collection)
        self.issues: Final = MongoIssueRecords(issues_collection)
        self.discussion_images: Final = MongoDiscussionImageRecords(images_collection)
        self.term_candidates: Final = MongoTermCandidateRecords(candidates_collection)
        self.review_marks: Final = MongoReviewMarkRecords(marks_collection)
        self.review_requests: Final = MongoReviewRequestRecords(requests_collection)
        self.review_subjects: Final = MongoReviewSubjectRecords(subjects_collection)
        self.derived_records: Final = MongoDerivedRecordRecords(
            records_collection, identities_collection, record_sets_collection
        )
        self._review_records: Final = (
            decisions_collection,
            marks_collection,
            requests_collection,
            check_runs_collection,
            conflict_checks_collection,
            impact_decisions_collection,
            candidates_collection,
        )
        """What a change set's review records about it, by `change_set_id`."""
        self._subjects: Final = subjects_collection
        self._discussions: Final = (comments_collection, issues_collection)
        self._ready: Final = asyncio.Event()
        self._ready_lock: Final = asyncio.Lock()

    async def discussion_in(self, change_set_id: ChangeSetId) -> tuple[str, ...]:
        about: Document = {
            "$or": [
                {"change_set_id": change_set_id.value},
                {"subject_kind": SubjectKind.CHANGE_SET.value, "subject": str(change_set_id)},
            ]
        }
        found: list[str] = []
        for collection in self._discussions:
            documents = await collection.find_many(
                about, sort=(("_id", SortDirection.ASCENDING),), limit=None, fields=("_id",)
            )
            found.extend(str(document["_id"]) for document in documents)
        return tuple(found)

    async def remove_review_records(
        self, change_set_id: ChangeSetId, *, claimed_by: Sequence[ThreadId]
    ) -> None:
        await self._subjects.delete_many(
            {"_id": change_set_id.value, "thread_id": {"$in": [t.value for t in claimed_by]}}
        )
        for collection in self._review_records:
            await collection.delete_many({"change_set_id": change_set_id.value})

    async def ensure_ready(self) -> None:
        if self._ready.is_set():
            return
        async with self._ready_lock:
            if self._ready.is_set():
                return
            for collection, indexes in self._collections:
                await collection.ensure_indexes(indexes)
            self._ready.set()
