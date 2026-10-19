"""A project's content: its model versions and its items at exact versions. Reading needs
`read_project` in the project.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from typing import Annotated, Final

from fastapi import APIRouter, Query

from dmw.accounts import Action
from dmw.api.routes.content.bodies import CollectionVersionBody
from dmw.api.routes.content.dependencies import CONTENT_READ_RESPONSES, Caller
from dmw.api.routes.content.project_bodies import (
    ItemVersionBody,
    ProjectContentBody,
    ProjectItemListingBody,
)
from dmw.kernel.ids import ProjectId
from dmw.kernel.refs import VersionRef

DEFAULT_PAGE_SIZE: Final = 50

project_content_router = APIRouter(tags=["project content"])

PageOffset = Annotated[int, Query(ge=0)]
PageSize = Annotated[int, Query(ge=1, description="At most content.maximum_listed_items.")]


@project_content_router.get(
    "/projects/{project_id}/content",
    summary="The project's content and its latest model version",
    responses=CONTENT_READ_RESPONSES,
)
async def read_project_content(project_id: str, caller: Caller) -> ProjectContentBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    service = caller.content.project_content
    record = await service.project_content(project)
    return ProjectContentBody.of(record, await service.latest_version(project))


@project_content_router.get(
    "/projects/{project_id}/content/versions",
    summary="The project's model versions, newest first",
    responses=CONTENT_READ_RESPONSES,
)
async def list_model_versions(
    project_id: str, caller: Caller, limit: PageSize = DEFAULT_PAGE_SIZE
) -> list[CollectionVersionBody]:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    record = await caller.content.project_content.project_content(project)
    versions = await caller.content.collection_versions.list_versions(
        record.collection_id, limit=limit
    )
    return [CollectionVersionBody.of(version) for version in versions]


@project_content_router.get(
    "/projects/{project_id}/content/items",
    summary="One page of the items in a model version (the latest if none is named)",
    responses=CONTENT_READ_RESPONSES,
)
async def list_items(
    project_id: str,
    caller: Caller,
    version: Annotated[str | None, Query(description="Commit ID of the model version.")] = None,
    offset: PageOffset = 0,
    limit: PageSize = DEFAULT_PAGE_SIZE,
) -> ProjectItemListingBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    model_version = await caller.model_version(project, version)
    listing = await caller.content.project_content.list_items(
        model_version, offset=offset, limit=limit
    )
    return ProjectItemListingBody.of(listing)


@project_content_router.get(
    "/content/items/{reference}",
    summary="The exact item version a reference names",
    responses=CONTENT_READ_RESPONSES,
)
async def open_item(reference: str, caller: Caller) -> ItemVersionBody:
    version_reference = VersionRef.parse(reference)
    service = caller.content.project_content
    record = await service.collection_of_item(version_reference.item_id)
    await caller.require(Action.READ_PROJECT, record.project_id)
    return ItemVersionBody.of(await service.open_item(version_reference))
