"""DMW's Git host: sources, the project's workspace, pull mirrors, Git tokens and
`ref_updated` events (ADR-0022, built provisionally, awaiting acceptance).

Creating a source, setting its mirror and archiving need curator management in the project
(`manage_curators`); the project workspace needs `propose_change`; reading needs
`read_repository`. No `from __future__ import annotations`: FastAPI reads route annotations
at runtime.
"""

from http import HTTPStatus
from typing import Annotated

from fastapi import APIRouter, Query, Request, Response

from dmw.accounts import Action
from dmw.api.resources import git_access_of, workspace_notifier_of
from dmw.api.routes.content.dependencies import (
    CONTENT_READ_RESPONSES,
    CONTENT_WRITE_RESPONSES,
    Caller,
    ContentCaller,
)
from dmw.api.routes.content.git_host.hosting_bodies import (
    GitTokenBody,
    GitTokenRequestBody,
    MirrorFetchBody,
    MirrorSettingsBody,
    MountChangeBody,
    MountCreationBody,
    RefUpdatedBody,
    RepositoryBody,
    RepositoryCreationBody,
    WorkspaceBody,
)
from dmw.content.public.git_host import MirrorIn, user_branch
from dmw.content.public.versioning import CollectionKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import CollectionId, ProjectId

hosting_router = APIRouter(tags=["git host"])

_MAXIMUM_EVENTS = 500


@hosting_router.post(
    "/projects/{project_id}/sources",
    summary="Create a source repository DMW hosts",
    status_code=HTTPStatus.CREATED,
    responses=CONTENT_WRITE_RESPONSES,
)
async def create_source(
    project_id: str, body: RepositoryCreationBody, caller: Caller
) -> RepositoryBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.MANAGE_CURATORS, project)
    record = await caller.content.hosting.create(
        project_id=project,
        kind=CollectionKind.SOURCE,
        name=body.name,
        actor=caller.principal.user_id,
    )
    return RepositoryBody.of(record)


@hosting_router.get(
    "/projects/{project_id}/sources",
    summary="The project's hosted sources, oldest first",
    responses=CONTENT_READ_RESPONSES,
)
async def list_sources(project_id: str, caller: Caller) -> list[RepositoryBody]:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_REPOSITORY, project)
    records = await caller.content.hosting.list_repositories(project, CollectionKind.SOURCE)
    return [RepositoryBody.of(record) for record in records]


@hosting_router.put(
    "/projects/{project_id}/workspace",
    summary="The project's one shared cloud workspace; created on first use",
    responses=CONTENT_WRITE_RESPONSES,
)
async def open_workspace(
    project_id: str, request: Request, caller: Caller, response: Response
) -> WorkspaceBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.PROPOSE_CHANGE, project)
    hosting = caller.content.hosting
    existing = await hosting.list_repositories(project, CollectionKind.WORKSPACE)
    if not existing:
        response.status_code = HTTPStatus.CREATED
        existing = [
            await hosting.create(
                project_id=project,
                kind=CollectionKind.WORKSPACE,
                name="Workspace",
                actor=caller.principal.user_id,
            )
        ]
        await workspace_notifier_of(request).changed(existing[0].collection_id)
    view = await caller.content.workspaces.view(existing[0].collection_id)
    return WorkspaceBody.of(view, user_branch(caller.principal.user_id))


@hosting_router.get(
    "/projects/{project_id}/workspace",
    summary="The project's workspace with its mounted sources and their update state",
    responses=CONTENT_READ_RESPONSES,
)
async def read_workspace(project_id: str, caller: Caller) -> WorkspaceBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_REPOSITORY, project)
    found = await caller.content.hosting.list_repositories(project, CollectionKind.WORKSPACE)
    if not found:
        raise DmwError(
            ErrorCode.RESOURCE_NOT_FOUND,
            "The project has no workspace yet.",
            details={"resource_kind": "workspace", "project_id": str(project)},
        )
    view = await caller.content.workspaces.view(found[0].collection_id)
    return WorkspaceBody.of(view, user_branch(caller.principal.user_id))


@hosting_router.post(
    "/workspaces/{workspace_id}/mounts",
    summary="Mount a hosted source of the project, pinned at its current main",
    status_code=HTTPStatus.CREATED,
    responses=CONTENT_WRITE_RESPONSES,
)
async def mount_source(
    workspace_id: str, body: MountCreationBody, request: Request, caller: Caller
) -> WorkspaceBody:
    workspace = await _shared_workspace(workspace_id, caller)
    view = await caller.content.workspaces.mount(
        workspace,
        source_id=CollectionId.parse(body.source_id),
        name=body.name,
        policy=body.policy,
        selection=body.selection,
    )
    await workspace_notifier_of(request).changed(workspace)
    return WorkspaceBody.of(view, user_branch(caller.principal.user_id))


@hosting_router.patch(
    "/workspaces/{workspace_id}/mounts/{source_id}",
    summary="Change a mount's policy or the paths selected from it",
    responses=CONTENT_WRITE_RESPONSES,
)
async def change_mount(
    workspace_id: str, source_id: str, body: MountChangeBody, request: Request, caller: Caller
) -> WorkspaceBody:
    workspace = await _shared_workspace(workspace_id, caller)
    view = await caller.content.workspaces.configure(
        workspace, CollectionId.parse(source_id), policy=body.policy, selection=body.selection
    )
    await workspace_notifier_of(request).changed(workspace)
    return WorkspaceBody.of(view, user_branch(caller.principal.user_id))


