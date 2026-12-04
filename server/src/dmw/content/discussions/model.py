"""Comments and issues, and the subjects they are attached to (reviews.md R-7).

A subject names what is discussed by reference, in its canonical text form, so a
discussion follows the item, term, Thread entry or version it is about (FR-VERSION-6).
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, replace
from enum import StrEnum
from typing import TYPE_CHECKING, Final, Self, final

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ChangeSetId, ItemId, TypedIdentifier
from dmw.kernel.images import picture_media_type
from dmw.kernel.refs import CollectionVersionRef, ThreadEntryRef
from dmw.kernel.state_machine import StateMachine, Transition

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.kernel.ids import ProjectId, UserId
    from dmw.kernel.images import PictureMediaType

_ABSOLUTE_IRI_SCHEME_END: Final = ":"
MAXIMUM_IRI_CHARACTERS: Final = 2000


class SubjectKind(StrEnum):
    CHANGE_SET = "change_set"
    ITEM = "item"
    ONTOLOGY_TERM = "ontology_term"
    THREAD_ENTRY = "thread_entry"
    COLLECTION_VERSION = "collection_version"


@dataclass(frozen=True, slots=True)
class DiscussionSubject:
    """What a comment or issue is about. `value` is the canonical form of its reference."""

    kind: SubjectKind
    value: str

    @classmethod
    def parse(cls, kind: SubjectKind, text: str) -> Self:
        """The subject in canonical form; `INVALID_VALUE` if `text` is no reference of the
        kind."""
        try:
            match kind:
                case SubjectKind.CHANGE_SET:
                    value = str(ChangeSetId.parse(text))
                case SubjectKind.ITEM:
                    value = str(ItemId.parse(text))
                case SubjectKind.THREAD_ENTRY:
                    value = str(ThreadEntryRef.parse(text))
                case SubjectKind.COLLECTION_VERSION:
                    value = str(CollectionVersionRef.parse(text))
                case SubjectKind.ONTOLOGY_TERM:
                    value = _checked_iri(text)
        except DmwError as error:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                f"The subject is not a valid {kind.value.replace('_', ' ')} reference.",
                details={"field": "subject", "subject_kind": kind.value},
                cause=error,
            ) from error
        return cls(kind=kind, value=value)


def _checked_iri(text: str) -> str:
    scheme, separator, rest = text.partition(_ABSOLUTE_IRI_SCHEME_END)
    if (
        not separator
        or not scheme
        or not scheme[0].isalpha()
        or not rest
        or len(text) > MAXIMUM_IRI_CHARACTERS
        or any(character.isspace() or character in '<>"{}|^`\\' for character in text)
    ):
        raise DmwError(ErrorCode.INVALID_VALUE, "An ontology term is an absolute IRI.")
    return text


@final
class CommentId(TypedIdentifier):
    __slots__ = ()


@final
class IssueId(TypedIdentifier):
    __slots__ = ()


@final
class DiscussionImageId(TypedIdentifier):
    __slots__ = ()


MAXIMUM_IMAGES_PER_ISSUE: Final = 5


@dataclass(frozen=True, slots=True, kw_only=True)
class DiscussionImage:
    """A picture on an issue (F13): what a problem report shows beside its text. Its bytes
    are read only when the picture itself is shown; its name is its ID, never the client's."""

    image_id: DiscussionImageId
    issue_id: IssueId
    project_id: ProjectId
    uploaded_by: UserId
    at: datetime
    media_type: PictureMediaType
    sha256: str


def discussion_image(
    issue: Issue, content: bytes, *, uploaded_by: UserId, at: datetime
) -> DiscussionImage:
    """The picture `content` would be on `issue`; refused as `picture_media_type` refuses,
    and `PERMISSION_DENIED` for anyone but the one who opened the issue."""
    if uploaded_by != issue.opened_by:
        raise DmwError(
            ErrorCode.PERMISSION_DENIED,
            "Only the person who opened an issue adds pictures to it.",
            details={"issue_id": str(issue.issue_id)},
        )
    return DiscussionImage(
        image_id=DiscussionImageId.generate(),
        issue_id=issue.issue_id,
        project_id=issue.project_id,
        uploaded_by=uploaded_by,
        at=at,
        media_type=picture_media_type(content),
        sha256=hashlib.sha256(content).hexdigest(),
    )


def too_many_images() -> DmwError:
    return DmwError(
        ErrorCode.INVALID_VALUE,
        f"An issue has at most {MAXIMUM_IMAGES_PER_ISSUE} pictures.",
        details={"field": "images", "maximum": MAXIMUM_IMAGES_PER_ISSUE},
    )


@dataclass(frozen=True, slots=True)
class Comment:
    """One comment; never changed (MVP, Q-47)."""

    comment_id: CommentId
    project_id: ProjectId
    subject: DiscussionSubject
    issue_id: IssueId | None
    at_version: str | None
    """The `VersionRef`, `CollectionVersionRef` or head the author looked at, if any."""
    change_set_id: ChangeSetId | None
    """The review it was written in, if any."""
    author: UserId
    at: datetime
    body: str


class IssueState(StrEnum):
    OPEN = "open"
    RESOLVED = "resolved"


class IssueEvent(StrEnum):
    RESOLVE = "resolve"
    REOPEN = "reopen"


ISSUE_STATE_MACHINE: Final = StateMachine(
    name="issue",
    transitions=[
        Transition(IssueState.OPEN, IssueEvent.RESOLVE, IssueState.RESOLVED),
        Transition(IssueState.RESOLVED, IssueEvent.REOPEN, IssueState.OPEN),
    ],
)


@dataclass(frozen=True, slots=True)
class IssueHistoryEntry:
    event: IssueEvent
    actor: UserId
    at: datetime
    reason: str


@dataclass(frozen=True, slots=True)
class Issue:
    """An issue: a titled discussion with a state. `revision` counts writes."""

    issue_id: IssueId
    project_id: ProjectId
    subject: DiscussionSubject
    title: str
    state: IssueState
    revision: int
    opened_by: UserId
    opened_at: datetime
    change_set_id: ChangeSetId | None
    history: tuple[IssueHistoryEntry, ...]

    def after(self, entry: IssueHistoryEntry) -> Issue:
        """The issue after `entry`'s event, through the state machine."""
        return replace(
            self,
            state=ISSUE_STATE_MACHINE.apply(self.state, entry.event),
            revision=self.revision + 1,
            history=(*self.history, entry),
        )


@dataclass(frozen=True, slots=True)
class Discussion:
    """Comments and issues on some subjects, oldest first."""

    comments: tuple[Comment, ...]
    issues: tuple[Issue, ...]
