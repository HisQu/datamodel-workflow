"""Comments and issues on any item (docs/components/reviews.md R-7, FR-VERSION-6).

Reading needs `read_project`; writing, resolving and reopening need `comment`. A subject
must belong to the project: module B says for change sets, items and versions, module C for
Thread entries; a term belongs to every project that discusses it. A picture on an issue is
read by whoever may read the issue's project; problem reports and their pictures are written
in `problem_reports.py` (F13).

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from typing import Final

from fastapi import APIRouter, Request, Response

from dmw.accounts import Action
from dmw.api.pictures import PICTURE_RESPONSE
from dmw.api.problem_responses import problem_response_documentation
from dmw.api.resources import application_resources
from dmw.api.routes.content.dependencies import (
    CONTENT_READ_RESPONSES,
    CONTENT_WRITE_RESPONSES,
    Caller,
    ContentCaller,
)
from dmw.api.routes.content.reviews.discussion_bodies import (
    CommentBody,
    CommentRequestBody,
    DiscussionBody,
    IssueBody,
    IssueChangeBody,
    IssueRequestBody,
    OpenedIssueBody,
    people_of,
)
from dmw.content.public.reviews import (
    Discussion,
    DiscussionImageId,
    DiscussionSubject,
    IssueEvent,
    IssueId,
    IssueState,
    SubjectKind,
)
from dmw.content.public.services import review_subjects as review_discussion_subjects
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ChangeSetId, ProjectId
from dmw.kernel.refs import ThreadEntryRef

DISCUSSION_WRITE_RESPONSES: Final[dict[int | str, dict[str, object]]] = {
    **CONTENT_WRITE_RESPONSES,
    409: problem_response_documentation(
        "`content_version_conflict` (the issue changed; read it again) or "
        "`illegal_state_transition`."
    ),
    422: problem_response_documentation("`request_validation_failed` or `invalid_value`."),
}

discussions_router = APIRouter(tags=["discussions"])


@discussions_router.get(
    "/projects/{project_id}/discussion",
    summary="Comments and issues on one subject, oldest first",
    responses=CONTENT_READ_RESPONSES,
)
async def read_discussion(
    project_id: str, subject_kind: SubjectKind, subject: str, request: Request, caller: Caller
) -> DiscussionBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    parsed = await _subject_of_project(project, subject_kind, subject, request, caller)
    return await _discussion_body(
        await caller.content.discussions.discussion_of(project, (parsed,)), caller
    )


@discussions_router.get(
    "/content/change-sets/{change_set_id}/discussion",
    summary="A review's discussion: on the change set, its items, terms and origin",
    responses=CONTENT_READ_RESPONSES,
)
async def read_review_discussion(change_set_id: str, caller: Caller) -> DiscussionBody:
    change_set = ChangeSetId.parse(change_set_id)
    _, collection = await caller.content.project_change_sets.project_change_set(change_set)
    await caller.require(Action.READ_PROJECT, collection.project_id)
    view = await caller.content.project_change_sets.change_set_view(change_set)
    discussion = await caller.content.discussions.discussion_of(
        collection.project_id, review_discussion_subjects(view)
    )
    return await _discussion_body(discussion, caller)


@discussions_router.post(
    "/projects/{project_id}/comments",
    summary="Comment on a subject, or on an issue",
    status_code=201,
    responses=DISCUSSION_WRITE_RESPONSES,
)
async def add_comment(
    project_id: str, body: CommentRequestBody, request: Request, caller: Caller
) -> CommentBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.COMMENT, project)
    subject = await _subject_of_project(project, body.subject_kind, body.subject, request, caller)
    comment = await caller.content.discussions.comment(
        project_id=project,
        subject=subject,
        body=body.body,
        issue_id=IssueId.parse(body.issue_id) if body.issue_id is not None else None,
        at_version=body.at_version,
        change_set_id=await _context_change_set(project, body.change_set_id, caller),
        actor=caller.principal.user_id,
    )
    return CommentBody.of(comment)


@discussions_router.post(
    "/projects/{project_id}/issues",
    summary="Open an issue on a subject",
    status_code=201,
    responses=DISCUSSION_WRITE_RESPONSES,
)
async def open_issue(
    project_id: str, body: IssueRequestBody, request: Request, caller: Caller
) -> OpenedIssueBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.COMMENT, project)
    subject = await _subject_of_project(project, body.subject_kind, body.subject, request, caller)
    issue, first_comment = await caller.content.discussions.open_issue(
        project_id=project,
        subject=subject,
        title=body.title,
        body=body.body,
        change_set_id=await _context_change_set(project, body.change_set_id, caller),
        actor=caller.principal.user_id,
    )
    return OpenedIssueBody(
        issue=IssueBody.of(issue),
        first_comment=CommentBody.of(first_comment) if first_comment is not None else None,
    )


@discussions_router.get(
    "/projects/{project_id}/issues",
    summary="The project's issues, oldest first",
    responses=CONTENT_READ_RESPONSES,
)
async def list_issues(
    project_id: str, caller: Caller, state: IssueState | None = None
) -> list[IssueBody]:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    discussions = caller.content.discussions
    issues = await discussions.issues_of_project(project, state=state)
    images = await discussions.images_of([issue.issue_id for issue in issues])
    return [IssueBody.of(issue, images.get(issue.issue_id, ())) for issue in issues]


@discussions_router.post(
    "/issues/{issue_id}/resolve",
    summary="Resolve an issue, on the revision the caller read",
    responses=DISCUSSION_WRITE_RESPONSES,
)
async def resolve_issue(issue_id: str, body: IssueChangeBody, caller: Caller) -> IssueBody:
    return await _change_issue(issue_id, IssueEvent.RESOLVE, body, caller)


@discussions_router.post(
    "/issues/{issue_id}/reopen",
    summary="Reopen a resolved issue, on the revision the caller read",
    responses=DISCUSSION_WRITE_RESPONSES,
)
async def reopen_issue(issue_id: str, body: IssueChangeBody, caller: Caller) -> IssueBody:
    return await _change_issue(issue_id, IssueEvent.REOPEN, body, caller)


async def _change_issue(
    issue_id: str, event: IssueEvent, body: IssueChangeBody, caller: ContentCaller
) -> IssueBody:
    issue = await caller.content.discussions.issue(IssueId.parse(issue_id))
    await caller.require(Action.COMMENT, issue.project_id)
    changed = await caller.content.discussions.change_issue(
        issue.issue_id,
        event=event,
        expected_revision=body.expected_revision,
        reason=body.reason,
        actor=caller.principal.user_id,
    )
    images = await caller.content.discussions.images_of([changed.issue_id])
    return IssueBody.of(changed, images.get(changed.issue_id, ()))


@discussions_router.get(
    "/issues/{issue_id}/images/{image_id}",
    summary="A picture on an issue, for whoever may read the issue's project",
    response_class=Response,
    responses={**CONTENT_READ_RESPONSES, 200: PICTURE_RESPONSE},
)
async def read_issue_image(issue_id: str, image_id: str, caller: Caller) -> Response:
    discussions = caller.content.discussions
    issue = await discussions.issue(IssueId.parse(issue_id))
    await caller.require(Action.READ_PROJECT, issue.project_id)
    image, content = await discussions.image(issue.issue_id, DiscussionImageId.parse(image_id))
    # Shown in place, named by DMW's own ID. Asked again on every use: who may read the
    # project, and whether the picture is still there, can change.
    disposition = f'inline; filename="{image.image_id}.{image.media_type.extension}"'
    return Response(
        content=content,
        media_type=image.media_type.value,
        headers={"Cache-Control": "private, no-cache", "Content-Disposition": disposition},
    )


async def _discussion_body(discussion: Discussion, caller: ContentCaller) -> DiscussionBody:
    """The discussion with its people's display names, from A, read after the caller was
    allowed to read the discussion itself."""
    names = await caller.accounts.users.display_names(people_of(discussion))
    images = await caller.content.discussions.images_of(
        [issue.issue_id for issue in discussion.issues]
    )
    return DiscussionBody.of(discussion, names, images)


async def _subject_of_project(
    project_id: ProjectId,
    kind: SubjectKind,
    text: str,
    request: Request,
    caller: ContentCaller,
) -> DiscussionSubject:
    """The subject, if it belongs to the project; `RESOURCE_NOT_FOUND` otherwise."""
    subject = DiscussionSubject.parse(kind, text)
    if kind is SubjectKind.THREAD_ENTRY:
        thread = await application_resources(request).threads.reads.record(
            ThreadEntryRef.parse(subject.value).thread_id
        )
        owner: ProjectId | None = thread.project_id
    else:
        owner = await caller.content.discussions.owning_project(subject)
    if owner is not None and owner != project_id:
        raise DmwError(
            ErrorCode.RESOURCE_NOT_FOUND,
            "The project has nothing with this reference.",
            details={"resource_kind": kind.value, "subject": subject.value},
        )
    return subject


async def _context_change_set(
    project_id: ProjectId, change_set_id: str | None, caller: ContentCaller
) -> ChangeSetId | None:
    if change_set_id is None:
        return None
    change_set = ChangeSetId.parse(change_set_id)
    _, collection = await caller.content.project_change_sets.project_change_set(change_set)
    if collection.project_id != project_id:
        raise DmwError(
            ErrorCode.RESOURCE_NOT_FOUND,
            "The project has no change set with this ID.",
            details={"resource_kind": "change_set", "change_set_id": change_set_id},
        )
    return change_set
