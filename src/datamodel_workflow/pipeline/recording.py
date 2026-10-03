"""Verify frozen history once and reconstruct its typed step results."""

import json

from datamodel_workflow.core.completion import Message
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.corpus.sources import merge_evidence_sources
from datamodel_workflow.generation.search import (
    SearchSession,
    parse_corpus_search_transcript,
)
from datamodel_workflow.steps.kinds.context import OntologyContext, SourcesContext
from datamodel_workflow.core.errors import IntegrityViolation
from datamodel_workflow.steps.models import StepResult
from datamodel_workflow.steps.registry import StepRegistry
from .context import verify_prepared
from .models import Checkpoint, PreparedRun, RecordedRun


def verified_recorded_results(
    recorded: RecordedRun, registry: StepRegistry
) -> dict[str, StepResult]:
    """Verify saved history, including invalid checkpoints that cannot resume."""
    prepared = recorded.prepared
    verify_prepared(prepared)
    results = dict(prepared.bound_inputs)
    for bound_result in results.values():
        registry.codec(bound_result.reference.kind).decode(bound_result)
    previous_calls = previous_tokens = 0
    for ordinal, checkpoint in enumerate(recorded.checkpoints):
        if (
            checkpoint.run_id != prepared.run_id
            or checkpoint.input_sha256 != prepared.input_sha256
            or checkpoint.ordinal != ordinal
            or ordinal >= len(prepared.steps)
            or checkpoint.step_id != prepared.steps[ordinal].id
        ):
            raise IntegrityViolation("Checkpoint does not belong to this exact run")
        if (
            checkpoint.calls_used < previous_calls
            or checkpoint.estimated_tokens_used < previous_tokens
            or checkpoint.calls_used > prepared.limits.max_total_provider_calls
            or checkpoint.estimated_tokens_used
            > prepared.limits.max_total_estimated_tokens
            or len(checkpoint.usage_by_call) > checkpoint.calls_used - previous_calls
            or (
                checkpoint.sampling_by_call
                and len(checkpoint.sampling_by_call) != len(checkpoint.usage_by_call)
            )
            or len(checkpoint.calls) not in (0, len(checkpoint.usage_by_call))
        ):
            raise IntegrityViolation(
                "Recorded usage differs from cumulative calls or frozen limits"
            )
        previous_calls, previous_tokens = (
            checkpoint.calls_used,
            checkpoint.estimated_tokens_used,
        )
        result = checkpoint.result
        if ordinal < len(recorded.checkpoints) - 1 and (
            result is None or not checkpoint.report.valid
        ):
            raise IntegrityViolation("Failed checkpoint has subsequent history")
        if result is not None:
            step = prepared.steps[ordinal]
            spec = registry.get(step.kind)
            output_type = spec.output.name
            if spec.output_from is not None:
                producer = results.get(step.inputs[spec.output_from])
                if producer is None:
                    raise IntegrityViolation(
                        "Recorded step has no completed input producer"
                    )
                output_type = producer.reference.kind
            if (
                result.reference.producer_id != checkpoint.step_id
                or result.report != checkpoint.report
                or result.check_evidence != checkpoint.check_evidence
                or result.reference.kind != output_type
            ):
                raise IntegrityViolation(
                    "Checkpoint result differs from its recorded step"
                )
            registry.codec(result.reference.kind).decode(result)
            results[checkpoint.step_id] = result
    return results


def portable_checkpoint(checkpoint: Checkpoint) -> Checkpoint:
    """Remove opaque provider replay state from every recorded message home."""

    def message(value: Message) -> Message:
        return value.model_copy(
            update={
                "provider_state": None,
                "content": value.content
                if value.content is not None or value.tool_calls
                else "",
            }
        )

    turns = tuple(
        turn.model_copy(
            update={
                "messages": tuple(message(value) for value in turn.messages),
                "assistant_message": message(turn.assistant_message)
                if turn.assistant_message is not None
                else None,
            }
        )
        for turn in checkpoint.turns
    )
    return checkpoint.model_copy(
        update={
            "transcript": tuple(message(value) for value in checkpoint.transcript),
            "turns": turns,
        }
    )


def recorded_discovered_sources(
    prepared: PreparedRun, checkpoints: tuple[Checkpoint, ...]
) -> tuple[SourceDocument, ...]:
    """Replay recorded corpus replies against their frozen search policy."""
    session = None
    for checkpoint in checkpoints:
        step = prepared.steps[checkpoint.ordinal]
        if "corpus_search" not in step.tools or not checkpoint.transcript:
            continue
        ontology = OntologyContext.model_validate_json(
            json.dumps(step.context["ontology"])
        )
        sources = SourcesContext.model_validate_json(
            json.dumps(step.context["sources"])
        )
        if ontology.corpus_search_policy is None or not sources.documents:
            raise IntegrityViolation("Stored search transcript lacks its frozen policy")
        if session is None:
            session = SearchSession(
                policy=ontology.corpus_search_policy,
                project_id=prepared.scope.project_id,
                corpus_id=sources.documents[0].document.corpus_id,
                prepared_sources=merge_evidence_sources(
                    sources.documents, sources.materials
                ),
            )
        parse_corpus_search_transcript(checkpoint.transcript, session=session)
    return session.discovered_sources if session is not None else ()


def recorded_evidence_sources(
    prepared: PreparedRun, checkpoints: tuple[Checkpoint, ...]
) -> tuple[SourceDocument, ...]:
    """Exact primary, material and discovered sources available to recorded steps."""
    sources = prepared.documents
    for checkpoint in checkpoints:
        step = prepared.steps[checkpoint.ordinal]
        if "sources" in step.context:
            context = SourcesContext.model_validate_json(
                json.dumps(step.context["sources"])
            )
            sources = merge_evidence_sources(
                sources, merge_evidence_sources(context.documents, context.materials)
            )
    return merge_evidence_sources(
        sources, recorded_discovered_sources(prepared, checkpoints)
    )
