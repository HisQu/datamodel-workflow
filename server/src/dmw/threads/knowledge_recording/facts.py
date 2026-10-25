"""Which Thread entries hold outputs that are data, and their recorded facts for module D
(knowledge-data.md K-1, K-2; threads.md T-14). Pure functions over the loaded path, the
turn's provenance and the label list version: no model text enters provenance.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING

from dmw.content.public.process import AnnotationDestination
from dmw.data import (
    AgentGeneration,
    ExtractionFacts,
    HumanGeneration,
    InstanceDataFacts,
    LabelFacts,
    RecordedAgent,
    RecordedAnnotation,
    RecordedEvidence,
    RecordedRoute,
    RecordedStatement,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import TurnId
from dmw.threads.domain.entries import (
    ForkOriginPayload,
    HumanInputPayload,
    HumanStepRequestedPayload,
    UserAuthor,
)
from dmw.threads.domain.turn_entries import (
    AnnotationSet,
    InstanceDataSet,
    StepOutputPayload,
    TurnFinishedPayload,
    TurnRequestedPayload,
)
from dmw.threads.protocol.turns import AgentRoute as ProtocolAgentRoute
from dmw.threads.protocol.turns import TurnOutcome

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.public.process import LabelListContent
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.services.thread_reads.reads import TurnProvenance


@dataclass(frozen=True, slots=True)
class AgentOutput:
    """A completed agent turn's final annotation set or instance data."""

    finished: ThreadEntry
    output: ThreadEntry
    annotations: AnnotationSet | InstanceDataSet
    turn_id: TurnId


@dataclass(frozen=True, slots=True)
class HumanOutput:
    """A participant's confirmed or edited annotation set or instance data (W-11)."""

    entry: ThreadEntry
    request: ThreadEntry
    annotations: AnnotationSet | InstanceDataSet


type DataOutput = AgentOutput | HumanOutput


def data_output_at(  # noqa: PLR0911 - one return per entry kind
    path: Sequence[ThreadEntry], number: int
) -> DataOutput | None:
    """The output that is data at entry `number`: a `turn_finished` of a completed turn
    whose final output is an annotation set, that final `step_output` itself, or a
    `human_input` with an annotation set. `None` for any other entry."""
    by_number = {entry.number: entry for entry in path}
    entry = by_number.get(number)
    if entry is None:
        return None
    match entry.payload:
        case TurnFinishedPayload() as finished:
            return _agent_output(by_number, entry, finished)
        case StepOutputPayload(turn_id=turn_id):
            output = next(
                (
                    _agent_output(by_number, candidate, candidate.payload)
                    for candidate in path
                    if isinstance(candidate.payload, TurnFinishedPayload)
                    and candidate.payload.turn_id == turn_id
                ),
                None,
            )
            # Only the turn's final submission is its output (W-6).
            return output if output is not None and output.output.number == number else None
        case HumanInputPayload(
            result=AnnotationSet() | InstanceDataSet() as annotations, answers_entry=answers
        ):
            request = by_number.get(answers)
            if request is None or not isinstance(request.payload, HumanStepRequestedPayload):
                return None
            if _reviews_content_annotations(by_number, request.payload):
                return None
            return HumanOutput(entry=entry, request=request, annotations=annotations)
        case _:
            return None


def _goes_to_content(request: ThreadEntry | None) -> bool:
    return (
        request is not None
        and isinstance(request.payload, TurnRequestedPayload)
        and request.payload.expected_output.destination is AnnotationDestination.CONTENT_CHANGE_SET
    )


def _reviews_content_annotations(
    by_number: dict[int, ThreadEntry], request: HumanStepRequestedPayload
) -> bool:
    """Whether a review step reviews annotations an agent step made as content."""
    for item in request.inputs:
        reviewed = by_number.get(item.from_entry) if item.from_entry is not None else None
        if reviewed is None or not isinstance(reviewed.payload, StepOutputPayload):
            continue
        turn_id = reviewed.payload.turn_id
        turn_request = next(
            (
                entry
                for entry in by_number.values()
                if isinstance(entry.payload, TurnRequestedPayload)
                and entry.payload.turn_id == turn_id
            ),
            None,
        )
        if _goes_to_content(turn_request):
            return True
    return False


def agent_facts(
    output: AgentOutput,
    provenance: TurnProvenance,
    *,
    project_id: str,
    label_list: LabelListContent | None,
) -> ExtractionFacts:
    request = provenance.request
    requested = request.payload
    finished = output.finished.payload
    if not isinstance(requested, TurnRequestedPayload) or not isinstance(
        finished, TurnFinishedPayload
    ):
        raise DmwError(ErrorCode.THREAD_LOG_INVALID, "A turn's request or result is missing.")
    versions = requested.versions_used
    route = requested.route
    content = _content(output.annotations, label_list, entity_root=None)
    return ExtractionFacts(
        project_id=project_id,
        thread_id=output.output.thread_id,
        output_entry=output.output.number,
        recorded_at=output.output.at,
        document=content.document,
        documents=output.annotations.documents,
        label_list=content.label_list,
        annotations=content.annotations,
        labels=content.labels,
        instance_data=content.instance_data,
        generation=AgentGeneration(
            kind="agent_turn",
            turn_id=str(output.turn_id),
            request_entry=request.number,
            result_entry=output.finished.number,
            step_key=requested.step_key,
            workflow=versions.workflow,
            step=requested.step,
            prompt=versions.prompt,
            content_version=versions.content_version,
            corpus_version=versions.corpus_version,
            subject=versions.subject,
            references_read=provenance.references_read,
            input_entries=versions.input_entries,
            input_digest=requested.input_digest,
            route=(
                RecordedRoute(kind="agent", name=route.agent_id, requested_model=route.model_id)
                if isinstance(route, ProtocolAgentRoute)
                else RecordedRoute(
                    kind="api_key", name=route.route_id, requested_model=route.model_id
                )
            ),
            ran=(
                RecordedAgent(
                    name=finished.agent.name,
                    version=finished.agent.version,
                    model=finished.agent.model_id,
                )
                if finished.agent is not None
                else None
            ),
            host=provenance.host,
            connector_id=finished.connector_id or provenance.connector_id,
            requested_by=requested.requested_by,
            covered_message_authors=tuple(sorted(set(provenance.covered_message_authors))),
            requested_at=request.at,
            started_at=_time(finished.started_at),
            finished_at=_time(finished.finished_at),
            server_version=versions.server_version,
        ),
    )