@hosting_router.post(
    "/workspaces/{workspace_id}/mounts/{source_id}/move",
    summary="Move the mount's pin to the source's current main (answers 'update available')",
    responses=CONTENT_WRITE_RESPONSES,
)
async def move_mount(
    workspace_id: str, source_id: str, request: Request, caller: Caller
) -> WorkspaceBody:
    workspace = await _shared_workspace(workspace_id, caller)
    moved = await caller.content.workspaces.move(workspace, CollectionId.parse(source_id))
    if moved is not None:
        await workspace_notifier_of(request).moved([moved])
    view = await caller.content.workspaces.view(workspace)
    return WorkspaceBody.of(view, user_branch(caller.principal.user_id))


@hosting_router.delete(
    "/workspaces/{workspace_id}/mounts/{source_id}",
    summary="Unmount a source",
    responses=CONTENT_WRITE_RESPONSES,
)
async def unmount_source(
    workspace_id: str, source_id: str, request: Request, caller: Caller
) -> WorkspaceBody:
    workspace = await _shared_workspace(workspace_id, caller)
    view = await caller.content.workspaces.unmount(workspace, CollectionId.parse(source_id))
    await workspace_notifier_of(request).changed(workspace)
    return WorkspaceBody.of(view, user_branch(caller.principal.user_id))


@hosting_router.put(
    "/sources/{source_id}/mirror",
    summary="Make the source follow branches of a public upstream",
    status_code=HTTPStatus.NO_CONTENT,
    responses=CONTENT_WRITE_RESPONSES,
)
async def set_mirror(source_id: str, body: MirrorSettingsBody, caller: Caller) -> None:
    repository = await _managed(source_id, caller)
    await caller.content.hosting.configure_mirror(
        repository,
        MirrorIn(
            remote=body.remote,
            branches=tuple(body.branches),
            interval_seconds=body.interval_seconds,
        ),
    )


@hosting_router.delete(
    "/sources/{source_id}/mirror",
    summary="Stop following an upstream",
    status_code=HTTPStatus.NO_CONTENT,
    responses=CONTENT_WRITE_RESPONSES,
)
async def clear_mirror(source_id: str, caller: Caller) -> None:
    await caller.content.hosting.configure_mirror(await _managed(source_id, caller), None)


@hosting_router.post(
    "/sources/{source_id}/mirror/fetch",
    summary="Fetch the upstream now (the webhook path)",
    responses=CONTENT_WRITE_RESPONSES,
)
async def fetch_mirror(source_id: str, caller: Caller) -> MirrorFetchBody:
    repository = await _managed(source_id, caller)
    return MirrorFetchBody.of(await caller.content.hosting.fetch_mirror(repository))


@hosting_router.post(
    "/repositories/{repository_id}/archive",
    summary="Archive a repository: old reads keep working, writes are refused",
    status_code=HTTPStatus.NO_CONTENT,
    responses=CONTENT_WRITE_RESPONSES,
)
async def archive_repository(repository_id: str, caller: Caller) -> None:
    await caller.content.hosting.archive(await _managed(repository_id, caller))


@hosting_router.get(
    "/repositories/{repository_id}/ref-events",
    summary="The `ref_updated` events after a cursor, oldest first",
    responses=CONTENT_READ_RESPONSES,
)
async def ref_events(
    repository_id: str,
    caller: Caller,
    after: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=_MAXIMUM_EVENTS)] = 100,
) -> list[RefUpdatedBody]:
    hosting = caller.content.hosting
    record = await hosting.describe(CollectionId.parse(repository_id))
    await caller.require(Action.READ_REPOSITORY, record.project_id)
    events = await hosting.events_after(record.collection_id, after, limit)
    return [RefUpdatedBody.of(event) for event in events]


@hosting_router.post(
    "/projects/{project_id}/git-tokens",
    summary="A Git token for the caller in this project, shown once",
    status_code=HTTPStatus.CREATED,
    responses=CONTENT_WRITE_RESPONSES,
)
async def issue_git_token(
    project_id: str, body: GitTokenRequestBody, request: Request, caller: Caller
) -> GitTokenBody:
    issued = await git_access_of(request).issue(
        caller.principal, ProjectId.parse(project_id), label=body.label, connector_id=None
    )
    return GitTokenBody(token=issued.token, expires_at=issued.expires_at)


async def _shared_workspace(workspace_id: str, caller: ContentCaller) -> CollectionId:
    """The workspace's ID if the caller may change the shared workspace (provisional:
    contributors, as for any change to project content)."""
    record = await caller.content.hosting.describe(CollectionId.parse(workspace_id))
    await caller.require(Action.PROPOSE_CHANGE, record.project_id)
    return record.collection_id


async def _managed(repository_id: str, caller: ContentCaller) -> CollectionId:
    hosting = caller.content.hosting
    record = await hosting.describe(CollectionId.parse(repository_id))
    await caller.require(Action.MANAGE_CURATORS, record.project_id)
    return record.collection_id
