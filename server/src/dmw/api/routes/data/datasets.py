"""Datasets, their immutable versions, the byte-stable package of a version, and its
export to configured targets (knowledge-data.md K-5, K-7).

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from http import HTTPStatus
from typing import Annotated

from fastapi import APIRouter, Query, Response

from dmw.accounts import Action
from dmw.api.routes.accounts.dependencies import AUTHENTICATED_ROUTE_RESPONSES
from dmw.api.routes.data.bodies import (
    RELEASE_CHECKS_HEADER,
    DatasetBody,
    DatasetListBody,
    DatasetMetadataBody,
    DatasetVersionBody,
    ExportListBody,
    ExportRequestBody,
    ExportTargetBody,
    ExportTargetListBody,
    VersionRequestBody,
    release_checks_label,
)
from dmw.api.routes.data.dependencies import (
    DATA_READ_RESPONSES,
    DATA_WRITE_RESPONSES,
    Caller,
    DataCaller,
)
from dmw.data import (
    DatasetId,
    DatasetMetadata,
    DatasetVersion,
    ExportRecord,
    PackageFormat,
    ResultKey,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId

datasets_router = APIRouter(tags=["knowledge data"])


@datasets_router.get(
    "/projects/{project_id}/datasets",
    summary="The project's datasets, most recently changed first",
    responses=DATA_READ_RESPONSES,
)
async def list_datasets(project_id: str, caller: Caller) -> DatasetListBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    records = await caller.knowledge.datasets.list_of_project(project)
    iris = caller.knowledge.iris
    return DatasetListBody(items=[DatasetBody.of(record, [], iris) for record in records])


@datasets_router.post(
    "/projects/{project_id}/datasets",
    summary="Create a dataset; its metadata goes into its next version",
    status_code=HTTPStatus.CREATED,
    responses=DATA_WRITE_RESPONSES,
)
async def create_dataset(project_id: str, body: DatasetMetadataBody, caller: Caller) -> DatasetBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.PROPOSE_CHANGE, project)
    record = await caller.knowledge.datasets.create(
        project, _metadata(body), caller.principal.user_id
    )
    return DatasetBody.of(record, [], caller.knowledge.iris)


@datasets_router.get(
    "/datasets/{dataset_id}",
    summary="A dataset with its versions, newest first",
    responses=DATA_READ_RESPONSES,
)
async def read_dataset(dataset_id: str, caller: Caller) -> DatasetBody:
    identifier = DatasetId.parse(dataset_id)
    await caller.dataset(identifier, Action.READ_PROJECT)
    view = await caller.knowledge.datasets.view(identifier)
    return DatasetBody.of(view.record, list(view.versions), caller.knowledge.iris)


@datasets_router.patch(
    "/datasets/{dataset_id}",
    summary="New metadata for the dataset's next version; existing versions keep theirs",
    responses=DATA_WRITE_RESPONSES,
)
async def update_dataset(dataset_id: str, body: DatasetMetadataBody, caller: Caller) -> DatasetBody:
    identifier = DatasetId.parse(dataset_id)
    await caller.dataset(identifier, Action.PROPOSE_CHANGE)
    await caller.knowledge.datasets.update(identifier, _metadata(body))
    view = await caller.knowledge.datasets.view(identifier)
    return DatasetBody.of(view.record, list(view.versions), caller.knowledge.iris)


@datasets_router.post(
    "/datasets/{dataset_id}/versions",
    summary="Freeze exactly these accepted results into the next, immutable version",
    status_code=HTTPStatus.CREATED,
    responses=DATA_WRITE_RESPONSES,
)
async def create_dataset_version(
    dataset_id: str, body: VersionRequestBody, caller: Caller
) -> DatasetVersionBody:
    identifier = DatasetId.parse(dataset_id)
    await caller.dataset(identifier, Action.PROPOSE_CHANGE)
    version = await caller.knowledge.datasets.create_version(
        identifier,
        members=[ResultKey.parse(member) for member in body.members],
        expected_latest_version=body.expected_latest_version,
        actor=caller.principal.user_id,
    )
    return DatasetVersionBody.of(version, caller.knowledge.iris)


@datasets_router.get(
    "/datasets/{dataset_id}/versions/{number}",
    summary="One dataset version: its exact members, metadata, decisions and mapping",
    responses=DATA_READ_RESPONSES,
)
async def read_dataset_version(dataset_id: str, number: int, caller: Caller) -> DatasetVersionBody:
    version = await _version(dataset_id, number, caller, Action.READ_PROJECT)
    return DatasetVersionBody.of(version, caller.knowledge.iris)


@datasets_router.get(
    "/datasets/{dataset_id}/versions/{number}/package",
    summary="The version's package as canonical N-Quads or TriG: the same bytes every time",
    responses={
        **DATA_READ_RESPONSES,
        200: {
            "description": "The package; `ETag` is its digest. `DMW-Release-Checks` is `pass`, "
            "or `unchecked` for a version made before the release checks (D4), whose file name "
            "then ends in `-unchecked`.",
            "headers": {
                RELEASE_CHECKS_HEADER: {
                    "description": "`pass` or `unchecked`.",
                    "schema": {"type": "string", "enum": ["pass", "unchecked"]},
                }
            },
            "content": {"application/n-quads": {}, "application/trig": {}},
        },
    },
    response_class=Response,
)
async def download_package(
    dataset_id: str,
    number: int,
    caller: Caller,
    package_format: Annotated[PackageFormat, Query(alias="format")] = PackageFormat.N_QUADS,
) -> Response:
    version = await _version(dataset_id, number, caller, Action.READ_PROJECT)
    content = await caller.knowledge.datasets.package(version, package_format)
    release = version.release
    label = release_checks_label(version)
    suffix = "" if version.checks_passed else f"-{label}"
    file_name = f"{release.dataset_id}-v{release.number}{suffix}.{package_format.file_extension}"
    return Response(
        content=content,
        media_type=package_format.media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{file_name}"',
            "ETag": f'"{version.package_digest}"',
            RELEASE_CHECKS_HEADER: label,
        },
    )


@datasets_router.get(
    "/knowledge-data/export-targets",
    summary="The targets this installation can export dataset versions to",
    responses=AUTHENTICATED_ROUTE_RESPONSES,
)
async def list_export_targets(caller: Caller) -> ExportTargetListBody:
    return ExportTargetListBody(
        items=[
            ExportTargetBody(target_id=target.target_id, title=target.title, kind=target.kind)
            for target in caller.knowledge.exports.targets
        ]
    )


@datasets_router.post(
    "/datasets/{dataset_id}/versions/{number}/exports",
    summary="Export the version to a target; the record says whether every graph arrived",
    status_code=HTTPStatus.CREATED,
    responses=DATA_WRITE_RESPONSES,
)
async def export_dataset_version(
    dataset_id: str, number: int, body: ExportRequestBody, caller: Caller
) -> ExportRecord:
    version = await _version(dataset_id, number, caller, Action.PROPOSE_CHANGE)
    return await caller.knowledge.exports.push(
        version, target_id=body.target_id, actor=caller.principal.user_id
    )


@datasets_router.get(
    "/datasets/{dataset_id}/versions/{number}/exports",
    summary="The exports of a version, newest first",
    responses=DATA_READ_RESPONSES,
)
async def list_exports(dataset_id: str, number: int, caller: Caller) -> ExportListBody:
    version = await _version(dataset_id, number, caller, Action.READ_PROJECT)
    return ExportListBody(items=await caller.knowledge.exports.list_of(version))


def _metadata(body: DatasetMetadataBody) -> DatasetMetadata:
    try:
        return body.to_metadata()
    except ValueError as error:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "The licence is an SPDX identifier or an http(s) IRI; keywords have 1 to 100 "
            "characters.",
            details={"field": "metadata"},
        ) from error


async def _version(
    dataset_id: str, number: int, caller: DataCaller, action: Action
) -> DatasetVersion:
    identifier = DatasetId.parse(dataset_id)
    await caller.dataset(identifier, action)
    return await caller.knowledge.datasets.version(identifier, number)
