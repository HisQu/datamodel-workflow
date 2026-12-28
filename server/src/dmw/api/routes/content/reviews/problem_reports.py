"""Problem reports (F13, FR-VERSION-6, W-08): an issue on the installation's DMW project, on
the DMW version the server runs, with the pictures its reporter adds.

Any signed-in person reports (`report_problem`), outside any Run: a problem report has no
subject step, so its writes are this file's own and not a step command's (ADR-0026-D6 does not
reach them; the one-owner check names this file). Every write here is about a problem report:
a picture is added to, or removed from, an issue on the installation's DMW project only. The
reporter adds a picture, each as the raw body of its own request (`dmw.api.pictures`); the
one who added it, or whoever manages the installation, removes it. Problem reports live in the
installation's own project, where no project permission changes anything (ADR-0037 D5), so "an
administrator" is the installation's. Reading a
picture is a discussion's read (`discussions.py`).

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from http import HTTPStatus
from typing import Final

from fastapi import APIRouter, Request

from dmw.accounts import Action, InstallationResource
from dmw.api.pictures import PICTURE_REQUEST_BODY, PICTURE_UPLOAD_RESPONSES, picture_body
from dmw.api.problem_responses import problem_response_documentation
from dmw.api.routes.content.dependencies import CONTENT_READ_RESPONSES, Caller, ContentCaller
from dmw.api.routes.content.reviews.discussion_bodies import (
    DiscussionImageBody,
    IssueBody,
    ProblemReportBody,
)
from dmw.api.routes.content.reviews.discussions import DISCUSSION_WRITE_RESPONSES, SubjectsRead
from dmw.content.public.reviews import (
    MAXIMUM_IMAGES_PER_ISSUE,
    DiscussionImageId,
    DiscussionSubject,
    Issue,
    IssueId,
    SubjectKind,
)
from dmw.content.public.services import SubjectReading
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId
from dmw.kernel.images import PICTURE_LIMIT_TEXT
from dmw.kernel.refs import CollectionVersionRef

problem_reports_router = APIRouter(prefix="/problem-reports", tags=["discussions"])

_NOT_INSTALLED: Final = problem_response_documentation(
    "`dependency_unavailable`: a new installation's first start has not installed its DMW "
    "project yet."
)
_ADD_IMAGE_RESPONSES: Final[dict[int | str, dict[str, object]]] = {
    **CONTENT_READ_RESPONSES,
    **PICTURE_UPLOAD_RESPONSES,
    403: problem_response_documentation(
        "`permission_denied`: only the one who reported the problem adds pictures."
    ),
    422: problem_response_documentation(
        "`invalid_value`: not a PNG, JPEG or WebP image, or the report has "
        f"{MAXIMUM_IMAGES_PER_ISSUE} pictures already."
    ),
    503: _NOT_INSTALLED,
}


@problem_reports_router.post(
    "",
    summary="Report a problem with DMW: an issue on the installation's DMW project",
    status_code=201,
    responses={**DISCUSSION_WRITE_RESPONSES, 503: _NOT_INSTALLED},
)
async def report_problem(body: ProblemReportBody, caller: Caller) -> IssueBody:
    await caller.accounts.access.require(
        caller.principal, Action.REPORT_PROBLEM, InstallationResource()
    )
    project = await _dmw_project(caller)
    running = await _running_version(caller, project)
    issue, _ = await caller.content.discussions.open_issue(
        project_id=project,
        subject=DiscussionSubject.parse(SubjectKind.COLLECTION_VERSION, str(running)),
        title=body.title,
        body=body.body,
        change_set_id=None,
        actor=caller.principal.user_id,
    )
    return IssueBody.of(issue)


@problem_reports_router.post(
    "/{issue_id}/images",
    summary=(
        f"Add a picture to a problem you reported: PNG, JPEG or WebP, at most "
        f"{PICTURE_LIMIT_TEXT}, {MAXIMUM_IMAGES_PER_ISSUE} per report"
    ),
    status_code=HTTPStatus.CREATED,
    responses=_ADD_IMAGE_RESPONSES,
    openapi_extra={"requestBody": PICTURE_REQUEST_BODY},
)
async def add_image(
    issue_id: str, request: Request, caller: Caller, reads: SubjectsRead
) -> DiscussionImageBody:
    report = await _problem_report(issue_id, caller, reads)
    image = await caller.content.discussions.add_image(
        report.issue_id, await picture_body(request), actor=caller.principal.user_id
    )
    return DiscussionImageBody.of(image)


@problem_reports_router.delete(
    "/{issue_id}/images/{image_id}",
    summary="Remove a picture: the one who added it, or whoever manages the installation",
    status_code=HTTPStatus.NO_CONTENT,
    responses={**CONTENT_READ_RESPONSES, 503: _NOT_INSTALLED},
)
async def remove_image(issue_id: str, image_id: str, caller: Caller, reads: SubjectsRead) -> None:
    report = await _problem_report(issue_id, caller, reads)
    discussions = caller.content.discussions
    image, _ = await discussions.image(report.issue_id, DiscussionImageId.parse(image_id))
    if image.uploaded_by != caller.principal.user_id:
        await caller.accounts.access.require(
            caller.principal, Action.MANAGE_INSTALLATION, InstallationResource()
        )
    await discussions.remove_image(image)


async def _dmw_project(caller: ContentCaller) -> ProjectId:
    """The installation's DMW project, a stored fact from its first start on: also while a
    later start reloads the library."""
    project = await caller.accounts.installation.dmw_project()
    if project is None:
        raise _still_installing()
    return project


async def _running_version(caller: ContentCaller, project: ProjectId) -> CollectionVersionRef:
    """The DMW version the server runs: the DMW project's latest, once the end of its first
    load has started it; not while a new installation still loads it."""
    if await caller.content.project_starts.started_at(project) is None:
        raise _still_installing()
    return await caller.content.project_content.latest_version(project)


def _still_installing() -> DmwError:
    return DmwError(
        ErrorCode.DEPENDENCY_UNAVAILABLE,
        "This new installation is still installing its DMW project; report again in a moment.",
        details={"dependency": "dmw_project"},
    )


async def _problem_report(issue_id: str, caller: ContentCaller, reads: SubjectReading) -> Issue:
    """The issue, if it is a problem report: an issue on the installation's DMW project, on a
    subject the caller reads. Any other issue is no problem report, whatever the caller may do
    elsewhere, and is answered as one that does not exist, word for word."""
    project = await _dmw_project(caller)
    try:
        issue: Issue | None = await caller.content.discussions.issue(
            IssueId.parse(issue_id), reads=reads
        )
    except DmwError as error:
        if error.code is not ErrorCode.RESOURCE_NOT_FOUND:
            raise
        issue = None
    if issue is None or issue.project_id != project:
        raise DmwError(
            ErrorCode.RESOURCE_NOT_FOUND,
            "No problem report has this ID.",
            details={"resource_kind": "problem_report", "issue_id": issue_id},
        )
    return issue
