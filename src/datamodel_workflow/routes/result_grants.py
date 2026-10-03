"""Explicit exact-result grant, revocation and scoped result reads."""

from collections.abc import Awaitable, Callable

from fastapi import APIRouter, Depends
from pydantic import Field

from datamodel_workflow.core.artifacts import ArtifactRef
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.http_transport.errors import domain_errors, map_pipeline_error
from datamodel_workflow.pipeline.result_grants import ResultGrant
from datamodel_workflow.runtime.pipeline import PipelineRuntime
from datamodel_workflow.steps.models import StepResult
from .thread_contracts import RequestModel


class GrantResult(RequestModel):
    grant_id: str = Field(min_length=1, max_length=120, pattern=r"^[a-zA-Z0-9_-]+$")
    reference: ArtifactRef
    recipient: ThreadScope


class ReadResult(RequestModel):
    reference: ArtifactRef


def create_result_grants_router(
    *,
    service_factory: Callable[[], Awaitable[PipelineRuntime]],
    scope: Callable[..., Awaitable[ThreadScope]],
) -> APIRouter:
    router = APIRouter(prefix="/api/results", tags=["result sharing"])

    @router.post("/grants", response_model=ResultGrant)
    async def grant(
        body: GrantResult, owner: ThreadScope = Depends(scope)
    ) -> ResultGrant:
        with domain_errors(map_pipeline_error):
            service = await service_factory()
            return await service.results.grant_result(
                ResultGrant(
                    grant_id=body.grant_id,
                    reference=body.reference,
                    recipient=body.recipient,
                    producer=owner,
                ),
                owner,
            )

    @router.post("/grants/{grant_id}/revoke", response_model=ResultGrant)
    async def revoke(grant_id: str, owner: ThreadScope = Depends(scope)) -> ResultGrant:
        with domain_errors(map_pipeline_error):
            service = await service_factory()
            if service.results.grants is None:
                raise InvalidRequest(
                    "Result sharing is disabled", code="pipeline.grant_disabled"
                )
            return await service.results.grants.revoke(grant_id, owner)

    @router.post("/read", response_model=StepResult)
    async def read(body: ReadResult, owner: ThreadScope = Depends(scope)) -> StepResult:
        with domain_errors(map_pipeline_error):
            service = await service_factory()
            return (
                await service.results.lookup(
                    body.reference,
                    owner,
                    check_sources=service.results.readonly_sources,
                )
            ).result

    return router