def human_facts(
    output: HumanOutput,
    path: Sequence[ThreadEntry],
    *,
    project_id: str,
    label_list: LabelListContent | None,
    entity_root: str | None = None,
) -> ExtractionFacts:
    request = output.request.payload
    author = output.entry.author
    if not isinstance(request, HumanStepRequestedPayload) or not isinstance(author, UserAuthor):
        raise DmwError(
            ErrorCode.THREAD_LOG_INVALID, "A human input names no step request or no person."
        )
    content = _content(output.annotations, label_list, entity_root=entity_root)
    return ExtractionFacts(
        project_id=project_id,
        thread_id=output.entry.thread_id,
        output_entry=output.entry.number,
        recorded_at=output.entry.at,
        document=content.document,
        documents=output.annotations.documents,
        label_list=content.label_list,
        annotations=content.annotations,
        labels=content.labels,
        instance_data=content.instance_data,
        generation=HumanGeneration(
            kind="human_review",
            step_request_entry=output.request.number,
            step_key=request.step_key,
            step=request.step,
            reviewer=author.user_id,
            reviewed_output=reviewed_output_of(output, path),
        ),
    )


def _agent_output(
    by_number: dict[int, ThreadEntry], entry: ThreadEntry, finished: TurnFinishedPayload
) -> AgentOutput | None:
    if finished.outcome is not TurnOutcome.COMPLETED or finished.output_entry is None:
        return None
    if _goes_to_content(by_number.get(finished.request_entry)):
        return None  # content annotations go to a change set of project content (Q-43)
    output = by_number.get(finished.output_entry)
    if output is None or not isinstance(output.payload, StepOutputPayload):
        return None
    annotations = output.payload.output
    if not isinstance(annotations, AnnotationSet | InstanceDataSet):
        return None
    return AgentOutput(
        finished=entry,
        output=output,
        annotations=annotations,
        turn_id=TurnId.parse(finished.turn_id),
    )


@dataclass(frozen=True, slots=True)
class _Content:
    """What the output itself contributes to the facts, whichever kind it is."""

    document: str
    label_list: str | None
    annotations: tuple[RecordedAnnotation, ...]
    labels: tuple[LabelFacts, ...]
    instance_data: InstanceDataFacts | None


def reviewed_output_of(output: HumanOutput, path: Sequence[ThreadEntry]) -> str | None:
    """The exact result a review step showed, including a carried revision."""
    request = output.request.payload
    if not isinstance(request, HumanStepRequestedPayload):
        return None
    reviewed_slot = request.response.get("input")
    reviewed_number = next(
        (item.from_entry for item in request.inputs if item.slot == reviewed_slot), None
    )
    reviewed = next((entry for entry in path if entry.number == reviewed_number), None)
    if reviewed is not None and isinstance(reviewed.payload, ForkOriginPayload):
        base = reviewed.payload.correction_base
        if base is not None:
            return base.result_ref
    return f"{reviewed.thread_id}#{reviewed.number}" if reviewed is not None else None


def _content(
    data: AnnotationSet | InstanceDataSet,
    label_list: LabelListContent | None,
    *,
    entity_root: str | None,
) -> _Content:
    """The fields of the facts that depend on what kind of output it is."""
    if isinstance(data, InstanceDataSet):
        return _Content(
            document=data.document,
            label_list=None,
            annotations=(),
            labels=(),
            instance_data=InstanceDataFacts(
                model=data.model,
                entity_root=entity_root,
                statements=tuple(
                    RecordedStatement(
                        triples=statement.triples,
                        evidence=tuple(
                            RecordedEvidence(
                                segment=span.segment,
                                start=span.start,
                                end=span.end,
                                quote=span.quote,
                            )
                            for span in statement.evidence
                        ),
                        note=statement.note,
                    )
                    for statement in data.statements
                ),
            ),
        )
    if label_list is None:
        message = "an annotation set needs its label list"
        raise DmwError(ErrorCode.THREAD_LOG_INVALID, message)
    return _Content(
        document=data.document,
        label_list=data.label_list,
        annotations=_annotations(data),
        labels=_labels(data, label_list),
        instance_data=None,
    )


def _annotations(annotations: AnnotationSet) -> tuple[RecordedAnnotation, ...]:
    return tuple(
        RecordedAnnotation(
            segment=annotation.segment,
            start=annotation.start,
            end=annotation.end,
            quote=annotation.quote,
            label=annotation.label,
            note=annotation.note,
        )
        for annotation in annotations.annotations
    )


def _labels(annotations: AnnotationSet, label_list: LabelListContent) -> tuple[LabelFacts, ...]:
    used = {annotation.label for annotation in annotations.annotations}
    return tuple(
        LabelFacts(key=label.key, ontology_terms=label.ontology_terms)
        for label in sorted(label_list.labels, key=lambda label: label.key)
        if label.key in used
    )


def _time(text: str | None) -> datetime | None:
    return datetime.fromisoformat(text) if text is not None else None
