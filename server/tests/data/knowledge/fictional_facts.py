"""Fictional extraction facts: a made-up register entry about a made-up cleric, annotated
by a fake agent turn and reviewed by a fictional participant. No real person or record."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Final

from dmw.data import (
    AgentGeneration,
    ExtractionFacts,
    HumanGeneration,
    LabelFacts,
    RecordedAgent,
    RecordedAnnotation,
    RecordedPlacement,
    RecordedRoute,
)
from dmw.kernel.ids import ConnectorId, ItemId, ProjectId, ThreadId, TurnId, UserId

PROJECT: Final = str(ProjectId.generate())
THREAD: Final = str(ThreadId.generate())
TURN: Final = str(TurnId.generate())
HOST: Final = str(UserId.generate())
REVIEWER: Final = str(UserId.generate())
CONNECTOR: Final = str(ConnectorId.generate())
DOCUMENT: Final = f"{ItemId.generate()}@{'1' * 40}"
LABEL_LIST: Final = f"{ItemId.generate()}@{'2' * 40}"
WORKFLOW: Final = f"{ItemId.generate()}@{'3' * 40}"
STEP: Final = f"{ItemId.generate()}@{'4' * 40}"
PROMPT: Final = f"{ItemId.generate()}@{'5' * 40}"
REVIEW_STEP: Final = f"{ItemId.generate()}@{'6' * 40}"
CONTENT_VERSION: Final = f"{ItemId.generate()}@{'7' * 40}"
CORPUS_VERSION: Final = f"{ItemId.generate()}@{'8' * 40}"
PERSON_TERM: Final = "https://example.invalid/fictional-ontology#Person"
AT: Final = datetime(2026, 10, 19, 9, 30, 15, 123456, tzinfo=UTC)

ANNOTATIONS: Final = (
    RecordedAnnotation(
        segment=f"{DOCUMENT}#entry.1",
        start=0,
        end=14,
        quote="Ada of Elsewhy",
        label="person",
        note="",
    ),
    RecordedAnnotation(
        segment=f"{DOCUMENT}#entry.1",
        start=26,
        end=36,
        quote="Fictitown",
        label="place",
        note='A "made-up" town\nin a made-up land.',
    ),
)
LABELS: Final = (
    LabelFacts(key="person", ontology_terms=(PERSON_TERM,)),
    LabelFacts(key="place", ontology_terms=()),
)


def agent_facts(*, output_entry: int = 7) -> ExtractionFacts:
    return ExtractionFacts(
        project_id=PROJECT,
        thread_id=THREAD,
        output_entry=output_entry,
        recorded_at=AT,
        document=DOCUMENT,
        label_list=LABEL_LIST,
        annotations=ANNOTATIONS,
        labels=LABELS,
        generation=AgentGeneration(
            kind="agent_turn",
            turn_id=TURN,
            request_entry=output_entry - 2,
            result_entry=output_entry + 1,
            step_key="annotate",
            workflow=WORKFLOW,
            step=STEP,
            prompt=PROMPT,
            content_version=CONTENT_VERSION,
            corpus_version=CORPUS_VERSION,
            subject=DOCUMENT,
            references_read=(DOCUMENT, LABEL_LIST, f"{DOCUMENT}#entry.1"),
            input_entries=(),
            input_digest="sha256-jcs:" + "a" * 64,
            route=RecordedRoute(kind="agent", name="fake-agent", requested_model=None),
            ran=RecordedAgent(name="fake-agent", version="1.0.0", model="fictional-model-1"),
            host=HOST,
            connector_id=CONNECTOR,
            requested_by=None,
            covered_message_authors=(HOST,),
            requested_at=AT,
            started_at=AT,
            finished_at=AT,
            server_version="0.1.0",
            placement=RecordedPlacement(workflow=WORKFLOW, key="annotate"),
        ),
    )


def human_facts(*, reviewed_entry: int = 7, output_entry: int = 11) -> ExtractionFacts:
    return ExtractionFacts(
        project_id=PROJECT,
        thread_id=THREAD,
        output_entry=output_entry,
        recorded_at=AT,
        document=DOCUMENT,
        label_list=LABEL_LIST,
        annotations=ANNOTATIONS[:1],
        labels=LABELS[:1],
        generation=HumanGeneration(
            kind="human_review",
            step_request_entry=output_entry - 1,
            step_key="review",
            step=REVIEW_STEP,
            reviewer=REVIEWER,
            reviewed_output=f"{THREAD}#{reviewed_entry}",
            placement=RecordedPlacement(workflow=WORKFLOW, key="review"),
        ),
    )
