"""The Thread list record in `threads_threads` and the record read from it: what never changes
about a Thread, and the projection of its log (`thread_projection.py`). The repository that reads
and writes them is `threads.py`'s."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import TYPE_CHECKING

from pydantic import Field, JsonValue

from dmw.kernel.ids import ConnectorId, ProjectId, ThreadId, UserId
from dmw.kernel.persistence.stored_documents import StoredDocument
from dmw.kernel.refs import ThreadEntryRef
from dmw.threads.domain.lifecycles import ThreadState
from dmw.threads.domain.placements import thread_activity
from dmw.threads.persistence.thread_projection import (
    StoredStep,
    StoredWorkflowResult,
    record_status,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.kernel.persistence.documents import Document
    from dmw.threads.domain.placements import ThreadActivity
    from dmw.threads.domain.run_scope import RunScope
    from dmw.threads.domain.thread_status import FoldedStatus, FoldedStep


def run_scope_query(runs: RunScope, *, run_field: str) -> Document:
    """The documents of the Runs `runs` covers, their Run named by `run_field`: every one in
    its whole projects, and its own Runs elsewhere."""
    whole: Document = {"project_id": {"$in": [project.value for project in runs.whole_projects]}}
    if not runs.own_runs:
        return whole
    return {"$or": [whole, {run_field: {"$in": [run.value for run in runs.own_runs]}}]}


class StoredThread(StoredDocument):
    thread_id: uuid.UUID = Field(alias="_id")
    project_id: uuid.UUID
    title: str
    parent: str | None
    """The fork point `<thread id>#<number>`, or `None` for a started Thread."""
    parent_thread_id: uuid.UUID | None
    first_own_number: int
    created_at: datetime
    created_by: uuid.UUID
    creation_key: str | None
    """The client's idempotency key of the start or fork."""
    projected_through: int
    state: ThreadState
    host: uuid.UUID
    attached_connector: uuid.UUID | None
    workflow: str | None
    open_turn_id: uuid.UUID | None
    open_human_step_entry: int | None
    last_turn_failed: bool
    """The last finished turn failed, and no turn was requested since."""
    workflow_step_failed: bool
    last_entry_number: int
    """The newest entry's number on the path, whether or not projected yet."""
    last_entry_at: datetime
    subject: str | None = None
    latest_turn_requested_at: datetime | None = None
    latest_turn_finished_at: datetime | None = None
    latest_person_written_at: datetime | None = None
    """A person's message or answer: T3 Code's "user-authored message" (F44's list order)."""
    start_intent: dict[str, JsonValue] | None = None
    """A start's entry 1 (`thread_started`) as the start meant it, written with the record so
    a start cut off before its first entry is completed as it was meant (BA15D-01); `None`
    for a fork, or a record from before starts kept it."""
    edited_item: str | None = None
    """What an "Edit an item" Thread edits, as its start named it (ADR-0031 D2); `None` for
    any other Thread. Its list line is filed under that item."""
    revision: int = 0
    projection_version: int = 0
    """`thread_projection.PROJECTION_VERSION` when the status fields were written."""
    workflow_active: bool = False
    workflow_completed: bool = False
    open_turn_step_key: str | None = None
    open_run_steps: dict[str, str | None] = Field(default_factory=dict)
    """Each open tool run an agent asked for → the step of its agent turn (W2-6)."""
    open_human_step_key: str | None = None
    open_human_step_response_kind: str | None = None
    open_human_step_change_set: str | None = None
    current_step: StoredStep | None = None
    workflow_result: StoredWorkflowResult | None = None


@dataclass(frozen=True, slots=True)
class ThreadRecord:
    thread_id: ThreadId
    project_id: ProjectId
    title: str
    parent: ThreadEntryRef | None
    first_own_number: int
    created_at: datetime
    created_by: UserId
    projected_through: int
    state: ThreadState
    host: UserId
    attached_connector: ConnectorId | None
    workflow: str | None
    open_turn_id: uuid.UUID | None
    open_human_step_entry: int | None
    last_turn_failed: bool
    workflow_step_failed: bool
    last_entry_number: int
    last_entry_at: datetime
    subject: str | None = None
    latest_turn_requested_at: datetime | None = None
    latest_turn_finished_at: datetime | None = None
    latest_person_written_at: datetime | None = None
    edited_item: str | None = None
    revision: int = 0
    workflow_active: bool = False
    workflow_completed: bool = False
    open_turn_step_key: str | None = None
    open_run_steps: Mapping[str, str | None] = field(default_factory=dict)
    open_human_step_key: str | None = None
    open_human_step_response_kind: str | None = None
    open_human_step_change_set: str | None = None
    current_step: FoldedStep | None = None
    workflow_result: StoredWorkflowResult | None = None

    @property
    def folded(self) -> FoldedStatus:
        """The status its projection holds, through `projected_through`."""
        return record_status(self)

    def activity(self, *, turn_awaits_approval: bool) -> ThreadActivity:
        """What it does now, as its projection has it: settling and snoozing ask (F44)."""
        return thread_activity(
            state=self.state,
            turn_open=self.open_turn_id is not None,
            turn_awaits_approval=turn_awaits_approval,
            request_open=self.open_human_step_entry is not None,
        )

    @classmethod
    def of(cls, stored: StoredThread) -> ThreadRecord:
        return cls(
            thread_id=ThreadId(stored.thread_id),
            project_id=ProjectId(stored.project_id),
            title=stored.title,
            parent=ThreadEntryRef.parse(stored.parent) if stored.parent is not None else None,
            first_own_number=stored.first_own_number,
            created_at=stored.created_at,
            created_by=UserId(stored.created_by),
            projected_through=stored.projected_through,
            state=stored.state,
            host=UserId(stored.host),
            attached_connector=(
                ConnectorId(stored.attached_connector)
                if stored.attached_connector is not None
                else None
            ),
            workflow=stored.workflow,
            subject=stored.subject,
            open_turn_id=stored.open_turn_id,
            open_human_step_entry=stored.open_human_step_entry,
            last_turn_failed=stored.last_turn_failed,
            workflow_step_failed=stored.workflow_step_failed,
            last_entry_number=max(stored.last_entry_number, stored.projected_through),
            last_entry_at=stored.last_entry_at,
            latest_turn_requested_at=stored.latest_turn_requested_at,
            latest_turn_finished_at=stored.latest_turn_finished_at,
            latest_person_written_at=stored.latest_person_written_at,
            edited_item=stored.edited_item,
            revision=stored.revision,
            workflow_active=stored.workflow_active,
            workflow_completed=stored.workflow_completed,
            open_turn_step_key=stored.open_turn_step_key,
            open_run_steps=stored.open_run_steps,
            open_human_step_key=stored.open_human_step_key,
            open_human_step_response_kind=stored.open_human_step_response_kind,
            open_human_step_change_set=stored.open_human_step_change_set,
            current_step=stored.current_step.folded() if stored.current_step else None,
            workflow_result=stored.workflow_result,
        )

    @property
    def quiet_position(self) -> QuietPosition:
        """Where it stands in `quiet_page`'s order."""
        return QuietPosition(last_entry_at=self.last_entry_at, thread_id=self.thread_id)


@dataclass(frozen=True, slots=True, kw_only=True)
class QuietPosition:
    """A place in `quiet_page`'s order: oldest newest entry first, then by ID."""

    last_entry_at: datetime
    thread_id: ThreadId
