"""Imports into a corpus through a hosted source (content.md D-18, F4; built provisionally,
awaiting acceptance of ADR-0022's Q-124 (a): whoever connects hosts the update Threads).

- `POST /projects/{id}/source-imports`: Cloud. The hosted source, its mirror and its
  connection to the corpus, created together; needs `manage_curators`, as each of the three
  did on its own. A private repository names the caller's external connection; module A
  binds the repository to the project first (ADR-0035, provisional).
- `GET /corpora/{id}/source-imports`: the corpus's upload source and the import Workflow
  its connection pins, which every later upload runs; null before the first upload. The
  import dialog shows it (F16); needs `read_project`.
- `POST /corpora/{id}/source-imports`: Local. An uncompressed tar of the uploaded files
  becomes the next commit of the corpus's upload source; needs `propose_change`. The
  first upload creates that source and its connection: with an import Workflow of the
  DMW library the server installs, named in the project's bindings or not, that is part
  of uploading; any other Workflow binds a custom import and needs `manage_curators`
  (permission usability audit E4; built provisionally, awaiting acceptance). Files the
  source holds already ask for their import again, as "Update now" does. The corpus's
  import Workflow takes one kind of file, documents or one document records file: an
  upload of the other kind is refused (`import_kind_mismatch`), and so is a records file
  larger than one corpus import (`content_limit_exceeded`, `content.maximum_import_bytes`).
  The import's Run starts before the answer, which names it (M2-2; module C's
  `SourceUpdates.start_now`).

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

import asyncio
from http import HTTPStatus
from typing import Annotated, Final, Self

from fastapi import APIRouter, Query, Request
from pydantic import BaseModel, ConfigDict, Field

from dmw.accounts import Action, ExternalConnectionId
from dmw.api.request_body import bounded_streamed_body
from dmw.api.resources import application_resources
from dmw.api.routes.content.dependencies import (
    CONTENT_IMPORT_RESPONSES,
    CONTENT_READ_RESPONSES,
    Caller,
    ContentCaller,
)
from dmw.api.routes.content.git_host.hosting_bodies import RepositoryBody
from dmw.content.public.git_host import (
    CloudImport,
    ConnectionState,
    ImportedSource,
    UpdateFailure,
    UpdatePolicy,
    UpdateRequestState,
    UploadManifest,
    parse_upload_archive,
    require_import_kind,
    require_records_within_import_bound,
    upload_kind,
    workflow_import_kind,
)
from dmw.kernel.background_tasks import finish_despite_cancellation
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import CollectionId, ProjectId
from dmw.kernel.refs import VersionRef

source_imports_router = APIRouter(tags=["source imports"])

TAR_MEDIA_TYPE: Final = "application/x-tar"
_NOT_RUNNING: Final = frozenset({UpdateRequestState.PENDING, UpdateRequestState.FAILED})


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class CloudImportBody(_Body):
    remote: str = Field(
        min_length=1,
        max_length=2000,
        description="An https:// address; a private one needs `external_connection_id`.",
    )
    corpus_id: str
    policy: UpdatePolicy = UpdatePolicy.AUTOMATIC
    branch: str = Field(default="main", min_length=1, max_length=100)
    interval_seconds: int | None = Field(
        default=None, ge=1, description="Null: fetched only when someone asks."
    )
    workflow: str = Field(description="The update Workflow's version, '<item id>@<blob id>'.")
    external_connection_id: str | None = Field(
        default=None,
        description="Your connection (ADR-0035) to fetch a private repository with. You "
        "consent to copying it for the project's members; null for a public repository.",
    )


class ImportedSourceBody(_Body):
    source: RepositoryBody
    connection_id: str

    @classmethod
    def of(cls, imported: ImportedSource) -> Self:
        return cls(
            source=RepositoryBody.of(imported.source),
            connection_id=imported.connection.connection_id,
        )


class UploadSourceBody(ImportedSourceBody):
    workflow: str = Field(description="The import Workflow every upload runs, '<item>@<blob>'.")


class SourceUploadBody(ImportedSourceBody):
    created_source: bool = Field(description="Whether this upload created the upload source.")
    commit: str | None = Field(description="The new commit; null if nothing changed.")
    import_state: ConnectionState | None = Field(
        description="With no new commit, how the import of these files stands: up_to_date "
        "only once the corpus holds them; a failed or missing import is asked for again. Null "
        "for a new commit."
    )
    file_count: int
    thread_id: str | None = Field(
        description="The Run that imports these files, started before this answer; null if "
        "it could not start now: `run_failure` says why, or, without one, the server starts "
        "it at its next round."
    )
    run_failure: UpdateFailure | None = Field(
        description="Why the import's Run can never start by itself; null otherwise."
    )
    import_commit: str | None = Field(
        description="The commit whose import this upload asked for: the new one, or the head "
        "the source held already. A Run that starts later is the one of this commit."
    )


@source_imports_router.post(
    "/projects/{project_id}/source-imports",
    summary="Import from a cloud repository: its hosted copy, mirror and connection, together",
    status_code=HTTPStatus.CREATED,
    responses=CONTENT_IMPORT_RESPONSES,
)
async def import_from_cloud(
    project_id: str, body: CloudImportBody, caller: Caller
) -> ImportedSourceBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.MANAGE_CURATORS, project)
    external_connections = caller.accounts.external_connections.service
    binding = (
        None
        if body.external_connection_id is None
        else await external_connections.bind_repository(
            caller.principal,
            ExternalConnectionId.parse(body.external_connection_id),
            project_id=project,
            remote=body.remote,
        )
    )
    try:
        imported = await caller.content.source_imports.from_cloud(
            project_id=project,
            request=CloudImport(
                remote=body.remote,
                corpus_id=CollectionId.parse(body.corpus_id),
                policy=body.policy,
                branch=body.branch,
                interval_seconds=body.interval_seconds,
                workflow=body.workflow,
                credential_binding=None if binding is None else str(binding),
            ),
            actor=caller.principal.user_id,
        )
    except BaseException:
        if binding is not None:
            # All or none (D-18): no source, so no binding either.
            await external_connections.release_binding(binding)
        raise
    return ImportedSourceBody.of(imported)


@source_imports_router.get(
    "/corpora/{corpus_id}/source-imports",
    summary="The corpus's upload source and the Workflow its uploads run; null before one",
    responses=CONTENT_READ_RESPONSES,
)
async def read_upload_source(corpus_id: str, caller: Caller) -> UploadSourceBody | None:
    corpus = CollectionId.parse(corpus_id)
    record = await caller.content.corpora.corpus(corpus)
    await caller.require(Action.READ_PROJECT, record.project_id)
    imported = await caller.content.source_imports.upload_source(corpus)
    if imported is None:
        return None
    return UploadSourceBody(
        **ImportedSourceBody.of(imported).model_dump(), workflow=imported.connection.workflow
    )


@source_imports_router.post(
    "/corpora/{corpus_id}/source-imports",
    summary="Upload local documents as the next commit of the corpus's upload source",
    responses=CONTENT_IMPORT_RESPONSES,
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
    basis = await caller.accounts.installation.dmw_project()

    manifest: UploadManifest | None = None

    async def authorize(existing: ImportedSource | None) -> None:
        await caller.require(Action.PROPOSE_CHANGE, record.project_id)
        if existing is None:
            if workflow is None:
                raise DmwError(
                    ErrorCode.INVALID_VALUE,
                    "The first upload names the Workflow that imports it.",
                    details={"field": "workflow", "rule": "required"},
                )
            if not await _ships_import_workflow(caller, record.project_id, workflow, basis):
                await caller.require(Action.MANAGE_CURATORS, record.project_id)
        if manifest is not None:
            # Under the corpus's lock: the Workflow the upload will run takes its kind.
            runs = existing.connection.workflow if existing is not None else workflow
            if runs is not None:  # a first upload without one was refused above
                await _require_importable(caller, runs, manifest)

    # Decide before spooling up to 1 GiB to disk; `upload_archive` decides again under the
    # corpus's write lock, just before it writes.
    await authorize(await caller.content.source_imports.upload_source(corpus))
    imports = caller.content.source_imports
    async with bounded_streamed_body(request, imports.upload_limits, imports.disk) as archive_path:
        manifest = await finish_despite_cancellation(
            asyncio.to_thread(parse_upload_archive, archive_path, imports.upload_limits)
        )
        upload = await caller.content.source_imports.upload_archive(
            corpus_id=corpus,
            archive_path=archive_path,
            manifest=manifest,
            workflow=workflow,
            actor=caller.principal.user_id,
            authorize=authorize,
        )
    run = (
        None
        if upload.requested is None
        else await application_resources(request).threads.source_updates.start_now(
            upload.imported.source.collection_id,
            upload.imported.connection.connection_id,
            upload.requested,
        )
    )
    return SourceUploadBody(
        **ImportedSourceBody.of(upload.imported).model_dump(),
        created_source=upload.created_source,
        commit=None if upload.commit is None else str(upload.commit),
        import_state=upload.import_state,
        file_count=len(manifest.entries),
        # A pending request asked again still names its failed Run; that is not this one.
        thread_id=None if run is None or run.state in _NOT_RUNNING else run.thread,
        run_failure=None if run is None else run.failure,
        import_commit=None if upload.requested is None else str(upload.requested),
    )


async def _require_importable(
    caller: ContentCaller, workflow: str, manifest: UploadManifest
) -> None:
    """The upload is of the kind of file its import Workflow takes, and records fit one
    corpus import (`import_kinds.py`). A
    Workflow that cannot be read takes no kind here: its Run's start says why it cannot run
    (`run_failure`), as before an upload checked kinds."""
    try:
        definition = await caller.content.process_items.open_workflow(VersionRef.parse(workflow))
    except DmwError as error:
        if error.code is not ErrorCode.RESOURCE_NOT_FOUND:
            raise
        return
    require_import_kind(
        upload_kind([str(entry.path) for entry in manifest.entries]),
        workflow_import_kind(definition.purpose),
    )
    require_records_within_import_bound(
        {str(entry.path): entry.size for entry in manifest.entries},
        caller.content.corpora.maximum_import_bytes,
    )


async def _ships_import_workflow(
    caller: ContentCaller, project: ProjectId, workflow: str, basis: ProjectId | None
) -> bool:
    """`workflow` is an import Workflow DMW ships: from DMW's own project, which holds the
    library (`basis`, the listing's `from_basis`), at the version the project offers,
    reading the bound source version and able to start a Run. A first upload with it
    binds nothing the project did not take from DMW, whether or not its bindings name it;
    a project's own Workflow, even one of the same name, does. A role it reads that the
    project leaves unbound is its Run's to name, as for anyone (the orchestrator, 14 Dec,
    "Frictionless by default"; built provisionally, awaiting acceptance)."""
    if basis is None:
        return False
    version = await caller.model_version(project, None)
    listing = await caller.content.process_contracts.list_workflows(version, text_filter=None)
    return any(
        str(entry.reference) == workflow
        and entry.library == basis
        and entry.reads_source_version
        and not entry.abstract
        for entry in listing.workflows
    )
