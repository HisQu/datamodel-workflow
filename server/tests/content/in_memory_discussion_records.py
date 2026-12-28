"""In-memory records of comments, issues and their pictures, with the same contracts as the
MongoDB adapters (`in_memory_records.py`)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.public.reviews import (
        Comment,
        DiscussionImage,
        DiscussionImageId,
        DiscussionSubject,
        Issue,
        IssueId,
        IssueState,
    )
    from dmw.kernel.ids import ProjectId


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
        *,
        after: Issue | None = None,
    ) -> list[Issue]:
        found = [
            issue
            for issue in self.issues.values()
            if issue.project_id == project_id
            and (subjects is None or issue.subject in subjects)
            and (state is None or issue.state is state)
        ]
        start = 0 if after is None else found.index(after) + 1
        return found[start : start + limit]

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
