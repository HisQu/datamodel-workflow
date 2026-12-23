"""The smart-HTTP route of DMW's Git host.

A Git client authenticates with HTTP Basic: any user name, and a Git token as the password
(`git clone https://x:<token>@host/git/<collection id>.git`). A wrong or expired token is
`401` and no bytes of any repository. The token names its project; a repository of another
project does not exist for it. Module A then decides `read_repository` and
`push_repository`, and module B's push policy decides which refs a push may move.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

import base64
import binascii
from http import HTTPStatus

from fastapi import APIRouter, Request, Response
from fastapi.responses import StreamingResponse

from dmw.accounts import Action
from dmw.api.resources import git_access_of, resources_of
from dmw.content.public.git_host import GitHttpRequest, GitSmartHttp, Pusher
from dmw.content.public.versioning import CollectionKind, CollectionRecord
from dmw.kernel.config import HostingSettings
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import CollectionId, ProjectId

REPOSITORY_SUFFIX = ".git"
_CHALLENGE = 'Basic realm="DMW Git", charset="UTF-8"'


def git_router(settings: HostingSettings) -> APIRouter:
    router = APIRouter(tags=["git"])

    @router.api_route(
        "/git/{repository_name}/{service_path:path}",
        methods=["GET", "POST"],
        include_in_schema=False,
    )
    async def serve(request: Request, repository_name: str, service_path: str) -> Response:
        token = _password_of(request.headers.get("authorization", ""))
        if token is None:
            return _unauthorized()
        resources = resources_of(request)
        access = git_access_of(request)
        grant = await access.authenticate(token)
        if grant is None:
            return _unauthorized()
        record = await _record_of(request, repository_name, grant.project_id)
        if not await access.can(grant.principal, Action.READ_REPOSITORY, record.project_id):
            raise DmwError(ErrorCode.PERMISSION_DENIED, "You may not read this repository.")
        may_push = await access.can(grant.principal, Action.PUSH_REPOSITORY, record.project_id)
        pusher = Pusher(
            user_id=grant.principal.user_id,
            is_source_maintainer=record.kind is CollectionKind.SOURCE
            and await resources.review_authority.maintains_source(
                grant.principal, record.project_id, record.collection_id
            ),
        )
        content_length = request.headers.get("content-length")
        git_request = GitHttpRequest(
            service_path=service_path,
            method=request.method,
            query_string=request.url.query,
            content_type=request.headers.get("content-type"),
            content_encoding=request.headers.get("content-encoding"),
            content_length=int(content_length)
            if content_length and content_length.isdigit()
            else None,
            user=str(grant.principal.user_id),
            may_push=may_push,
        )
        # The push shares the disk's count with uploads being received (`DiskHeadroom`).
        disk = resources.content.source_imports.disk
        answer = await GitSmartHttp(resources.content.hosting, settings, disk).handle(
            record, pusher, git_request, request.stream()
        )
        return StreamingResponse(
            answer.body, status_code=answer.status, headers=dict(answer.headers)
        )

    return router


async def _record_of(
    request: Request, repository_name: str, project_id: ProjectId
) -> CollectionRecord:
    if not repository_name.endswith(REPOSITORY_SUFFIX):
        raise DmwError(ErrorCode.RESOURCE_NOT_FOUND, "No repository has this address.")
    repository_id = CollectionId.parse(repository_name.removesuffix(REPOSITORY_SUFFIX))
    record = await resources_of(request).content.hosting.describe(repository_id)
    if record.project_id != project_id:
        raise DmwError(ErrorCode.RESOURCE_NOT_FOUND, "No repository has this address.")
    return record


def _unauthorized() -> Response:
    return Response(status_code=HTTPStatus.UNAUTHORIZED, headers={"WWW-Authenticate": _CHALLENGE})


def _password_of(header: str) -> str | None:
    scheme, _, value = header.partition(" ")
    if scheme.lower() != "basic" or not value.strip():
        return None
    try:
        decoded = base64.b64decode(value.strip(), validate=True).decode("utf-8")
    except (binascii.Error, UnicodeDecodeError):
        return None
    _, separator, password = decoded.partition(":")
    return password if separator and password else None
