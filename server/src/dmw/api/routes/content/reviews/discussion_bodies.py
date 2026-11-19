"""Request and response bodies of comments and issues (docs/components/reviews.md R-7)."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Self

from pydantic import BaseModel, ConfigDict, Field

from dmw.content.public.reviews import IssueEvent, IssueState, SubjectKind
from dmw.kernel.images import PictureMediaType

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.content.public.reviews import Comment, Discussion, DiscussionImage, Issue, IssueId
    from dmw.kernel.ids import UserId

MAXIMUM_TITLE_CHARACTERS = 200
_SUBJECT_DESCRIPTION = (
    "A change set ID, an item ID, an ontology term's IRI, a Thread entry (<thread>#<number>) "
    "or a model or corpus version (<collection>@<commit>), as `subject_kind` says."
)


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class SubjectBody(_Body):
    subject_kind: SubjectKind
    subject: str = Field(min_length=1, max_length=2100, description=_SUBJECT_DESCRIPTION)


class CommentRequestBody(SubjectBody):
    body: str = Field(min_length=1, description="Markdown.")
    issue_id: str | None = Field(default=None, description="Set to comment on an issue.")
    at_version: str | None = Field(
        default=None, max_length=200, description="The version the author looked at, if any."
    )
    change_set_id: str | None = Field(
        default=None, description="The review the comment was written in, if any."
    )


class IssueRequestBody(SubjectBody):
    title: str = Field(min_length=1, max_length=MAXIMUM_TITLE_CHARACTERS)
    body: str = Field(default="", description="The first comment, Markdown; may be empty.")
    change_set_id: str | None = Field(default=None)


class ProblemReportBody(_Body):
    title: str = Field(min_length=1, max_length=MAXIMUM_TITLE_CHARACTERS)
    body: str = Field(default="", description="What happened, Markdown; may be empty.")


class IssueChangeBody(_Body):
    expected_revision: int = Field(ge=1, description="The issue revision the caller read.")
    reason: str = Field(min_length=1)


class CommentBody(_Body):
    comment_id: str
    subject_kind: SubjectKind
    subject: str
    issue_id: str | None
    at_version: str | None
    change_set_id: str | None
    author: str
    at: datetime
    body: str

    @classmethod
    def of(cls, comment: Comment) -> Self:
        return cls(
            comment_id=str(comment.comment_id),
            subject_kind=comment.subject.kind,
            subject=comment.subject.value,
            issue_id=str(comment.issue_id) if comment.issue_id is not None else None,
            at_version=comment.at_version,
            change_set_id=str(comment.change_set_id) if comment.change_set_id else None,
            author=str(comment.author),
            at=comment.at,
            body=comment.body,
        )


class IssueHistoryEntryBody(_Body):
    event: IssueEvent
    actor: str
    at: datetime
    reason: str


class DiscussionImageBody(_Body):
    image_id: str
    media_type: PictureMediaType
    uploaded_by: str
    at: datetime

    @classmethod
    def of(cls, image: DiscussionImage) -> Self:
        return cls(
            image_id=str(image.image_id),
            media_type=image.media_type,
            uploaded_by=str(image.uploaded_by),
            at=image.at,
        )


class IssueBody(_Body):
    issue_id: str
    subject_kind: SubjectKind
    subject: str
    title: str
    state: IssueState
    revision: int
    opened_by: str
    opened_at: datetime
    change_set_id: str | None
    history: list[IssueHistoryEntryBody]
    images: list[DiscussionImageBody] = Field(
        description="Pictures added to it (F13), oldest first; each is read by its own address."
    )

    @classmethod
    def of(cls, issue: Issue, images: Sequence[DiscussionImage] = ()) -> Self:
        return cls(
            issue_id=str(issue.issue_id),
            subject_kind=issue.subject.kind,
            subject=issue.subject.value,
            title=issue.title,
            state=issue.state,
            revision=issue.revision,
            opened_by=str(issue.opened_by),
            opened_at=issue.opened_at,
            change_set_id=str(issue.change_set_id) if issue.change_set_id else None,
            history=[
                IssueHistoryEntryBody(
                    event=entry.event, actor=str(entry.actor), at=entry.at, reason=entry.reason
                )
                for entry in issue.history
            ],
            images=[DiscussionImageBody.of(image) for image in images],
        )


class DiscussionBody(_Body):
    comments: list[CommentBody] = Field(description="Oldest first.")
    issues: list[IssueBody] = Field(description="Oldest first.")
    names: dict[str, str] = Field(
        description="The display name of each person who wrote, opened or changed something "
        "in it, by user ID, members or not: a problem report's author need not be a member "
        "of the project that reads it (W-08c)."
    )

    @classmethod
    def of(
        cls,
        discussion: Discussion,
        names: Mapping[UserId, str],
        images: Mapping[IssueId, Sequence[DiscussionImage]],
    ) -> Self:
        return cls(
            comments=[CommentBody.of(comment) for comment in discussion.comments],
            issues=[
                IssueBody.of(issue, images.get(issue.issue_id, ())) for issue in discussion.issues
            ],
            names={str(user_id): name for user_id, name in names.items()},
        )


def people_of(discussion: Discussion) -> set[UserId]:
    """Everyone a discussion names: who wrote each comment, opened each issue, or changed one."""
    return {
        *(comment.author for comment in discussion.comments),
        *(issue.opened_by for issue in discussion.issues),
        *(entry.actor for issue in discussion.issues for entry in issue.history),
    }


class OpenedIssueBody(_Body):
    issue: IssueBody
    first_comment: CommentBody | None
