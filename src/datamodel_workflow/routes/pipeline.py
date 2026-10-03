"""Resource transport for the single prepared recipe queue."""

from collections.abc import Awaitable, Callable
import json
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import Field

from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.core.completion import CallRecord, SamplingSettings, Usage
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.datamodel.validation.check_outcome import CheckEvidence
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.pipeline.models import PreparedRun, SoftwareRevision
from datamodel_workflow.pipeline.run_projection import RunNodes, project_run_nodes
from datamodel_workflow.pipeline.preview import StepPreview, rendered_steps
from datamodel_workflow.steps.models import HumanInput, StepResult
from datamodel_workflow.threads.pipeline import RecipeThread
from datamodel_workflow.runtime.pipeline import PipelineRuntime
from datamodel_workflow.pipeline.models import PrepareCommand

from datamodel_workflow.http_transport.errors import domain_errors, map_pipeline_error
from .thread_contracts import RequestModel
from datamodel_workflow.threads.run_events import (
    recorded_run_events,
    recorded_run_prefix,
)
from .thread_item_responses import (
    PublicReference,
    TranscriptMessageView,
    GenerationTurnView,
)


class RunRecipe(PrepareCommand, RequestModel):
    thread_id: str = Field(min_length=1, max_length=120)
    expected_revision: int = Field(ge=1, strict=True)


class RunPreview(PreparedRun):
    """HTTP projection only; rendered messages are not another stored preparation."""

    preview_steps: tuple[StepPreview, ...]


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
    additional_inputs: InputPortView | None = Field(
        default=None, exclude_if=lambda value: value is None
    )


class RecordedCheckpointView(PublicReference):
    """Portable checkpoint fields; provider replay state is never public."""

    run_id: str
    input_sha256: str
    ordinal: int
    step_id: str
    result: StepResult | None
    report: StageReport
    check_evidence: CheckEvidence | None = None
    actor_id: str
    actor_mode: Literal["person", "software"]
    action: HumanInput | None
    created_at: str
    turns: tuple[GenerationTurnView, ...]
    transcript: tuple[TranscriptMessageView, ...]
    usage_by_call: tuple[Usage, ...]
    sampling_by_call: tuple[SamplingSettings | None, ...]
    calls: tuple[CallRecord, ...] = ()
    software: SoftwareRevision | None = None
    calls_used: int
    estimated_tokens_used: int
    elapsed_seconds: float


class RecordedRunView(PublicReference):
    prepared: PreparedRun
    checkpoints: tuple[RecordedCheckpointView, ...]


def create_pipeline_router(
    *,
    service_factory: Callable[[], Awaitable[PipelineRuntime]],
    scope: Callable[..., Awaitable[ThreadScope]],
) -> APIRouter:
    router = APIRouter(prefix="/api", tags=["recipe runs"])

    @router.get("/steps", response_model=list[StepView])
    async def steps(owner: ThreadScope = Depends(scope)) -> list[StepView]:
        with domain_errors(map_pipeline_error):
            service = await service_factory()
            return [
                StepView.model_validate_json(json.dumps(item))
                for item in service.registry.catalogue()
            ]

    @router.post("/runs", status_code=202, response_model=RecipeThread)
    async def start(
        body: RunRecipe, owner: ThreadScope = Depends(scope)
    ) -> RecipeThread:
        with domain_errors(map_pipeline_error):
            service = await service_factory()
            prepared = await service.prepare(body.thread_id, owner, body)
            return await service.submit(
                body.thread_id, owner, body.expected_revision, prepared
            )

    @router.post("/runs/preview", response_model=RunPreview)
    async def preview(
        body: RunRecipe, owner: ThreadScope = Depends(scope)
    ) -> RunPreview:
        with domain_errors(map_pipeline_error):
            service = await service_factory()
            prepared = await service.prepare(body.thread_id, owner, body)
            return RunPreview(
                **{name: getattr(prepared, name) for name in PreparedRun.model_fields},
                preview_steps=rendered_steps(prepared, service.registry),
            )

    @router.get("/runs/{thread_id}", response_model=RecipeThread)
    async def status(
        thread_id: str, owner: ThreadScope = Depends(scope)
    ) -> RecipeThread:
        with domain_errors(map_pipeline_error):
            service = await service_factory()
            return await service.store.get(thread_id, owner)

    @router.get("/runs/{thread_id}/recording", response_model=RecordedRunView)
    async def recording(
        thread_id: str, run_id: str | None = None, owner: ThreadScope = Depends(scope)
    ) -> RecordedRunView:
        with domain_errors(map_pipeline_error):
            service = await service_factory()
            return RecordedRunView.model_validate(
                await service.recording(thread_id, owner, run_id)
            )

    @router.get("/runs/{thread_id}/nodes", response_model=RunNodes)
    async def nodes(
        thread_id: str, run_id: str | None = None, owner: ThreadScope = Depends(scope)
    ) -> RunNodes:
        with domain_errors(map_pipeline_error):
            service = await service_factory()
            thread = await service.store.get(thread_id, owner)
            selected_run = run_id or (
                thread.prepared.run_id if thread.prepared else None
            )
            recorded = recorded_run_prefix(
                thread, await service.recording(thread_id, owner, selected_run)
            )
            return project_run_nodes(
                recorded,
                service.registry,
                recorded_run_events(thread, recorded.prepared.run_id),
            )

    @router.post(
        "/runs/{thread_id}/human-input", status_code=202, response_model=RecipeThread
    )
    async def human(
        thread_id: str, body: HumanStepInput, owner: ThreadScope = Depends(scope)
    ) -> RecipeThread:
        with domain_errors(map_pipeline_error):
            service = await service_factory()
            return await service.human(
                thread_id, owner, body.expected_revision, body.input
            )

    @router.post("/runs/{thread_id}/cancel", response_model=RecipeThread)
    async def cancel(
        thread_id: str, body: CancelRun, owner: ThreadScope = Depends(scope)
    ) -> RecipeThread:
        with domain_errors(map_pipeline_error):
            service = await service_factory()
            return await service.cancel(
                thread_id, owner, body.expected_revision, body.reason
            )

    return router
