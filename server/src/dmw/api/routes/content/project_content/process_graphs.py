"""The process graph of a model version (process-governance.md PG-2): every process item in
the DMW process vocabulary, as canonical N-Triples. Reading needs `read_project`.

N-Triples is also Turtle, so `text/turtle` gets the same bytes. Derived on demand, never
stored.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from typing import Annotated, Final

from fastapi import APIRouter, Query, Request, Response

from dmw.accounts import Action
from dmw.api.routes.content.dependencies import CONTENT_READ_RESPONSES, Caller
from dmw.content.public.process import PROCESS_VOCABULARY_VERSION
from dmw.kernel.ids import ProjectId

N_TRIPLES: Final = "application/n-triples"
TURTLE: Final = "text/turtle"

process_graphs_router = APIRouter(tags=["process graph"])


@process_graphs_router.get(
    "/projects/{project_id}/content/process-graph",
    summary="The process graph of a model version (the latest if none is named)",
    responses={
        **CONTENT_READ_RESPONSES,
        200: {
            "description": f"Canonical N-Triples in the vocabulary {PROCESS_VOCABULARY_VERSION}.",
            "content": {N_TRIPLES: {}, TURTLE: {}},
        },
    },
    response_class=Response,
)
async def read_process_graph(
    project_id: str,
    request: Request,
    caller: Caller,
    version: Annotated[str | None, Query(description="Commit ID of the model version.")] = None,
) -> Response:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    model_version = await caller.model_version(project, version)
    graph = await caller.content.process_graphs.process_graph(model_version)
    media_type = TURTLE if TURTLE in request.headers.get("accept", "") else N_TRIPLES
    return Response(content=graph, media_type=media_type)
