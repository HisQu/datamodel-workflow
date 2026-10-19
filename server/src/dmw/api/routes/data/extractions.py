"""Extraction results: list, read with provenance per statement, accept or reject, record
a Thread output again, and query a project's knowledge data (knowledge-data.md K-1, K-2,
K-6).

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from typing import Annotated

from fastapi import APIRouter, Query

from dmw.accounts import Action
from dmw.api.routes.data.bodies import (
    CurationRequestBody,
    ExtractionBody,
    ExtractionListBody,
    ExtractionSummaryBody,
    SolutionTableBody,
    SparqlRequestBody,
)
from dmw.api.routes.data.dependencies import (
    DATA_READ_RESPONSES,
    DATA_WRITE_RESPONSES,
    Caller,
    DataCaller,
)
from dmw.data import CurationState, ExtractionRecord
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, ThreadId
from dmw.kernel.refs import ThreadEntryRef

extractions_router = APIRouter(tags=["knowledge data"])


@extractions_router.get(
    "/projects/{project_id}/knowledge-data/extractions",
    summary="The project's extraction results, newest first",
    responses=DATA_READ_RESPONSES,
)
async def list_extractions(
    project_id: str,
    caller: Caller,
    state: Annotated[CurationState | None, Query(description="Only results in this state.")] = None,
) -> ExtractionListBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    records = await caller.knowledge.extractions.list_of_project(project, state=state)
    iris = caller.knowledge.iris
    return ExtractionListBody(items=[ExtractionSummaryBody.of(record, iris) for record in records])


@extractions_router.get(
    "/knowledge-data/extractions/{thread_id}/{entry}",
    summary="One extraction result: its statements, each with its exact source, and every "
    "recorded fact of its provenance",
    responses=DATA_READ_RESPONSES,
)
async def read_extraction(thread_id: str, entry: int, caller: Caller) -> ExtractionBody:
    record = await caller.extraction(_source(thread_id, entry), Action.READ_PROJECT)
    return await _body(record, caller)


@extractions_router.post(
    "/knowledge-data/extractions/{thread_id}/{entry}/decisions",
    summary="Accept the result into the knowledge data, or reject it with a reason",
    responses={
        **DATA_WRITE_RESPONSES,
        403: {"description": "`permission_denied`: the caller curates not the label list."},
    },
)
async def decide_on_extraction(
    thread_id: str, entry: int, body: CurationRequestBody, caller: Caller
) -> ExtractionBody:
    source = _source(thread_id, entry)
    record = await caller.extraction(source, Action.READ_PROJECT)
    if not await caller.curates(record):
        raise DmwError(
            ErrorCode.PERMISSION_DENIED,
            "Only a curator of the result's label list accepts or rejects it.",
            details={"action": Action.REVIEW_CHANGE.value, "resource_kind": "item"},
        )
    decided = await caller.knowledge.extractions.decide(
        source, kind=body.kind, comment=body.comment, curator=caller.principal.user_id
    )
    return await _body(decided, caller)


@extractions_router.post(
    "/threads/{thread_id}/entries/{entry}/knowledge-data",
    summary="Record a Thread output as knowledge data again, if recording it failed",
    responses=DATA_WRITE_RESPONSES,
)
async def record_thread_output(thread_id: str, entry: int, caller: Caller) -> ExtractionBody:
    thread = await caller.threads.reads.record(ThreadId.parse(thread_id))
    if not await caller.may(Action.READ_PROJECT, thread.project_id):
        raise DmwError(
            ErrorCode.RESOURCE_NOT_FOUND,
            "No Thread has this ID.",
            details={"resource_kind": "thread", "thread_id": thread_id},
        )
    await caller.require(Action.PROPOSE_CHANGE, thread.project_id)
    facts = await caller.threads.knowledge_handoff.require_facts_at(thread.thread_id, entry)
    recorded = await caller.knowledge.extractions.record(facts)
    return await _body(recorded.record, caller)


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


def _source(thread_id: str, entry: int) -> ThreadEntryRef:
    return ThreadEntryRef(thread_id=ThreadId.parse(thread_id), entry_number=entry)


async def _body(record: ExtractionRecord, caller: DataCaller) -> ExtractionBody:
    return ExtractionBody.of(record, caller.knowledge.iris, can_decide=await caller.curates(record))
