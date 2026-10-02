"""Resource transport for the single prepared recipe queue."""

from collections.abc import Awaitable, Callable, Iterator
from contextlib import contextmanager
import json
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field

from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.core.completion import Usage
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.pipeline.models import PreparedRun
from datamodel_workflow.steps.models import HumanInput, StepResult
from datamodel_workflow.threads.pipeline import PipelineConflict, RecipeThread
from datamodel_workflow.runtime.pipeline import PipelineRuntime, PrepareCommand

from datamodel_workflow.http_errors import domain_errors
from .thread_contracts import RequestModel
from .thread_item_responses import (
    PublicReference,
    TranscriptMessageView,
    GenerationTurnView,
)


class RunRecipe(PrepareCommand, RequestModel):
    thread_id: str = Field(min_length=1, max_length=120)
    expected_revision: int = Field(ge=1, strict=True)


class HumanStepInput(FrozenModel, RequestModel):
    expected_revision: int = Field(ge=1, strict=True)
    input: HumanInput


class CancelRun(FrozenModel, RequestModel):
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


class RecordedCheckpointView(PublicReference):
    """Portable checkpoint fields; provider replay state is never public."""

    run_id: str
    input_sha256: str
    ordinal: int
    step_id: str
    result: StepResult | None
    report: StageReport
    actor_id: str
    actor_mode: Literal["person", "software"]
    action: HumanInput | None
    created_at: str
    turns: tuple[GenerationTurnView, ...]
    transcript: tuple[TranscriptMessageView, ...]
    usage_by_call: tuple[Usage, ...]
    calls_used: int
    estimated_tokens_used: int
    elapsed_seconds: float


class RecordedRunView(PublicReference):
    prepared: PreparedRun
    checkpoints: tuple[RecordedCheckpointView, ...]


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

    @router.get("/runs/{thread_id}/recording", response_model=RecordedRunView)
    async def recording(
        thread_id: str, run_id: str | None = None, owner: ThreadScope = Depends(scope)
    ) -> RecordedRunView:
        with pipeline_errors():
            service = await service_factory()
            return RecordedRunView.model_validate(
                await service.recording(thread_id, owner, run_id)
            )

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
