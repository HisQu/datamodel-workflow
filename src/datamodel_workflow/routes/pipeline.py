"""Resource transport for the single prepared recipe queue."""

from collections.abc import Awaitable, Callable, Iterator
from contextlib import contextmanager
import json
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field

from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.pipeline.models import PreparedRun
from datamodel_workflow.steps.models import HumanInput
from datamodel_workflow.threads.pipeline import PipelineConflict, RecipeThread
from datamodel_workflow.runtime.pipeline import PipelineRuntime, PrepareCommand

from datamodel_workflow.http_errors import domain_errors


class RunRecipe(PrepareCommand):
    thread_id: str = Field(min_length=1, max_length=120)
    expected_revision: int = Field(ge=1, strict=True)


class HumanStepInput(FrozenModel):
    expected_revision: int = Field(ge=1, strict=True)
    input: HumanInput


class CancelRun(FrozenModel):
    expected_revision: int = Field(ge=1, strict=True)
    reason: str = Field(min_length=1)


class InputPortView(FrozenModel):
    types: list[str]
    required: bool


class StepView(FrozenModel):
    kind: str
    mode: Literal["ai", "computed", "human"]
    inputs: dict[str, InputPortView]
    needs: list[str]
    output: str


@contextmanager
def pipeline_errors() -> Iterator[None]:
    with domain_errors():
        try:
            yield
        except PipelineConflict as error:
            raise HTTPException(
                409, detail={"code": error.code, "message": error.public_message}
            ) from None


def create_pipeline_router(
    *,
    service_factory: Callable[[], Awaitable[PipelineRuntime]],
    scope: Callable[..., ThreadScope],
) -> APIRouter:
    router = APIRouter(prefix="/api", tags=["recipe runs"])

    @router.get("/steps", response_model=list[StepView])
    async def steps(owner: ThreadScope = Depends(scope)) -> list[StepView]:
        with pipeline_errors():
            service = await service_factory()
            return [
                StepView.model_validate_json(json.dumps(item))
                for item in service.registry.catalogue()
            ]

    @router.post("/runs", status_code=202, response_model=RecipeThread)
    async def start(
        body: RunRecipe, owner: ThreadScope = Depends(scope)
    ) -> RecipeThread:
        with pipeline_errors():
            service = await service_factory()
            prepared = await service.prepare(body.thread_id, owner, body)
            return await service.submit(
                body.thread_id, owner, body.expected_revision, prepared
            )

    @router.post("/runs/preview", response_model=PreparedRun)
    async def preview(
        body: RunRecipe, owner: ThreadScope = Depends(scope)
    ) -> PreparedRun:
        with pipeline_errors():
            service = await service_factory()
            return await service.prepare(body.thread_id, owner, body)

    @router.get("/runs/{thread_id}", response_model=RecipeThread)
    async def status(
        thread_id: str, owner: ThreadScope = Depends(scope)
    ) -> RecipeThread:
        with pipeline_errors():
            service = await service_factory()
            return await service.store.get(thread_id, owner)

    @router.post(
        "/runs/{thread_id}/human-input", status_code=202, response_model=RecipeThread
    )
    async def human(
        thread_id: str, body: HumanStepInput, owner: ThreadScope = Depends(scope)
    ) -> RecipeThread:
        with pipeline_errors():
            service = await service_factory()
            return await service.human(
                thread_id, owner, body.expected_revision, body.input
            )

    @router.post("/runs/{thread_id}/cancel", response_model=RecipeThread)
    async def cancel(
        thread_id: str, body: CancelRun, owner: ThreadScope = Depends(scope)
    ) -> RecipeThread:
        with pipeline_errors():
            service = await service_factory()
            return await service.cancel(
                thread_id, owner, body.expected_revision, body.reason
            )

    return router
