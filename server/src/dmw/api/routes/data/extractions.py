"""Extraction results: list, read with provenance per statement, open the step that
decides one, record a Thread output again, and query a project's knowledge data
(knowledge-data.md K-1, K-2, K-6). A result is accepted or rejected only in its acceptance
step, a Thread step (ADR-0026 slice 3a, Q8: no route decides beside it).

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from typing import Annotated, Final

from fastapi import APIRouter, Query

from dmw.accounts import Action
from dmw.api.routes.data.bodies import (
    AcceptanceStepBody,
    AcceptedResultBody,
    AcceptedResultListBody,
    DataBody,
    DocumentResultBody,
    DocumentResultListBody,
    ExtractionBody,
    ExtractionListBody,
    ExtractionSummaryBody,
    LineageBody,
    PendingProposalBody,
    SolutionTableBody,
    SparqlRequestBody,
    TermUseBody,
    TermUseListBody,
)
from dmw.api.routes.data.dependencies import (
    DATA_READ_RESPONSES,
    DATA_WRITE_RESPONSES,
    Caller,
    DataCaller,
)
from dmw.data import CurationState, ExtractionRecord, HumanGeneration, ResultKey
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId, ProjectId, ThreadId
from dmw.kernel.rdf import Iri
from dmw.kernel.refs import VersionRef

extractions_router = APIRouter(tags=["knowledge data"])
RUNS_AT_ONCE: Final = 100
"""The most Runs one listing names: a reading round's Runs door ticks them one by one."""


@extractions_router.get(
    "/projects/{project_id}/knowledge-data/extractions",
    summary="The project's extraction results, newest first",
    responses=DATA_READ_RESPONSES,
)
async def list_extractions(
    project_id: str,
    caller: Caller,
    state: Annotated[CurationState | None, Query(description="Only results in this state.")] = None,
    *,
    decidable: Annotated[
        bool,
        Query(
            description="Only the results the caller may start a run deciding now, as "
            '"Accept the knowledge data" picks one (A8): undecided, asked of no '
            "acceptance step yet, and curated by the caller."
        ),
    ] = False,
    runs: Annotated[
        list[str] | None,
        Query(
            description="Only the results these Runs recorded, oldest first: the Runs a reading "
            f"round is opened from. At most {RUNS_AT_ONCE}."
        ),
    ] = None,
) -> ExtractionListBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    extractions = caller.knowledge.extractions
    if runs is not None:
        if len(runs) > RUNS_AT_ONCE:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                f"Name at most {RUNS_AT_ONCE} Runs at once.",
                details={"field": "runs"},
            )
        records = await extractions.of_runs(project, [ThreadId.parse(run) for run in runs])
    elif decidable:
        acceptance = caller.threads.knowledge.acceptance_threads
        actor = caller.principal.user_id
        records = await extractions.decidable_of_project(
            project, startable=lambda record: acceptance.startable(record, actor)
        )
    else:
        records = await extractions.list_of_project(project, state=state)
    iris = caller.knowledge.iris
    return ExtractionListBody(items=[ExtractionSummaryBody.of(record, iris) for record in records])


@extractions_router.get(
    "/projects/{project_id}/knowledge-data/documents/{document_id}/extractions",
    summary="What was recorded on any version of one document: annotations and instance "
    "data, in every state, newest first",
    responses=DATA_READ_RESPONSES,
)
async def list_document_extractions(
    project_id: str, document_id: str, caller: Caller
) -> DocumentResultListBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    records = await caller.knowledge.extractions.of_document(project, ItemId.parse(document_id))
    iris = caller.knowledge.iris
    runs = {record.facts.key.thread_id for record in records}
    titles = await caller.threads.reads.titles(runs, reader=caller.principal.user_id)
    return DocumentResultListBody(
        items=[
            DocumentResultBody.of_document(record, iris, titles.get(record.facts.key.thread_id))
            for record in records
        ]
    )


@extractions_router.get(
    "/projects/{project_id}/knowledge-data/document-versions/{document}/accepted-statements",
    summary="What is accepted on one exact document version: each accepted instance-data "
    "result with the statements said on it (F94)",
    responses=DATA_READ_RESPONSES,
)
async def list_accepted_statements(
    project_id: str, document: str, caller: Caller
) -> AcceptedResultListBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    version = VersionRef.parse(document)
    heads = await caller.knowledge.accepted_data.accepted_on_document(project, version)
    iris = caller.knowledge.iris
    return AcceptedResultListBody(
        items=[AcceptedResultBody.of_document(head, iris, version) for head in heads]
    )


@extractions_router.get(
    "/projects/{project_id}/knowledge-data/term-uses",
    summary="The instance-data results that use a term: individuals of a class, statements "
    "with a property, in every state, newest first",
    responses=DATA_READ_RESPONSES,
)
async def list_term_uses(
    project_id: str,
    caller: Caller,
    iri: Annotated[str, Query(description="The term's IRI.")],
) -> TermUseListBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    uses = await caller.knowledge.extractions.uses_of_term(project, Iri(iri))
    iris = caller.knowledge.iris
    return TermUseListBody(items=[TermUseBody.of_use(use, iris) for use in uses])


