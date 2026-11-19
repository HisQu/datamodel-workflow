"""Source connections: a corpus following a hosted source (M3-1, built provisionally,
awaiting acceptance of ADR-0022).

Connecting needs curator management in the project (`manage_curators`); the person who
connects hosts the update Threads (Q-124 (a), built provisionally). Reading needs
`read_repository`, and asking for an update of an `on_demand` connection needs
`propose_change`. No `from __future__ import annotations`: FastAPI reads route annotations
at runtime.
"""

from datetime import datetime
from http import HTTPStatus
from typing import Self

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from dmw.accounts import Action
from dmw.api.routes.content.dependencies import (
    CONTENT_READ_RESPONSES,
    CONTENT_WRITE_RESPONSES,
    Caller,
)
from dmw.content.public.git_host import (
    ConnectionState,
    ConnectionView,
    FetchFailure,
    UpdateFailure,
    UpdatePolicy,
    UpdateRequestState,
)
from dmw.kernel.ids import CollectionId

connections_router = APIRouter(tags=["source connections"])


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class ConnectionCreationBody(_Body):
    corpus_id: str
    branch: str = Field(default="main", min_length=1, max_length=100)
    policy: UpdatePolicy = UpdatePolicy.AUTOMATIC
    workflow: str = Field(
        description="The Workflow version each update runs, '<item id>@<blob id>' "
        '(the library\'s "Update the source").'
    )


class UpdateRequestBody(_Body):
    new_commit: str
    old_commit: str | None
    state: UpdateRequestState
    thread: str | None
    failure: UpdateFailure | None = Field(
        default=None, description="Why a failed request can't go on; 'Update now' asks again."
    )


class ConnectionBody(_Body):
    connection_id: str
    source_id: str
    corpus_id: str
    branch: str
    policy: UpdatePolicy
    workflow: str
    host: str = Field(description="Whose Threads run the updates.")
    upstream: str | None = Field(description="The source branch's head now.")
    imported: str | None = Field(description="The source commit of the last merged import.")
    available: str | None = Field(
        default=None,
        description="A commit with no request that waits for 'Update now': an on_demand "
        "connection's newest, or one whose update Run was removed.",
    )
    imported_selection: list[str] | None = Field(
        default=None, description="Selected keys of a partial seed; null means a full import."
    )
    state: ConnectionState
    fetch_failure: FetchFailure | None = Field(
        default=None,
        description="Why the source's last fetch failed, while `state` is fetch_failed.",
    )
    requests: list[UpdateRequestBody]

    @classmethod
    def of(cls, view: ConnectionView) -> Self:
        connection = view.connection
        return cls(
            connection_id=connection.connection_id,
            source_id=str(connection.source_id),
            corpus_id=str(connection.corpus_id),
            branch=connection.branch,
            policy=connection.policy,
            workflow=connection.workflow,
            host=str(connection.host),
            upstream=None if view.upstream is None else str(view.upstream),
            imported=None if connection.last_imported is None else str(connection.last_imported),
            available=None if connection.available is None else str(connection.available),
            imported_selection=None
            if connection.imported_selection is None
            else list(connection.imported_selection),
            state=view.state,
            fetch_failure=view.fetch_failure,
            requests=[
                UpdateRequestBody(
                    new_commit=str(request.new_commit),
                    old_commit=None if request.old_commit is None else str(request.old_commit),
                    state=request.state,
                    thread=request.thread,
                    failure=request.failure,
                )
                for request in connection.requests
            ],
        )


class ConnectionStatusBody(ConnectionBody):
    upstream_at: datetime | None
    imported_at: datetime | None


@connections_router.post(
    "/sources/{source_id}/connections",
    summary="Let a corpus follow a branch of a hosted source",
    status_code=HTTPStatus.CREATED,
    responses=CONTENT_WRITE_RESPONSES,
)
async def connect_source(
    source_id: str, body: ConnectionCreationBody, caller: Caller
) -> ConnectionBody:
    record = await caller.content.hosting.describe(CollectionId.parse(source_id))
    await caller.require(Action.MANAGE_CURATORS, record.project_id)
    view = await caller.content.source_connections.connect(
        source_id=record.collection_id,
        corpus_id=CollectionId.parse(body.corpus_id),
        branch=body.branch,
        policy=body.policy,
        workflow=body.workflow,
        host=caller.principal.user_id,
    )
    return ConnectionBody.of(view)


@connections_router.get(
    "/sources/{source_id}/connections",
    summary="The corpora following the source: upstream at B, imported A",
    responses=CONTENT_READ_RESPONSES,
)
async def list_connections(source_id: str, caller: Caller) -> list[ConnectionStatusBody]:
    record = await caller.content.hosting.describe(CollectionId.parse(source_id))
    await caller.require(Action.READ_REPOSITORY, record.project_id)
    views = await caller.content.source_connections.views(record.collection_id)
    dates: dict[str, datetime] = {}
    for view in views:
        for commit in (view.upstream, view.connection.last_imported):
            if commit is not None and str(commit) not in dates:
                version = await caller.content.collection_versions.resolve_version(
                    record.collection_id, commit
                )
                dates[str(commit)] = version.committed_at
    return [
        ConnectionStatusBody(
            **ConnectionBody.of(view).model_dump(),
            upstream_at=dates.get(str(view.upstream)),
            imported_at=dates.get(str(view.connection.last_imported)),
        )
        for view in views
    ]


@connections_router.post(
    "/sources/{source_id}/connections/{connection_id}/update",
    summary="Ask for the import of the branch's current head (an on_demand update or a retry)",
    responses=CONTENT_WRITE_RESPONSES,
)
async def request_update(source_id: str, connection_id: str, caller: Caller) -> ConnectionBody:
    record = await caller.content.hosting.describe(CollectionId.parse(source_id))
    await caller.require(Action.PROPOSE_CHANGE, record.project_id)
    view = await caller.content.source_connections.request_update(
        record.collection_id, connection_id
    )
    return ConnectionBody.of(view)
