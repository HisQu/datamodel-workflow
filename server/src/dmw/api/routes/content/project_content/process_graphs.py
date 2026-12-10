"""The process graph of a model version (process-governance.md PG-2): every process item in
the DMW process ontology, as canonical N-Triples. Reading needs `read_project`.

Three variants, as an ontology release has its base and full artefacts (V14): the graph as
written (`asserted`, the default), what the OWL 2 RL closure of the version's process
ontology adds about it (`inferred`), and both (`full`). Asking for `inferred` beside
`asserted` tells which triples are inferred.

N-Triples is also Turtle, so `text/turtle` gets the same bytes. Derived on demand, never
stored.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from enum import StrEnum
from typing import Annotated, Final

from fastapi import APIRouter, Query, Request, Response

from dmw.accounts import Action
from dmw.api.routes.content.dependencies import CONTENT_READ_RESPONSES, Caller
from dmw.kernel.ids import ProjectId

N_TRIPLES: Final = "application/n-triples"
TURTLE: Final = "text/turtle"

process_graphs_router = APIRouter(tags=["process graph"])


class ProcessGraphVariant(StrEnum):
    ASSERTED = "asserted"
    """The graph as DMW writes it."""
    INFERRED = "inferred"
    """Only what the OWL 2 RL closure adds about the graph."""
    FULL = "full"
    """Both, sorted together."""


@process_graphs_router.get(
    "/projects/{project_id}/content/process-graph",
    summary="The process graph of a model version (the latest if none is named)",
    responses={
        **CONTENT_READ_RESPONSES,
        200: {
            "description": "Canonical N-Triples in the terms of the DMW process ontology the "
            "model version's closure uses.",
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
    variant: Annotated[
        ProcessGraphVariant,
        Query(
            description="`asserted`: the graph as written; `inferred`: what the OWL 2 RL "
            "closure of the version's process ontology adds about it, nothing about the "
            "ontology's own terms; `full`: both."
        ),
    ] = ProcessGraphVariant.ASSERTED,
) -> Response:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    model_version = await caller.model_version(project, version)
    graphs = caller.content.process_graphs
    if variant is ProcessGraphVariant.ASSERTED:
        graph = await graphs.process_graph(model_version)
    elif variant is ProcessGraphVariant.INFERRED:
        graph = await graphs.inferred_triples(model_version)
    else:
        lines = (await graphs.process_graph(model_version)).splitlines(keepends=True)
        lines += (await graphs.inferred_triples(model_version)).splitlines(keepends=True)
        graph = b"".join(sorted(lines))
    media_type = TURTLE if TURTLE in request.headers.get("accept", "") else N_TRIPLES
    return Response(content=graph, media_type=media_type)
