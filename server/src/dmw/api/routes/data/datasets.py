"""Datasets, their immutable versions, the byte-stable package of a version, and its
export to a configured target (knowledge-data.md K-5, K-7). Releases are made through
`releases.py` (K-12).

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from http import HTTPStatus
from typing import Annotated

from fastapi import APIRouter, Query, Response

from dmw.accounts import Action
from dmw.api.routes.data.bodies import (
    DatasetBody,
    DatasetListBody,
    DatasetMetadataBody,
    DatasetVersionBody,
    ExportListBody,
    ExportRequestBody,
)
from dmw.api.routes.data.dependencies import (
    DATA_READ_RESPONSES,
    DATA_WRITE_RESPONSES,
    Caller,
    DataCaller,
)
from dmw.api.routes.data.package_responses import (
    LEFT_OUT_HEADER,
    RELEASE_CHECKS_HEADER,
    nanopublications_response,
    package_response,
)
from dmw.data import (
    DatasetId,
    DatasetMetadata,
    DatasetVersion,
    ExportRecord,
    PackageFormat,
)
from dmw.kernel.digests import sha256_digest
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


@datasets_router.get(
    "/datasets/{dataset_id}/catalogue",
    summary="The dataset's catalogue: its versions and how they relate, in DCAT 3's terms",
    responses={
        **DATA_READ_RESPONSES,
        200: {
            "description": "Computed from the versions' records on each read: each version's "
            "number, its direct predecessor, its package with the package's digest as "
            "checksum, and its nanopublication export with that file's digest. No package "
            "changes. `ETag` is the digest of these bytes.",
            "content": {"application/n-quads": {}, "application/trig": {}},
        },
    },
    response_class=Response,
)
async def read_catalogue(
    dataset_id: str,
    caller: Caller,
    package_format: Annotated[PackageFormat, Query(alias="format")] = PackageFormat.N_QUADS,
) -> Response:
    identifier = DatasetId.parse(dataset_id)
    await caller.dataset(identifier, Action.READ_PROJECT)
    content = await caller.knowledge.publications.catalogue(identifier, package_format)
    return Response(
        content=content,
        media_type=package_format.media_type,
        headers={"Cache-Control": "private, no-cache", "ETag": f'"{sha256_digest(content)}"'},
    )


@datasets_router.get(
    "/datasets/{dataset_id}/versions/{number}",
    summary="One dataset version: its exact members, metadata, decisions and mapping",
    responses=DATA_READ_RESPONSES,
)
async def read_dataset_version(dataset_id: str, number: int, caller: Caller) -> DatasetVersionBody:
    version = await version_of(dataset_id, number, caller, Action.READ_PROJECT)
    return DatasetVersionBody.of(version, caller.knowledge.iris)


@datasets_router.get(
    "/datasets/{dataset_id}/versions/{number}/package",
    summary="The version's package as canonical N-Quads or TriG: the same bytes every time",
    responses={
        **DATA_READ_RESPONSES,
        200: {
            "description": "The package; `ETag` is the digest of these bytes (for N-Quads, the "
            "version's `package_digest`). `DMW-Release-Checks` is `pass`, "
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
    version = await version_of(dataset_id, number, caller, Action.READ_PROJECT)
    content = await caller.knowledge.datasets.package(version, package_format)
    return package_response(version, package_format, content)


@datasets_router.get(
    "/datasets/{dataset_id}/versions/{number}/nanopublications",
    summary="The version's accepted results as nanopublications with their index, as TriG",
    responses={
        **DATA_READ_RESPONSES,
        200: {
            "description": "One unsigned nanopublication per accepted member with statements, "
            "and the index of exactly those; the same bytes every time. `ETag` is their "
            f"digest; `{LEFT_OUT_HEADER}` counts the accepted members left out for having no "
            "statements.",
            "headers": {
                LEFT_OUT_HEADER: {
                    "description": "Accepted members without statements, not exported.",
                    "schema": {"type": "integer"},
                }
            },
            "content": {"application/trig": {}},
        },
    },
    response_class=Response,
)
async def download_nanopublications(dataset_id: str, number: int, caller: Caller) -> Response:
    version = await version_of(dataset_id, number, caller, Action.READ_PROJECT)
    export = await caller.knowledge.publications.nanopublications(version)
    return nanopublications_response(version, export)


@datasets_router.post(
    "/datasets/{dataset_id}/versions/{number}/exports",
    summary="Export the version to a target; the record says whether every graph arrived",
    status_code=HTTPStatus.CREATED,
    responses=DATA_WRITE_RESPONSES,
)
async def export_dataset_version(
    dataset_id: str, number: int, body: ExportRequestBody, caller: Caller
) -> ExportRecord:
    version = await version_of(dataset_id, number, caller, Action.PROPOSE_CHANGE)
    return await caller.knowledge.exports.push(
        version, target_id=body.target_id, actor=caller.principal.user_id
    )


@datasets_router.get(
    "/datasets/{dataset_id}/versions/{number}/exports",
    summary="The exports of a version, newest first",
    responses=DATA_READ_RESPONSES,
)
async def list_exports(dataset_id: str, number: int, caller: Caller) -> ExportListBody:
    version = await version_of(dataset_id, number, caller, Action.READ_PROJECT)
    return ExportListBody(items=await caller.knowledge.exports.list_of(version))


def parse_metadata(body: DatasetMetadataBody) -> DatasetMetadata:
    try:
        return body.to_metadata()
    except ValueError as error:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "The licence is an SPDX identifier or an http(s) IRI; keywords have 1 to 100 "
            "characters.",
            details={"field": "metadata"},
        ) from error


async def version_of(
    dataset_id: str, number: int, caller: DataCaller, action: Action
) -> DatasetVersion:
    identifier = DatasetId.parse(dataset_id)
    await caller.dataset(identifier, action)
    return await caller.knowledge.datasets.version(identifier, number)
