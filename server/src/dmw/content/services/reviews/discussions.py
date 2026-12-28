"""Comments and issues on any item (reviews.md R-7, FR-VERSION-6).

Comments are written once. Issues change state only through their state machine and only
on the revision the caller read. Whether the caller may write, and whether a subject
belongs to the project, is checked by the API before these calls (a Thread entry's project
is module C's to say). Which subjects a reader reads is asked here on every read
(`SubjectReading`): a comment or issue on any other is left out, or not found.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.content.discussions.model import (
    MAXIMUM_IMAGES_PER_ISSUE,
    Comment,
    CommentId,
    Discussion,
    DiscussionSubject,
    Issue,
    IssueEvent,
    IssueHistoryEntry,
    IssueId,
    IssueState,
    SubjectKind,
    discussion_image,
    too_many_images,
)
from dmw.content.domain.project_items import ListedTripleDiff
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId, ItemId
from dmw.kernel.refs import CollectionVersionRef

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Sequence

    from dmw.content.discussions.model import DiscussionImage, DiscussionImageId
    from dmw.content.domain.project_items import ChangeSetView
    from dmw.content.services.context import ContentContext
    from dmw.kernel.ids import ProjectId, UserId

MAXIMUM_ISSUE_TITLE_CHARACTERS = 200

type SubjectReading = Callable[
    [ProjectId, Sequence[DiscussionSubject]], Awaitable[Sequence[DiscussionSubject]]
]
"""Which of these subjects of the project the reader reads. Module B checks no permissions,
and who reads a Run is module C's to say; every read of a discussion gives one."""


async def EVERY_SUBJECT(  # noqa: N802 - a constant
    project_id: ProjectId, subjects: Sequence[DiscussionSubject]
) -> Sequence[DiscussionSubject]:
    """For what is no person's read of a discussion: an issue the caller has already read, and
    what keeps a Run from its removal, which counts every comment whoever asks."""
    del project_id
    return subjects


