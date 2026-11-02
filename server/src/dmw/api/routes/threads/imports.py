"""HTTP route of Thread import: a recorded Thread becomes a saved example run in a project.
No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from datetime import datetime
from http import HTTPStatus
from typing import Annotated

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from dmw.accounts import Action
from dmw.api.mcp.tools.registry import call_line
from dmw.api.routes.threads.bodies import ThreadBody, overview_body
from dmw.api.routes.threads.dependencies import THREAD_WRITE_RESPONSES, Caller
from dmw.kernel.ids import ChangeSetId, ProjectId
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.threads import RecordedThread, RecordingProvenance, ThreadImportRequest

imports_router = APIRouter(tags=["threads"])

ShortText = Annotated[str, StringConstraints(min_length=1, max_length=200)]
MAXIMUM_RETIRED = 100
"""Recordings one retirement names."""


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class RecordingProvenanceBody(_Body):
    recorded_at: datetime
    model: ShortText = Field(description="The agent and model that ran the recorded turns.")
    connector_version: ShortText


class ThreadImportBody(_Body):
    recording: RecordedThread
    provenance: RecordingProvenanceBody
    content_version: ShortText = Field(
        description="This project's model version that stands for the recording's model "
        "versions; its item versions are checked one by one."
    )
    corpus_version: ShortText | None = Field(
        description="The corpus version whose documents the recording's documents map to."
    )
    documents: dict[str, ShortText] = Field(
        description="Recorded document version → this project's version of the same key and text."
    )
    change_sets: dict[str, ShortText] = Field(
        description="Recorded change set → the change set in this project that replays it."
    )


@imports_router.post(
    "/projects/{project_id}/threads/imports",
    summary="Import a recorded Thread as a saved example run (again: the same Thread)",
    status_code=HTTPStatus.CREATED,
    responses=THREAD_WRITE_RESPONSES,
)
async def import_thread(project_id: str, body: ThreadImportBody, caller: Caller) -> ThreadBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.PROPOSE_CHANGE, project)
    # Its entries are written in the importer's name: only who runs the project may.
    await caller.require(Action.MANAGE_MEMBERS, project)
    loaded = await caller.threads.imports.import_recording(
        ThreadImportRequest(
            project_id=project,
            recording=body.recording,
            provenance=RecordingProvenance(
                recorded_at=body.provenance.recorded_at,
                model=body.provenance.model,
                connector_version=body.provenance.connector_version,
            ),
            content_version=CollectionVersionRef.parse(body.content_version),
            corpus_version=(
                CollectionVersionRef.parse(body.corpus_version)
                if body.corpus_version is not None
                else None
            ),
            documents={recorded: VersionRef.parse(own) for recorded, own in body.documents.items()},
            change_sets={
                recorded: ChangeSetId.parse(own) for recorded, own in body.change_sets.items()
            },
            actor=caller.principal.user_id,
            call_line=call_line,
        )
    )
    return await overview_body(caller, loaded.thread.thread_id)


class ImportRetirementBody(_Body):
    recordings: list[RecordingProvenanceBody] = Field(
        max_length=MAXIMUM_RETIRED,
        description="The recordings a seed retired, by the provenance their import recorded.",
    )


class RetirementCountsBody(_Body):
    forks: int
    added_entries: int
    memories: int
    pins: int
    references: int
    discussions: int
    knowledge_data: int


class ImportRetirementResultBody(_Body):
    retired: int = Field(description="Runs imported from these recordings that were removed.")
    kept: int = Field(description="Runs people or agents built on: kept, with all they hold.")
    built_on: RetirementCountsBody = Field(description="What was added on top of the kept Runs.")


@imports_router.post(
    "/projects/{project_id}/threads/imports/retirements",
    summary="Remove the Runs imported from recordings a seed retired, unless built on",
    responses=THREAD_WRITE_RESPONSES,
)
async def retire_imports(
    project_id: str, body: ImportRetirementBody, caller: Caller
) -> ImportRetirementResultBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.PROPOSE_CHANGE, project)
    # As for an import: only who runs the project may.
    await caller.require(Action.MANAGE_MEMBERS, project)
    report = await caller.threads.import_retirements.retire(
        project,
        [
            RecordingProvenance(
                recorded_at=recording.recorded_at,
                model=recording.model,
                connector_version=recording.connector_version,
            )
            for recording in body.recordings
        ],
        actor=caller.principal.user_id,
    )
    built_on = report.built_on
    return ImportRetirementResultBody(
        retired=report.retired,
        kept=report.kept,
        built_on=RetirementCountsBody(
            forks=built_on.forks,
            added_entries=built_on.added_entries,
            memories=built_on.memories,
            pins=built_on.pins,
            references=built_on.references,
            discussions=built_on.discussions,
            knowledge_data=built_on.knowledge_data,
        ),
    )
