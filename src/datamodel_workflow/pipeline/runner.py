"""One checkpointed loop for AI, computed and authorized human steps."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from typing import cast

from pydantic import BaseModel, JsonValue, TypeAdapter

from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from datamodel_workflow.core.artifacts import SavedArtifactOrigin
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.corpus.sources import merge_evidence_sources
from datamodel_workflow.core.reports import Issue, StageReport
from datamodel_workflow.generation.context import (
    CompletionSelection,
    Message,
)
from datamodel_workflow.generation.execution import (
    ProviderExecution,
    RunBudget,
    StageExecution,
    StageInterrupted,
    ToolRuntime,
    run_stage,
)
from datamodel_workflow.core.limits import RunLimits
from datamodel_workflow.datamodel.validation.check_outcome import (
    CheckEvidence,
    CheckOutcome,
)

from .context import render, render_feedback, render_finish
from .recording import verified_recorded_results
from .models import (
    AutomationPolicy,
    Checkpoint,
    PreparedRun,
    PreparedStep,
    RecipeStep,
    RunResult,
    RecordedRun,
    SoftwareRevision,
)
from datamodel_workflow.steps.kinds.human import parse_human_payload
from datamodel_workflow.steps.models import HumanInput, StepResult
from datamodel_workflow.steps.registry import StepRegistry, StepSpec
from datamodel_workflow.steps.models import StepFrame, StepServices


@dataclass(frozen=True)
class RunPorts:
    registry: StepRegistry
    execution: ProviderExecution
    services: StepServices
    checkpoint: Callable[[Checkpoint], Awaitable[None]]
    tools: Callable[[PreparedStep], ToolRuntime | None] | None = None
    now: Callable[[], datetime] = lambda: datetime.now(UTC)
    origin: Callable[[PreparedStep, str], SavedArtifactOrigin] | None = None
    discovered_sources: Callable[[], tuple[SourceDocument, ...]] | None = None
    software: SoftwareRevision | None = None
    before_step: Callable[[PreparedStep, HumanInput | None], Awaitable[None]] | None = (
        None
    )


@dataclass(frozen=True)
class StageRequest:
    selection: CompletionSelection
    messages: tuple[Message, ...]
    run_limits: RunLimits
    temperature: float | None


def requires_provider(
    steps: Sequence[RecipeStep], registry: StepRegistry, automation: AutomationPolicy
) -> bool:
    return any(
        registry.get(step.kind).mode == "ai" and step.id not in automation.human_steps
        for step in steps
    )


def _restore(
    prepared: PreparedRun,
    registry: StepRegistry,
    resume: tuple[Checkpoint, ...],
    budget: RunBudget,
) -> dict[str, StepResult]:
    results = verified_recorded_results(
        RecordedRun(prepared=prepared, checkpoints=resume), registry
    )
    if any(
        not checkpoint.report.valid or checkpoint.result is None
        for checkpoint in resume
    ):
        raise InvalidRequest(
            "An invalid run needs a new preparation", code="pipeline.resume_invalid"
        )
    if resume:
        last = resume[-1]
        budget.restore_usage(
            last.calls_used,
            last.estimated_tokens_used,
            elapsed_seconds=last.elapsed_seconds,
        )
    return results


def _inputs(
    step: PreparedStep, results: Mapping[str, StepResult]
) -> dict[str, StepResult]:
    try:
        return {port: results[producer] for port, producer in step.inputs.items()}
    except KeyError as error:
        raise IntegrityViolation("Prepared input has no completed producer") from error


def _human(
    prepared: PreparedRun,
    step: PreparedStep,
    spec: StepSpec,
    inputs: Mapping[str, StepResult],
    supplied: Mapping[str, HumanInput],
) -> tuple[HumanInput | None, bool]:
    request = supplied.get(step.id)
    if request is not None:
        if request.step_id != step.id or request.actor_id != prepared.scope.owner_id:
            raise InvalidRequest(
                "Human input must be supplied by the run owner",
                code="pipeline.human_owner",
            )
        return request, False
    automatic = spec.accepts_automatically and prepared.automation.automatic_acceptance
    automatic = (
        automatic
        and bool(inputs)
        and all(result.report.valid for result in inputs.values())
    )
    if automatic:
        return HumanInput(
            step_id=step.id,
            actor_id=prepared.scope.owner_id,
            reason="Configured automatic acceptance of fully valid results",
            payload={"operation_id": f"{prepared.run_id}:{step.id}"},
        ), True
    return None, False


def _deadline_report() -> StageReport:
    return StageReport(
        valid=False,
        issues=(
            Issue(
                code="run_deadline_exceeded",
                location="request",
                message="run deadline reached during step production or checks",
            ),
        ),
    )


async def _produce(
    prepared: PreparedRun,
    step: PreparedStep,
    spec: StepSpec,
    frame: StepFrame,
    ports: RunPorts,
    budget: RunBudget,
    request: HumanInput | None,
) -> StageExecution[BaseModel]:
    remaining = budget.remaining_seconds()
    if remaining is not None and remaining <= 0:
        return StageExecution(None, _deadline_report(), ())
    if request is not None and spec.mode != "human":
        output = parse_human_payload(frame, spec.output.schema)
        report = await spec.check(output, frame)
        return StageExecution(
            output, report, (), check_evidence=getattr(report, "check_evidence", None)
        )
    if spec.mode != "ai":
        if spec.produce is None:
            raise IntegrityViolation("Non-AI step has no producer")
        output = await spec.produce(frame)
        report = await spec.check(output, frame)
        return StageExecution(
            output, report, (), check_evidence=getattr(report, "check_evidence", None)
        )
    if spec.parse is None:
        raise IntegrityViolation("AI step has no parser")
    if prepared.selection is None:
        raise InvalidRequest(
            "AI steps require a provider selection", code="pipeline.selection_required"
        )

    async def evaluate(raw: str) -> tuple[BaseModel | None, StageReport]:
        if ports.execution.before_sensitive_use is not None:
            await ports.execution.before_sensitive_use()
        current_frame = _live_sources(frame, ports)
        assert spec.parse is not None
        output, issues = spec.parse(raw, current_frame)
        if output is None:
            return None, StageReport(valid=False, issues=issues)
        remaining = budget.remaining_seconds()
        if remaining is not None and remaining <= 0:
            return output, _deadline_report()
        try:
            async with asyncio.timeout(remaining):
                report = await spec.check(output, current_frame)
        except TimeoutError:
            return output, _deadline_report()
        return output, CheckOutcome(
            valid=report.valid and not issues,
            issues=(*issues, *report.issues),
            check_evidence=getattr(report, "check_evidence", None),
        )

    call = StageRequest(
        prepared.selection,
        render(step, frame.inputs),
        prepared.limits,
        prepared.temperature,
    )
    execution = await run_stage(
        call,
        evaluate=evaluate,
        feedback=lambda issues: render_feedback(step, issues),
        execution=ports.execution,
        tools=ports.tools(step) if ports.tools else None,
        run_budget=budget,
        finish=render_finish(step),
    )
    return execution


async def _produce_bounded_step(
    prepared: PreparedRun,
    step: PreparedStep,
    spec: StepSpec,
    frame: StepFrame,
    ports: RunPorts,
    budget: RunBudget,
    request: HumanInput | None,
) -> tuple[StageExecution[BaseModel], Exception | None]:
    """Bound non-provider work and retain interrupted AI work for checkpointing."""
    if spec.mode == "ai" and request is None:
        try:
            return await _produce(
                prepared, step, spec, frame, ports, budget, request
            ), None
        except StageInterrupted as error:
            # This producer evaluates only BaseModel outputs.
            return cast(StageExecution[BaseModel], error.partial), error.cause
    try:
        async with asyncio.timeout(budget.remaining_seconds()):
            execution = await _produce(
                prepared, step, spec, frame, ports, budget, request
            )
        return execution, None
    except TimeoutError:
        return StageExecution(None, _deadline_report(), ()), None


def _result(
    spec: StepSpec,
    step: PreparedStep,
    output: BaseModel,
    report: StageReport,
    frame: StepFrame,
    registry: StepRegistry,
    check_evidence: CheckEvidence | None,
) -> StepResult:
    if spec.project is None:
        result = spec.output.encode(step.id, output, report)
    else:
        projected = spec.project(output, frame)
        codec = registry.codec(projected.reference.kind)
        result = codec.encode(step.id, codec.decode(projected), report)
    return result.model_copy(update={"check_evidence": check_evidence})


def _validation_frame(
    result: StepResult,
    prepared: PreparedRun,
    results: Mapping[str, StepResult],
    services: StepServices,
    registry: StepRegistry,
) -> StepFrame | None:
    if results.get(result.reference.producer_id) != result:
        return None
    origin = result.reference.origin
    if origin is not None and origin.attempt_id != prepared.run_id:
        return None
    step = next(
        (item for item in prepared.steps if item.id == result.reference.producer_id),
        None,
    )
    if step is None:
        return None
    spec = registry.get(step.kind)
    bound = _inputs(step, results)
    if spec.output_from is not None:
        return _validation_frame(
            bound[spec.output_from], prepared, results, services, registry
        )
    return StepFrame(bound, step.context, services)


def _live_sources(frame: StepFrame, ports: RunPorts) -> StepFrame:
    if ports.discovered_sources is None:
        return frame
    source_context = frame.context.get("sources")
    if not isinstance(source_context, dict):
        return frame
    materials = TypeAdapter(tuple[SourceDocument, ...]).validate_json(
        json.dumps(source_context.get("materials", []))
    )
    combined = merge_evidence_sources(materials, ports.discovered_sources())
    current: dict[str, JsonValue] = {
        **source_context,
        "materials": TypeAdapter(list[JsonValue]).validate_python(
            [source.model_dump(mode="json") for source in combined]
        ),
    }
    return replace(frame, context={**frame.context, "sources": current})


async def run(
    prepared: PreparedRun,
    ports: RunPorts,
    *,
    resume: tuple[Checkpoint, ...] = (),
    human_inputs: Mapping[str, HumanInput] | None = None,
) -> RunResult:
    budget = RunBudget(prepared.limits)
    results = _restore(prepared, ports.registry, resume, budget)
    if ports.execution.before_sensitive_use is not None:
        await ports.execution.before_sensitive_use()
    checkpoints = list(resume)

    async def check_result(result: StepResult, frame: StepFrame) -> StageReport:
        codec = ports.registry.codec(result.reference.kind)
        original = _validation_frame(
            frame.inputs["target"], prepared, results, services, ports.registry
        )
        if original is None:
            if ports.services.result_check is None:
                raise IntegrityViolation(
                    "Reused result requires its original checking context"
                )
            return await ports.services.result_check(result, frame)
        if codec.check is None:
            raise IntegrityViolation("Result type has no check")
        return await codec.check(codec.decode(result), _live_sources(original, ports))

    def encode_result(target: StepResult, payload: dict[str, JsonValue]) -> StepResult:
        codec = ports.registry.codec(target.reference.kind)
        value = codec.schema.model_validate_json(json.dumps(payload))
        return codec.encode(
            target.reference.producer_id, value, StageReport(valid=False)
        )

    services = replace(
        ports.services, result_check=check_result, result_encode=encode_result
    )
    for ordinal, step in enumerate(prepared.steps[len(resume) :], len(resume)):
        spec = ports.registry.get(step.kind)
        bound = _inputs(step, results)
        context = dict(step.context)
        automatic = False
        request = None
        if spec.mode == "human" or step.id in prepared.automation.human_steps:
            request, automatic = _human(prepared, step, spec, bound, human_inputs or {})
            if request is None:
                return RunResult(
                    run_id=prepared.run_id,
                    status="paused",
                    checkpoints=tuple(checkpoints),
                    pending_step_id=step.id,
                )
            context["human"] = request.model_dump(mode="json")
        if ports.before_step is not None:
            await ports.before_step(step, request)
        if ports.execution.before_sensitive_use is not None:
            await ports.execution.before_sensitive_use()
        frame = _live_sources(StepFrame(bound, context, services), ports)
        execution, interruption = await _produce_bounded_step(
            prepared, step, spec, frame, ports, budget, request
        )
        output = execution.output
        report = StageReport(
            valid=execution.report.valid, issues=execution.report.issues
        )
        result = (
            _result(
                spec,
                step,
                output,
                report,
                frame,
                ports.registry,
                execution.check_evidence,
            )
            if output is not None
            else None
        )
        if result is not None and ports.origin is not None:
            reference = result.reference.model_copy(
                update={"origin": ports.origin(step, result.reference.sha256)}
            )
            result = result.model_copy(update={"reference": reference})
        checkpoint = Checkpoint(
            run_id=prepared.run_id,
            input_sha256=prepared.input_sha256,
            ordinal=ordinal,
            step_id=step.id,
            result=result,
            report=report,
            check_evidence=execution.check_evidence,
            actor_id=request.actor_id if request and not automatic else "dmw",
            actor_mode="person" if request and not automatic else "software",
            action=request,
            created_at=ports.now().isoformat(),
            turns=execution.turns,
            transcript=execution.transcript,
            usage_by_call=execution.usage_by_call,
            sampling_by_call=execution.sampling_by_call,
            calls=execution.calls,
            software=ports.software,
            calls_used=budget.calls_used,
            estimated_tokens_used=budget.estimated_tokens_used,
            elapsed_seconds=budget.elapsed_seconds(),
        )
        await ports.checkpoint(checkpoint)
        checkpoints.append(checkpoint)
        if interruption is not None:
            raise interruption
        if not report.valid or result is None:
            return RunResult(
                run_id=prepared.run_id, status="invalid", checkpoints=tuple(checkpoints)
            )
        results[step.id] = result
    return RunResult(
        run_id=prepared.run_id, status="complete", checkpoints=tuple(checkpoints)
    )