@extractions_router.get(
    "/knowledge-data/extractions/{thread_id}/{entry}",
    summary="One extraction result: its statements, each with its exact source, and every "
    "recorded fact of its provenance",
    responses=DATA_READ_RESPONSES,
)
async def read_extraction(
    thread_id: str, entry: int, caller: Caller, revision: int = 0
) -> ExtractionBody:
    record = await caller.extraction(_source(thread_id, entry, revision), Action.READ_PROJECT)
    return await _body(record, caller)


@extractions_router.post(
    "/knowledge-data/extractions/{thread_id}/{entry}/review",
    summary="The step that decides the result: its acceptance step, started now for a "
    "curator if none was asked for it (ADR-0026 slice 3a)",
    responses={
        **DATA_WRITE_RESPONSES,
        403: {"description": "`permission_denied`: the caller does not curate this scope."},
    },
)
async def open_review(
    thread_id: str, entry: int, caller: Caller, revision: int = 0
) -> AcceptanceStepBody:
    """A result is accepted or rejected only by answering this step, in its Thread."""
    source = _source(thread_id, entry, revision)
    await caller.extraction(source, Action.READ_PROJECT)
    step = await caller.threads.knowledge.acceptance_threads.ensure(
        source, caller.principal.user_id
    )
    return AcceptanceStepBody(thread_id=str(step.thread_id), step_key=step.step_key)


@extractions_router.post(
    "/threads/{thread_id}/entries/{entry}/knowledge-data",
    summary="Record a Thread output as knowledge data again, if recording it failed",
    responses=DATA_WRITE_RESPONSES,
)
async def record_thread_output(thread_id: str, entry: int, caller: Caller) -> ExtractionBody:
    thread = await caller.run(ThreadId.parse(thread_id))
    await caller.require(Action.PROPOSE_CHANGE, thread.project_id)
    facts = await caller.threads.knowledge.handoff.require_facts_at(thread.thread_id, entry)
    recorded = await caller.knowledge.extractions.record(facts)
    return await _body(recorded.record, caller)


class UnrecordedOutputBody(DataBody):
    problem_entry: int
    """The problem entry that says the recording failed."""
    output_entry: int
    """The entry to name in `POST /threads/{t}/entries/{n}/knowledge-data`."""


class UnrecordedOutputListBody(DataBody):
    items: list[UnrecordedOutputBody]


@extractions_router.get(
    "/threads/{thread_id}/knowledge-data/unrecorded",
    summary="The Run's outputs whose recording as knowledge data failed and that are still "
    "unrecorded",
    responses=DATA_READ_RESPONSES,
)
async def list_unrecorded_outputs(thread_id: str, caller: Caller) -> UnrecordedOutputListBody:
    thread = await caller.run(ThreadId.parse(thread_id))
    found = await caller.threads.knowledge.handoff.unrecorded(thread.thread_id)
    return UnrecordedOutputListBody(
        items=[
            UnrecordedOutputBody(problem_entry=item.problem_entry, output_entry=item.output_entry)
            for item in found
        ]
    )


@extractions_router.post(
    "/projects/{project_id}/knowledge-data/sparql",
    summary="A read-only SPARQL query over the project's knowledge data and its provenance",
    responses=DATA_WRITE_RESPONSES,
)
async def query_knowledge_data(
    project_id: str, body: SparqlRequestBody, caller: Caller
) -> SolutionTableBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    return SolutionTableBody.of(await caller.knowledge.queries.select(project, body.query))


def _source(thread_id: str, entry: int, revision: int = 0) -> ResultKey:
    return ResultKey(ThreadId.parse(thread_id), entry, revision)


async def _body(record: ExtractionRecord, caller: DataCaller) -> ExtractionBody:
    records = await caller.knowledge.extractions.lineage(record.facts.key)
    head = await caller.knowledge.extractions.lineage_head(record.facts.key)
    body = ExtractionBody.of(record, caller.knowledge.iris, can_decide=await caller.curates(record))
    return body.model_copy(
        update={
            "superseded": [
                str(other.facts.key)
                for other in records
                if other.state is CurationState.SUPERSEDED
                and other.decisions
                and other.decisions[-1].superseded_by == str(record.facts.key)
            ],
            "lineage": LineageBody(
                accepted_head=str(head.facts.key) if head else None,
                pending=[
                    PendingProposalBody(
                        source=str(other.facts.key),
                        by=(
                            other.facts.generation.reviewer
                            if isinstance(other.facts.generation, HumanGeneration)
                            else (
                                other.facts.generation.curator
                                if other.facts.generation.kind == "carried_forward"
                                else other.facts.generation.host
                            )
                        ),
                        recorded_at=other.facts.recorded_at,
                        newer=other.facts.recorded_at > record.facts.recorded_at,
                    )
                    for other in records
                    if other.state is CurationState.PROPOSED and other.facts.key != record.facts.key
                ],
            ),
        }
    )
