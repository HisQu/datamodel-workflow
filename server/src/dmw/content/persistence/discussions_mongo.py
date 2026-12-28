"""Comments and issues over the document-collection port (`content_comments`,
`content_issues`). Comments are written once; issues change only conditionally on their
revision (reviews.md R-7)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Final, final

from pydantic import Field

from dmw.content.discussions.model import (
    Comment,
    CommentId,
    DiscussionSubject,
    Issue,
    IssueEvent,
    IssueHistoryEntry,
    IssueId,
    IssueState,
    SubjectKind,
)
from dmw.content.persistence.record_support import require_inserted
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId, ProjectId, UserId
from dmw.kernel.persistence.documents import IndexDefinition, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.kernel.persistence.documents import Document, DocumentCollection

COMMENTS_COLLECTION_NAME: Final = "content_comments"
ISSUES_COLLECTION_NAME: Final = "content_issues"
_SUBJECT_INDEX_KEYS: Final = (
    ("project_id", SortDirection.ASCENDING),
    ("subject_kind", SortDirection.ASCENDING),
    ("subject", SortDirection.ASCENDING),
)


class _CommentDocument(StoredDocument):
    id: uuid.UUID = Field(alias="_id")
    project_id: uuid.UUID
    subject_kind: SubjectKind
    subject: str
    issue_id: uuid.UUID | None
    at_version: str | None
    change_set_id: uuid.UUID | None
    author: uuid.UUID
    at: datetime
    body: str


class _IssueHistoryDocument(StoredDocument):
    event: IssueEvent
    actor: uuid.UUID
    at: datetime
    reason: str


class _IssueDocument(StoredDocument):
    id: uuid.UUID = Field(alias="_id")
    project_id: uuid.UUID
    subject_kind: SubjectKind
    subject: str
    title: str
    state: IssueState
    revision: int
    opened_by: uuid.UUID
    opened_at: datetime
    change_set_id: uuid.UUID | None
    history: tuple[_IssueHistoryDocument, ...]


def _subjects_query(project_id: ProjectId, subjects: Sequence[DiscussionSubject]) -> Document:
    return {
        "project_id": project_id.value,
        "$or": [
            {"subject_kind": subject.kind.value, "subject": subject.value} for subject in subjects
        ],
    }


@final
class MongoCommentRecords:
    __slots__ = ("_collection",)

    INDEXES: Final = (
        IndexDefinition(
            name="project_subject_at", keys=(*_SUBJECT_INDEX_KEYS, ("at", SortDirection.ASCENDING))
        ),
    )

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def insert(self, comment: Comment) -> None:
        stored = _CommentDocument(
            id=comment.comment_id.value,
            project_id=comment.project_id.value,
            subject_kind=comment.subject.kind,
            subject=comment.subject.value,
            issue_id=comment.issue_id.value if comment.issue_id is not None else None,
            at_version=comment.at_version,
            change_set_id=comment.change_set_id.value if comment.change_set_id else None,
            author=comment.author.value,
            at=comment.at,
            body=comment.body,
        )
        require_inserted(await self._collection.insert_one(stored.to_document()), "comment")

    async def list_for(
        self, project_id: ProjectId, subjects: Sequence[DiscussionSubject], limit: int
    ) -> list[Comment]:
        if not subjects:
            return []
        documents = await self._collection.find_many(
            _subjects_query(project_id, subjects),
            sort=[("at", SortDirection.ASCENDING), ("_id", SortDirection.ASCENDING)],
            limit=limit,
        )
        return [_comment(document) for document in documents]


@final
class MongoIssueRecords:
    __slots__ = ("_collection",)

    INDEXES: Final = (
        IndexDefinition(
            name="project_subject_opened_at",
            keys=(*_SUBJECT_INDEX_KEYS, ("opened_at", SortDirection.ASCENDING)),
        ),
    )

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def insert(self, issue: Issue) -> None:
        document = _issue_document(issue).to_document()
        require_inserted(await self._collection.insert_one(document), "issue")

    async def find(self, issue_id: IssueId) -> Issue | None:
        document = await self._collection.find_one({"_id": issue_id.value})
        return None if document is None else _issue(document)

    async def list_for(
        self,
        project_id: ProjectId,
        subjects: Sequence[DiscussionSubject] | None,
        state: IssueState | None,
        limit: int,
        *,
        after: Issue | None = None,
    ) -> list[Issue]:
        if subjects is not None and not subjects:
            return []
        query: Document = (
            _subjects_query(project_id, subjects)
            if subjects is not None
            else {"project_id": project_id.value}
        )
        if state is not None:
            query["state"] = state.value
        if after is not None:
            following: Document = {
                "$or": [
                    {"opened_at": {"$gt": after.opened_at}},
                    {"opened_at": after.opened_at, "_id": {"$gt": after.issue_id.value}},
                ]
            }
            query = {"$and": [query, following]}
        documents = await self._collection.find_many(
            query,
            sort=[("opened_at", SortDirection.ASCENDING), ("_id", SortDirection.ASCENDING)],
            limit=limit,
        )
        return [_issue(document) for document in documents]

    async def replace(self, issue: Issue) -> None:
        document = _issue_document(issue).to_document()
        del document["_id"]
        replaced = await self._collection.update_one(
            {"_id": issue.issue_id.value, "revision": issue.revision - 1}, {"$set": document}
        )
        if not replaced:
            raise DmwError(
                ErrorCode.CONTENT_VERSION_CONFLICT,
                "The issue was changed by someone else meanwhile; read it again.",
                details={"issue_id": str(issue.issue_id)},
            )


def _comment(document: Document) -> Comment:
    stored = _CommentDocument.from_document(document)
    return Comment(
        comment_id=CommentId(stored.id),
        project_id=ProjectId(stored.project_id),
        subject=DiscussionSubject(kind=stored.subject_kind, value=stored.subject),
        issue_id=IssueId(stored.issue_id) if stored.issue_id is not None else None,
        at_version=stored.at_version,
        change_set_id=ChangeSetId(stored.change_set_id) if stored.change_set_id else None,
        author=UserId(stored.author),
        at=stored.at,
        body=stored.body,
    )


def _issue_document(issue: Issue) -> _IssueDocument:
    return _IssueDocument(
        id=issue.issue_id.value,
        project_id=issue.project_id.value,
        subject_kind=issue.subject.kind,
        subject=issue.subject.value,
        title=issue.title,
        state=issue.state,
        revision=issue.revision,
        opened_by=issue.opened_by.value,
        opened_at=issue.opened_at,
        change_set_id=issue.change_set_id.value if issue.change_set_id is not None else None,
        history=tuple(
            _IssueHistoryDocument(
                event=entry.event, actor=entry.actor.value, at=entry.at, reason=entry.reason
            )
            for entry in issue.history
        ),
    )


def _issue(document: Document) -> Issue:
    stored = _IssueDocument.from_document(document)
    return Issue(
        issue_id=IssueId(stored.id),
        project_id=ProjectId(stored.project_id),
        subject=DiscussionSubject(kind=stored.subject_kind, value=stored.subject),
        title=stored.title,
        state=stored.state,
        revision=stored.revision,
        opened_by=UserId(stored.opened_by),
        opened_at=stored.opened_at,
        change_set_id=ChangeSetId(stored.change_set_id) if stored.change_set_id else None,
        history=tuple(
            IssueHistoryEntry(
                event=entry.event, actor=UserId(entry.actor), at=entry.at, reason=entry.reason
            )
            for entry in stored.history
        ),
    )
