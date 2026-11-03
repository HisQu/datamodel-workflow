"""Which deploy this server runs (F160): `GET /api/server/build`, for the help menu.

`just deploy-archive` names the commit it packs in `server/build.json`
(scripts/deploy_archive.py), and server/Dockerfile carries that file, when it is there, to
`BUILD_FILE`. The server answers that commit and when it started, which is when the deploy went
live. A server run from a checkout has no such file: its `commit` is null and the help menu
shows no line. The file is read once, at start, and only a full commit id in it is believed.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Final

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field

from dmw.api.routes.accounts.dependencies import AUTHENTICATED_ROUTE_RESPONSES, current_principal

BUILD_FILE: Final = Path("/opt/dmw-build/build.json")
"""Where server/Dockerfile puts the deploy archive's `server/build.json`."""

_COMMIT: Final = re.compile(r"^[0-9a-f]{40}$")


def deployed_commit(build_file: Path) -> str | None:
    """The commit the deploy archive named, or `None`: no file, or not what the archive writes."""
    try:
        recorded: object = json.loads(build_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    commit = recorded.get("commit") if isinstance(recorded, dict) else None
    return commit if isinstance(commit, str) and _COMMIT.fullmatch(commit) is not None else None


class ServerBuildBody(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    commit: str | None = Field(
        description="The deployed commit; `null` for a server run from a checkout."
    )
    started_at: datetime = Field(
        description="When this server started: the deploy, or its last restart."
    )


def server_build_router(build_file: Path, started_at: datetime) -> APIRouter:
    """`/api/server/build`: what `build_file` names, and `started_at`, to signed-in people."""
    router = APIRouter(prefix="/server", tags=["server"])
    build = ServerBuildBody(commit=deployed_commit(build_file), started_at=started_at)

    @router.get(
        "/build",
        summary="The deployed commit this server runs, and when it started",
        dependencies=[Depends(current_principal)],
        responses=AUTHENTICATED_ROUTE_RESPONSES,
    )
    async def server_build() -> ServerBuildBody:
        return build

    return router
