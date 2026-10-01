"""Exact, attempt-scoped leaves for pausing a composed modelling run."""

from __future__ import annotations

from datamodel_workflow.core.errors import IntegrityViolation, stored_data_errors

from dataclasses import dataclass
from typing import Literal, Self

from gta.completion import Message
from pydantic import BaseModel, Field, model_validator

from ..corpus.config import CorpusSearchPolicy
from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.text_references import ReferenceId, TextSha256
from datamodel_workflow.core.models import FrozenModel
from .execution import RunBudget, reserved_request_tokens
from .modelling_evaluation import StageArtifacts
from .modelling_inputs import PreparedModellingRun, evidence_sources
from .modelling_output import (
    MAX_DURABLE_OUTPUT_BYTES,
    DurableStage,
    durable_stage,
    restore_durable_stage,
)
from .modelling_render import (
    initial_modelling_artifacts,
    modelling_execution_units,
    remember_modelling_result,
    render_prepared_modelling_stage_messages,
)
from .modelling_results import ModellingStageResult
from .prompts import PromptDefinition, PromptStage
from .request_tools import tool_definitions
from .search import SearchSession, parse_corpus_search_transcript


class ModellingCheckpoint(FrozenModel):
    """One completed source or stage, chained to its predecessor in one attempt."""

    schema_version: Literal[1] = 1
    run_id: ReferenceId
    input_sha256: TextSha256
    prompt_sha256: TextSha256
    prompt_source_sha256: TextSha256
    resolved_workflow_sha256: TextSha256
    ordinal: int = Field(ge=0, strict=True)
    previous_checkpoint_sha256: TextSha256 | None = None
    stage: DurableStage
    bound_inputs_sha256: TextSha256
    rendered_messages_sha256: TextSha256
    calls_used: int = Field(ge=0, strict=True)
    estimated_tokens_used: int = Field(ge=0, strict=True)
    checkpoint_sha256: TextSha256

    @model_validator(mode="after")
    def exact_content_hash(self) -> Self:
        if len(self.model_dump_json().encode("utf-8")) > MAX_DURABLE_OUTPUT_BYTES:
            raise ValueError("checkpoint exceeds the durable output size limit")
        if self.checkpoint_sha256 != json_sha256(
            self.model_dump(
                mode="json",
                exclude={"checkpoint_sha256"},
            )
        ):
            raise ValueError("checkpoint content hash differs from saved stage")
        return self


@dataclass(frozen=True)
class CheckpointResume:
    results: tuple[ModellingStageResult, ...]
    artifacts: StageArtifacts
    run_budget: RunBudget


def _prompt_source_hash(prepared: PreparedModellingRun) -> str:
    return json_sha256(prepared.prompt_source.model_dump(mode="json"))


def _artifact_hash(value: object) -> str:
    if isinstance(value, list):
        return json_sha256(value)
    if isinstance(value, BaseModel):
        return json_sha256(value.model_dump(mode="json"))
    raise IntegrityViolation("bound stage input has no durable artifact")


def _bound_inputs_hash(stage: PromptStage, artifacts: StageArtifacts) -> str:
    bindings = stage.inputs
    return json_sha256(
        {
            port: {
                "producer_id": producer,
                "sha256": _artifact_hash(artifacts[producer]),
            }
            for port, producer in bindings.items()
        }
    )


def _messages_hash(messages: tuple[Message, ...]) -> str:
    return json_sha256([message.model_dump(mode="json") for message in messages])


def expected_proposal_kind(stage: PromptStage) -> str:
    return {"verify_abox": "verification", "ai_review": "assessment"}.get(
        stage.parser,
        stage.parser,
    )


def _stage_reservations(
    saved: DurableStage,
    stage: PromptStage,
    max_output_tokens: int | None,
    *,
    estimated_output_tokens: int | None = None,
    search_policy: CorpusSearchPolicy | None = None,
) -> tuple[int, int]:
    assistant_indices = tuple(
        index
        for index, message in enumerate(saved.transcript)
        if message.role == "assistant"
    )
    if len(assistant_indices) != len(saved.usage_by_call):
        raise IntegrityViolation("checkpoint provider calls differ from saved usage")
    definitions = tool_definitions(tuple(stage.tools), search_policy=search_policy)
    tokens = sum(
        reserved_request_tokens(
            saved.transcript[:index],
            definitions,
            max_output_tokens,
            estimated_output_tokens=estimated_output_tokens,
        )
        for index in assistant_indices
    )
    return len(assistant_indices), tokens


