"""Releases of a project and its publishing to the installation's ResearchSpace
(knowledge-data.md K-12, K-13).

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from http import HTTPStatus

from fastapi import APIRouter

from dmw.accounts import Action
from dmw.api.problem_responses import problem_response_documentation
from dmw.api.routes.accounts.dependencies import AUTHENTICATED_ROUTE_RESPONSES
from dmw.api.routes.data.datasets import parse_metadata, version_of
from dmw.api.routes.data.dependencies import DATA_READ_RESPONSES, DATA_WRITE_RESPONSES, Caller
from dmw.api.routes.data.release_bodies import (
    ReleaseBody,
    ReleaseListBody,
    ReleaseRequestBody,
    ResearchSpaceProjectBody,
    ResearchSpaceSettingBody,
    ResearchSpaceStatusBody,
)
from dmw.data import Publication, ReleaseView, ResultKey, VersionRequest
from dmw.kernel.ids import ProjectId
from dmw.kernel.refs import GitObjectId

releases_router = APIRouter(tags=["knowledge data"])

RESEARCHSPACE_RESPONSES: dict[int | str, dict[str, object]] = {
    **DATA_WRITE_RESPONSES,
    409: problem_response_documentation(
        "`researchspace_not_configured`, `researchspace_not_enabled`, "
        "`researchspace_projects_conflict` (with `details.resources` and `details.projects`), "
        "`dataset_version_unchecked` or `export_target_changed`. A publication that failed on "
        "the way is returned as a record in state `failed`, not as an error."
    ),
}


@releases_router.get(
    "/projects/{project_id}/releases",
    summary="The project's releases, newest first, each with its newest ResearchSpace publication",
    responses=DATA_READ_RESPONSES,
)
async def list_releases(project_id: str, caller: Caller) -> ReleaseListBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    views = await caller.knowledge.releases.list_of(project)
    return ReleaseListBody(items=[ReleaseBody.of(view, caller.knowledge.iris) for view in views])


@releases_router.post(
    "/projects/{project_id}/releases",
    summary="Release accepted results: the first release creates the project's dataset, "
    "later ones are its next versions",
    status_code=HTTPStatus.CREATED,
    responses=DATA_WRITE_RESPONSES,
)
async def create_release(project_id: str, body: ReleaseRequestBody, caller: Caller) -> ReleaseBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.PROPOSE_CHANGE, project)
    version = await caller.knowledge.releases.release(
        project,
        metadata=parse_metadata(body.metadata),
        request=VersionRequest(
            members=[ResultKey.parse(member) for member in body.members],
            expected_latest_version=body.expected_latest_version,
            actor=caller.principal.user_id,
            model_version=(
                GitObjectId.parse(body.model_version) if body.model_version is not None else None
            ),
        ),
    )
    return ReleaseBody.of(
        ReleaseView(version=version, publication=None, live=False), caller.knowledge.iris
    )


@releases_router.get(
    "/knowledge-data/researchspace",
    summary="Whether the installation has a ResearchSpace, and how it runs",
    responses=AUTHENTICATED_ROUTE_RESPONSES,
)
async def read_researchspace_status(caller: Caller) -> ResearchSpaceStatusBody:
    researchspace = caller.knowledge.researchspace
    return ResearchSpaceStatusBody(
        available=researchspace.available, status=await researchspace.status()
    )


@releases_router.get(
    "/projects/{project_id}/knowledge-data/researchspace",
    summary="Whether the project publishes to ResearchSpace, and its live release there",
    responses=DATA_READ_RESPONSES,
)
async def read_researchspace_setting(project_id: str, caller: Caller) -> ResearchSpaceProjectBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    return ResearchSpaceProjectBody.of(await caller.knowledge.researchspace.view(project))


@releases_router.put(
    "/projects/{project_id}/knowledge-data/researchspace",
    summary="Switch publishing to ResearchSpace on or off (project administrators; built "
    "provisionally, awaiting acceptance)",
    responses=RESEARCHSPACE_RESPONSES,
)
async def write_researchspace_setting(
    project_id: str, body: ResearchSpaceSettingBody, caller: Caller
) -> ResearchSpaceProjectBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.MANAGE_MEMBERS, project)
    view = await caller.knowledge.researchspace.set_publishing(
        project, publishes=body.publishes, actor=caller.principal.user_id
    )
    return ResearchSpaceProjectBody.of(view)


@releases_router.post(
    "/datasets/{dataset_id}/versions/{number}/researchspace",
    summary="Publish the version to ResearchSpace: export, regenerate the project's pages, "
    "and make ResearchSpace use them",
    status_code=HTTPStatus.CREATED,
    responses=RESEARCHSPACE_RESPONSES,
)
async def publish_to_researchspace(dataset_id: str, number: int, caller: Caller) -> Publication:
    version = await version_of(dataset_id, number, caller, Action.PROPOSE_CHANGE)
    return await caller.knowledge.researchspace.publish(version, caller.principal.user_id)
