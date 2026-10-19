"""Health routes for container orchestration and monitoring.

- `GET /api/health/live`: the process is up and serving HTTP. Never touches dependencies.
- `GET /api/health/ready`: the server can do its work now, i.e. MongoDB answers. Otherwise
  503 problem details with code `dependency_unavailable`.
"""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict

from dmw.api.problem_responses import problem_response_documentation
from dmw.api.resources import database_connection
from dmw.kernel.persistence.ports import DatabaseConnection  # noqa: TC001 - FastAPI resolves it at runtime

health_router = APIRouter(prefix="/health", tags=["health"])


class LivenessReport(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    status: Literal["live"]


class ReadinessReport(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    status: Literal["ready"]


@health_router.get("/live", summary="The process is up")
async def report_liveness() -> LivenessReport:
    return LivenessReport(status="live")


@health_router.get(
    "/ready",
    summary="The server can serve requests: MongoDB is reachable",
    responses={503: problem_response_documentation("MongoDB is not reachable.")},
)
async def report_readiness(
    connection: Annotated[DatabaseConnection, Depends(database_connection)],
) -> ReadinessReport:
    await connection.verify_reachable()
    return ReadinessReport(status="ready")