@final
class DiscussionService:
    __slots__ = ("_context",)

    def __init__(self, context: ContentContext) -> None:
        self._context = context

    async def comment(  # noqa: PLR0913 - one comment, by keyword
        self,
        *,
        project_id: ProjectId,
        subject: DiscussionSubject,
        body: str,
        issue_id: IssueId | None,
        at_version: str | None,
        change_set_id: ChangeSetId | None,
        actor: UserId,
    ) -> Comment:
        """Add a comment; on an issue, the issue must be on the same subject."""
        self._check_text(body, self._context.maximum_comment_characters, "body")
        await self._context.records.ensure_ready()
        if issue_id is not None:
            issue = await self.issue(issue_id, reads=EVERY_SUBJECT)
            if issue.project_id != project_id or issue.subject != subject:
                raise DmwError(
                    ErrorCode.INVALID_VALUE,
                    "A comment on an issue has the issue's subject.",
                    details={"field": "issue_id"},
                )
        comment = Comment(
            comment_id=CommentId.generate(),
            project_id=project_id,
            subject=subject,
            issue_id=issue_id,
            at_version=at_version,
            change_set_id=change_set_id,
            author=actor,
            at=self._context.now(),
            body=body,
        )
        await self._context.records.comments.insert(comment)
        return comment

    async def open_issue(  # noqa: PLR0913 - one issue, by keyword
        self,
        *,
        project_id: ProjectId,
        subject: DiscussionSubject,
        title: str,
        body: str,
        change_set_id: ChangeSetId | None,
        actor: UserId,
    ) -> tuple[Issue, Comment | None]:
        """Open an issue, with `body` as its first comment if it is not empty. Both are
        checked before anything is written, so a refused issue leaves nothing behind."""
        self._check_text(title, MAXIMUM_ISSUE_TITLE_CHARACTERS, "title")
        if body.strip():
            self._check_text(body, self._context.maximum_comment_characters, "body")
        await self._context.records.ensure_ready()
        issue = Issue(
            issue_id=IssueId.generate(),
            project_id=project_id,
            subject=subject,
            title=title.strip(),
            state=IssueState.OPEN,
            revision=1,
            opened_by=actor,
            opened_at=self._context.now(),
            change_set_id=change_set_id,
            history=(),
        )
        await self._context.records.issues.insert(issue)
        first = (
            await self.comment(
                project_id=project_id,
                subject=subject,
                body=body,
                issue_id=issue.issue_id,
                at_version=None,
                change_set_id=change_set_id,
                actor=actor,
            )
            if body.strip()
            else None
        )
        return issue, first

    async def issue(self, issue_id: IssueId, *, reads: SubjectReading) -> Issue:
        """The issue; not found if there is none, or on a subject the reader doesn't read."""
        await self._context.records.ensure_ready()
        issue = await self._context.records.issues.find(issue_id)
        if issue is None or not await reads(issue.project_id, (issue.subject,)):
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "No issue has this ID.",
                details={"resource_kind": "issue", "issue_id": str(issue_id)},
            )
        return issue

    async def add_image(
        self, issue_id: IssueId, content: bytes, *, actor: UserId
    ) -> DiscussionImage:
        """Add a picture to an issue (F13), as `discussion_image` allows, up to
        `MAXIMUM_IMAGES_PER_ISSUE`: a picture past the limit, even one sent at the same time
        as another, is taken back and refused."""
        image = discussion_image(
            await self.issue(issue_id, reads=EVERY_SUBJECT),
            content,
            uploaded_by=actor,
            at=self._context.now(),
        )
        images = self._context.records.discussion_images
        await images.insert(image, content)
        if await images.count_for(issue_id) > MAXIMUM_IMAGES_PER_ISSUE:
            await images.delete(image.image_id)
            raise too_many_images()
        return image

    async def images_of(
        self, issue_ids: Sequence[IssueId]
    ) -> dict[IssueId, tuple[DiscussionImage, ...]]:
        """The pictures on each of these issues, oldest first, without their bytes."""
        await self._context.records.ensure_ready()
        found: dict[IssueId, tuple[DiscussionImage, ...]] = {}
        for image in await self._context.records.discussion_images.list_for(issue_ids):
            found[image.issue_id] = (*found.get(image.issue_id, ()), image)
        return found

    async def image(
        self, issue_id: IssueId, image_id: DiscussionImageId
    ) -> tuple[DiscussionImage, bytes]:
        """A picture on the issue, with its bytes; not found if it is on no such issue."""
        await self._context.records.ensure_ready()
        found = await self._context.records.discussion_images.find(image_id)
        if found is None or found[0].issue_id != issue_id:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "The issue has no picture with this ID.",
                details={"resource_kind": "image", "image_id": str(image_id)},
            )
        return found

    async def remove_image(self, image: DiscussionImage) -> None:
        await self._context.records.discussion_images.delete(image.image_id)

    async def change_issue(
        self,
        issue_id: IssueId,
        *,
        event: IssueEvent,
        expected_revision: int,
        reason: str,
        actor: UserId,
    ) -> Issue:
        """Resolve or reopen, on exactly the revision the caller read."""
        issue = await self.issue(issue_id, reads=EVERY_SUBJECT)
        if issue.revision != expected_revision:
            raise DmwError(
                ErrorCode.CONTENT_VERSION_CONFLICT,
                "The issue has changed since it was read; read it again.",
                details={"issue_id": str(issue_id), "revision": issue.revision},
            )
        self._check_text(reason, self._context.maximum_comment_characters, "reason")
        updated = issue.after(
            IssueHistoryEntry(event=event, actor=actor, at=self._context.now(), reason=reason)
        )
        await self._context.records.issues.replace(updated)
        return updated

    async def owning_project(self, subject: DiscussionSubject) -> ProjectId | None:
        """The project a content subject belongs to; `None` for terms (they belong to every
        project that uses them) and Thread entries (module C's to say). Not found if the
        change set, item or version does not exist."""
        records = self._context.records
        await records.ensure_ready()
        match subject.kind:
            case SubjectKind.CHANGE_SET:
                record = await records.change_sets.find(ChangeSetId.parse(subject.value))
                collection_id = record.collection_id if record is not None else None
            case SubjectKind.ITEM:
                collection_id = await records.item_locations.collection_of(
                    ItemId.parse(subject.value)
                )
            case SubjectKind.COLLECTION_VERSION:
                collection_id = CollectionVersionRef.parse(subject.value).collection_id
            case SubjectKind.ONTOLOGY_TERM | SubjectKind.THREAD_ENTRY:
                return None
        collection = (
            await records.collections.find(collection_id) if collection_id is not None else None
        )
        if collection is None:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "Nothing in DMW has this reference.",
                details={"resource_kind": subject.kind.value, "subject": subject.value},
            )
        return collection.project_id

    async def discussion_of(
        self,
        project_id: ProjectId,
        subjects: Sequence[DiscussionSubject],
        *,
        reads: SubjectReading,
    ) -> Discussion:
        """Comments and issues on any of the subjects the reader reads, oldest first."""
        await self._context.records.ensure_ready()
        limit = self._context.maximum_listed_discussion_entries
        unique = tuple(await reads(project_id, tuple(dict.fromkeys(subjects))))
        records = self._context.records
        return Discussion(
            comments=tuple(await records.comments.list_for(project_id, unique, limit)),
            issues=tuple(await records.issues.list_for(project_id, unique, None, limit)),
        )

    @staticmethod
    def _check_text(text: str, maximum: int, field: str) -> None:
        if not text.strip() or len(text) > maximum:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                f"The {field} must have 1 to {maximum} characters.",
                details={"field": field},
            )

    async def issues_of_project(
        self, project_id: ProjectId, *, state: IssueState | None, reads: SubjectReading
    ) -> list[Issue]:
        """The project's issues on subjects the reader reads, oldest first. An issue left out
        takes no place in the list: the next one that is read does."""
        await self._context.records.ensure_ready()
        limit = self._context.maximum_listed_discussion_entries
        listed: list[Issue] = []
        last: Issue | None = None
        while True:
            page = await self._context.records.issues.list_for(
                project_id, None, state, limit, after=last
            )
            read = frozenset(
                await reads(project_id, tuple(dict.fromkeys(issue.subject for issue in page)))
            )
            listed.extend(issue for issue in page if issue.subject in read)
            if len(page) < limit or len(listed) >= limit:
                return listed[:limit]
            last = page[-1]


def review_subjects(view: ChangeSetView) -> tuple[DiscussionSubject, ...]:
    """The subjects a review's discussion gathers (R-7): the change set, its touched items
    and terms, and the Thread entries it was saved from."""
    record = view.record
    terms = sorted(
        {
            term
            for item in view.diff.items
            if isinstance(item.content, ListedTripleDiff)
            for term in item.content.touched_terms
        }
    )
    origin = record.origin.thread_entries if record.origin is not None else ()
    return (
        DiscussionSubject(kind=SubjectKind.CHANGE_SET, value=str(record.change_set_id)),
        *(
            DiscussionSubject(kind=SubjectKind.ITEM, value=str(item.item_id))
            for item in view.diff.items
        ),
        *(DiscussionSubject(kind=SubjectKind.ONTOLOGY_TERM, value=term) for term in terms),
        *(DiscussionSubject(kind=SubjectKind.THREAD_ENTRY, value=str(entry)) for entry in origin),
    )
