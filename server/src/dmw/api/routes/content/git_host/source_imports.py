"""Imports into a corpus through a hosted source (content.md D-18, F4; built provisionally,
awaiting acceptance of ADR-0022's Q-124 (a): whoever connects hosts the update Threads).

- `POST /projects/{id}/source-imports`: Cloud. The hosted source, its mirror and its
  connection to the corpus, created together; needs `manage_curators`, as each of the three
  did on its own.
- `POST /corpora/{id}/source-imports`: Local. An uncompressed tar of the uploaded files
  becomes the next commit of the corpus's upload source; needs `propose_change`, and
  `manage_curators` for the first upload, which creates that source and its connection.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

import asyncio
from http import HTTPStatus
from typing import Annotated, Final, Self

from fastapi import APIRouter, Query, Request
from pydantic import BaseModel, ConfigDict, Field

from dmw.accounts import Action
from dmw.api.request_body import bounded_import_body
from dmw.api.routes.content.dependencies import CONTENT_WRITE_RESPONSES, Caller
from dmw.api.routes.content.git_host.hosting_bodies import RepositoryBody
from dmw.content.public.git_host import (
    CloudImport,
    ImportedSource,
    UpdatePolicy,
    read_upload_archive,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import CollectionId, ProjectId

source_imports_router = APIRouter(tags=["source imports"])

TAR_MEDIA_TYPE: Final = "application/x-tar"


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class CloudImportBody(_Body):
    remote: str = Field(min_length=1, max_length=2000, description="A public https:// address.")
    corpus_id: str
    policy: UpdatePolicy = UpdatePolicy.AUTOMATIC
    branch: str = Field(default="main", min_length=1, max_length=100)
    interval_seconds: int | None = Field(
        default=None, ge=1, description="Null: fetched only when someone asks."
    )
    workflow: str = Field(description="The update Workflow's version, '<item id>@<blob id>'.")


class ImportedSourceBody(_Body):
    source: RepositoryBody
    connection_id: str

    @classmethod
    def of(cls, imported: ImportedSource) -> Self:
        return cls(
            source=RepositoryBody.of(imported.source),
            connection_id=imported.connection.connection_id,
        )


class SourceUploadBody(ImportedSourceBody):
    created_source: bool = Field(description="Whether this upload created the upload source.")
    commit: str | None = Field(description="The new commit; null if nothing changed.")
    file_count: int


@source_imports_router.post(
    "/projects/{project_id}/source-imports",
    summary="Import from a cloud repository: its hosted copy, mirror and connection, together",
    status_code=HTTPStatus.CREATED,
    responses=CONTENT_WRITE_RESPONSES,
)
async def import_from_cloud(
    project_id: str, body: CloudImportBody, caller: Caller
) -> ImportedSourceBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.MANAGE_CURATORS, project)
    imported = await caller.content.source_imports.from_cloud(
        project_id=project,
        request=CloudImport(
            remote=body.remote,
            corpus_id=CollectionId.parse(body.corpus_id),
            policy=body.policy,
            branch=body.branch,
            interval_seconds=body.interval_seconds,
            workflow=body.workflow,
        ),
        actor=caller.principal.user_id,
    )
    return ImportedSourceBody.of(imported)


@source_imports_router.post(
    "/corpora/{corpus_id}/source-imports",
    summary="Upload local documents as the next commit of the corpus's upload source",
    responses=CONTENT_WRITE_RESPONSES,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {TAR_MEDIA_TYPE: {"schema": {"type": "string", "format": "binary"}}},
        }
    },
)
async def upload_documents(
    corpus_id: str,
    request: Request,
    caller: Caller,
    workflow: Annotated[
        str | None,
        Query(description="The update Workflow, needed when this upload creates the source."),
    ] = None,
) -> SourceUploadBody:
    corpus = CollectionId.parse(corpus_id)
    record = await caller.content.corpora.corpus(corpus)
    await caller.require(Action.PROPOSE_CHANGE, record.project_id)
    imports = caller.content.source_imports
    body = await bounded_import_body(request, caller.content.corpora.maximum_import_bytes)
    files = await asyncio.to_thread(read_upload_archive, body)
    source = await imports.upload_source(corpus)
    created = source is None
    if source is None:
        await caller.require(Action.MANAGE_CURATORS, record.project_id)
        if workflow is None:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "The first upload names the Workflow that imports it.",
                details={"field": "workflow", "rule": "required"},
            )
        source = await imports.create_upload_source(
            corpus_id=corpus, workflow=workflow, actor=caller.principal.user_id
        )
    commit = await imports.upload(source, files, caller.principal.user_id)
    return SourceUploadBody(
        **ImportedSourceBody.of(source).model_dump(),
        created_source=created,
        commit=None if commit is None else str(commit),
        file_count=len(files),
    )
