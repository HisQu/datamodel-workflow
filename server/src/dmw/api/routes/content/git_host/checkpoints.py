"""The project's checkpoint: its own Git as one Git bundle (requirements §11, F6; Johannes,
2 Nov: "Download only"; ADR-0042, built provisionally, awaiting acceptance).

Whoever may clone the project's repositories (`read_repository`) may download it: it holds
nothing that cloning each repository does not give. No `from __future__ import annotations`:
FastAPI reads route annotations at runtime.
"""

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from dmw.accounts import Action
from dmw.api.routes.content.dependencies import CONTENT_READ_RESPONSES, Caller
from dmw.kernel.ids import ProjectId

checkpoints_router = APIRouter(tags=["git host"])


@checkpoints_router.get(
    "/projects/{project_id}/checkpoint",
    summary="The project's own Git as one Git bundle",
    response_class=StreamingResponse,
    responses={
        **CONTENT_READ_RESPONSES,
        200: {
            "description": "A Git bundle: `git clone --mirror <file>` restores it.",
            "content": {"application/octet-stream": {}},
        },
    },
)
async def download_checkpoint(project_id: str, caller: Caller) -> StreamingResponse:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_REPOSITORY, project)
    names = await caller.accounts.projects.names([project])
    written = await caller.content.checkpoints.bundle(project, project_name=names.get(project, ""))
    return StreamingResponse(
        written.stream(),
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": f'attachment; filename="{written.file_name}"',
            "Content-Length": str(written.size_bytes),
            "Cache-Control": "private, no-store",
        },
    )