def make_checkpoint(
    prepared: PreparedModellingRun,
    *,
    run_id: str,
    previous: ModellingCheckpoint | None,
    stage: PromptStage,
    result: ModellingStageResult,
    artifacts_before: StageArtifacts,
    rendered_messages: tuple[Message, ...],
    run_budget: RunBudget,
) -> ModellingCheckpoint:
    """Freeze one successful result only after its provider and checker complete."""
    if (
        not result.report.valid
        or result.proposal is None
        or result.stage_id != stage.id
    ):
        raise IntegrityViolation("only a successful matching stage can be checkpointed")
    if previous is not None and (
        previous.run_id != run_id
        or previous.input_sha256 != prepared.input_sha256
        or previous.prompt_sha256 != prepared.prompt_sha256
        or previous.prompt_source_sha256 != _prompt_source_hash(prepared)
        or previous.resolved_workflow_sha256 != prepared.resolved_workflow_sha256
    ):
        raise IntegrityViolation(
            "previous checkpoint belongs to another frozen attempt"
        )
    if (
        run_budget.max_calls
        != prepared.inputs.execution.limits.max_total_provider_calls
        or run_budget.max_estimated_tokens
        != prepared.inputs.execution.limits.max_total_estimated_tokens
    ):
        raise IntegrityViolation(
            "checkpoint budget limits differ from frozen configuration"
        )
    if result.transcript[: len(rendered_messages)] != rendered_messages:
        raise IntegrityViolation("checkpoint transcript differs from rendered request")
    saved = durable_stage(result)
    if saved.proposal_kind != expected_proposal_kind(stage):
        raise IntegrityViolation(
            "checkpoint proposal kind differs from its recipe stage"
        )
    if previous is not None and (
        run_budget.calls_used < previous.calls_used
        or run_budget.estimated_tokens_used < previous.estimated_tokens_used
    ):
        raise IntegrityViolation("checkpoint budget cannot decrease")
    payload = {
        "schema_version": 1,
        "run_id": run_id,
        "input_sha256": prepared.input_sha256,
        "prompt_sha256": prepared.prompt_sha256,
        "prompt_source_sha256": _prompt_source_hash(prepared),
        "resolved_workflow_sha256": prepared.resolved_workflow_sha256,
        "ordinal": previous.ordinal + 1 if previous else 0,
        "previous_checkpoint_sha256": previous.checkpoint_sha256 if previous else None,
        "stage": saved.model_dump(mode="json"),
        "bound_inputs_sha256": _bound_inputs_hash(stage, artifacts_before),
        "rendered_messages_sha256": _messages_hash(rendered_messages),
        "calls_used": run_budget.calls_used,
        "estimated_tokens_used": run_budget.estimated_tokens_used,
    }
    return ModellingCheckpoint.model_validate(
        {
            **payload,
            "stage": saved,
            "checkpoint_sha256": json_sha256(payload),
        }
    )


def restore_checkpoint_prefix(
    prepared: PreparedModellingRun,
    prompt_set: PromptDefinition,
    stages: tuple[PromptStage, ...],
    *,
    run_id: str,
    leaves: tuple[ModellingCheckpoint, ...],
    search_session: SearchSession | None = None,
) -> CheckpointResume:
    """Validate an ordered prefix before any remaining provider call is made."""
    units = modelling_execution_units(prepared, stages)
    if len(leaves) > len(units):
        raise IntegrityViolation("checkpoint has more results than the frozen recipe")
    artifacts = initial_modelling_artifacts(prepared.inputs)
    results: list[ModellingStageResult] = []
    calls_used = estimated_tokens_used = 0
    previous_hash: str | None = None
    prompt_source_sha256 = _prompt_source_hash(prepared)
    if (
        search_session is None
        and prepared.inputs.evidence.corpus_search_policy is not None
    ):
        search_session = SearchSession(
            policy=prepared.inputs.evidence.corpus_search_policy,
            project_id=prepared.inputs.scope.project_id,
            corpus_id=prepared.inputs.evidence.sources[0].document.corpus_id,
            prepared_sources=evidence_sources(prepared.inputs),
        )
    for ordinal, leaf in enumerate(leaves):
        with stored_data_errors():
            leaf = ModellingCheckpoint.model_validate_json(leaf.model_dump_json())
        stage, source_id = units[ordinal]
        if (
            leaf.run_id != run_id
            or leaf.input_sha256 != prepared.input_sha256
            or leaf.prompt_sha256 != prepared.prompt_sha256
            or leaf.prompt_source_sha256 != prompt_source_sha256
            or leaf.resolved_workflow_sha256 != prepared.resolved_workflow_sha256
            or leaf.ordinal != ordinal
            or leaf.previous_checkpoint_sha256 != previous_hash
            or (leaf.stage.stage_id, leaf.stage.source_id) != (stage.id, source_id)
        ):
            raise IntegrityViolation(
                "checkpoint differs from the frozen attempt or stage order"
            )
        if (
            not leaf.stage.report.valid
            or leaf.stage.proposal is None
            or leaf.stage.proposal_kind != expected_proposal_kind(stage)
        ):
            raise IntegrityViolation("checkpoint contains an incomplete stage")
        if leaf.bound_inputs_sha256 != _bound_inputs_hash(stage, artifacts):
            raise IntegrityViolation(
                "checkpoint typed inputs differ from prior saved artifacts"
            )
        rendered = render_prepared_modelling_stage_messages(
            prepared,
            stage,
            source_id=source_id,
            artifacts=artifacts,
        )
        if (
            leaf.rendered_messages_sha256 != _messages_hash(rendered)
            or leaf.stage.transcript[: len(rendered)] != rendered
        ):
            raise IntegrityViolation(
                "checkpoint request differs from frozen rendered messages"
            )
        result = restore_durable_stage(
            leaf.stage,
            max_triples=prepared.inputs.target.base.policy.max_triples,
        )
        with stored_data_errors():
            parse_corpus_search_transcript(
                leaf.stage.transcript,
                session=search_session,
                allow_search="corpus_search" in stage.tools,
            )
        added_calls, added_tokens = _stage_reservations(
            leaf.stage,
            stage,
            prepared.inputs.execution.limits.max_output_tokens,
            estimated_output_tokens=prepared.inputs.execution.limits.estimated_output_tokens,
            search_policy=prepared.inputs.evidence.corpus_search_policy,
        )
        calls_used += added_calls
        estimated_tokens_used += added_tokens
        if (
            leaf.calls_used != calls_used
            or leaf.estimated_tokens_used != estimated_tokens_used
        ):
            raise IntegrityViolation(
                "checkpoint budget counters differ from provider transcript"
            )
        remember_modelling_result(prepared, stage, result, results, artifacts)
        previous_hash = leaf.checkpoint_sha256
    budget = RunBudget(prepared.inputs.execution.limits)
    budget.restore_usage(calls_used, estimated_tokens_used)
    return CheckpointResume(tuple(results), artifacts, budget)
