"""Owner review commands over one queue, draft store and accepted projection."""

from __future__ import annotations

from .queue import QueueSchedule

from datamodel_workflow.core.errors import InvalidRequest, IntegrityViolation

from ..generation.context import AnnotationDraft, PreparedRun
from datamodel_workflow.core.content_hash import json_sha256
from ..extraction.prepared import PreparedExtractionRun
from ..generation.modelling import PreparedModellingRun
from ..generation.stages.annotate import validate_annotation
from .acceptance import AcceptanceService
from datamodel_workflow.threads.models import (
    AcceptCommand,
    Draft,
    HumanAnnotationEdit,
    ThreadCreate,
)
from datamodel_workflow.core.scopes import ThreadScope
from .prepared import (
    PreparedWork,
    make_attempt,
    prepared_documents,
)
from .config import WorkerPolicy
from .queue import ThreadQueue
from .records import AttemptItem, ThreadRecord, may_reselect_after_connection_failure
from .item_outputs import AnnotationOutput
from .repository import MongoDocument, ThreadConflict, ThreadRepository


class ThreadService:
    def __init__(
        self,
        repository: ThreadRepository,
        acceptance: AcceptanceService,
        *,
        policy: WorkerPolicy,
    ) -> None:
        self.repository, self.acceptance, self.policy = repository, acceptance, policy
        self.queue = ThreadQueue(repository)

    async def start(
        self,
        request: ThreadCreate,
        prepared: PreparedRun,
        *,
        schedule: bool = True,
    ) -> ThreadRecord:
        if request.documents != (prepared.document,) or request.task != "annotation":
            raise InvalidRequest(
                "annotation input must match the thread's exact document",
                code="thread.annotation.source_mismatch",
            )
        thread = await self.repository.create(request)
        if thread.work:
            existing = await self.repository.prepared_for(thread)
            if existing.model_dump(mode="json") != prepared.model_dump(mode="json"):
                raise ThreadConflict(
                    "thread ID reused with different prepared input", thread
                )
            return thread
        return await self.run_prepared(
            request.thread_id, request, prepared, thread.revision, schedule=schedule
        )

    async def run_prepared(
        self,
        thread_id: str,
        scope: ThreadScope,
        prepared: PreparedWork,
        expected_revision: int,
        *,
        schedule: bool = True,
    ) -> ThreadRecord:
        thread = await self.repository.get(thread_id, scope)
        if thread.current_draft:
            raise ThreadConflict(
                "resolve the current draft before a new attempt", thread
            )
        if thread.work and not may_reselect_after_connection_failure(thread):
            raise ThreadConflict("this thread already has a prepared attempt", thread)
        if any(doc not in thread.documents for doc in prepared_documents(prepared)):
            raise ThreadConflict(
                "prepared input does not match this annotation thread", thread
            )
        if thread.work:
            await self._prior_attempt(thread)
        messages = await self.repository.items_for(thread_id, scope, limit=1000)
        if len(messages) == 1000 and await self.repository.items_for(
            thread_id, scope, after_sequence=messages[-1].sequence, limit=1
        ):
            raise ThreadConflict("thread exceeds the first-run item limit", thread)
        intent_ids = tuple(
            item.item_id for item in messages if item.type == "user_message"
        )
        return await self._enqueue_prepared(
            thread,
            scope,
            prepared,
            expected_revision,
            intent_ids,
            schedule=schedule,
        )

    async def retry(
        self,
        thread_id: str,
        scope: ThreadScope,
        prepared: PreparedWork,
        expected_revision: int,
        *,
        schedule: bool = True,
    ) -> ThreadRecord:
        thread = await self.repository.get(thread_id, scope)
        if thread.pending_stage_review is not None:
            raise ThreadConflict(
                "decide the pending stage review before retrying", thread
            )
        if not thread.work:
            raise ThreadConflict("thread has no prepared attempt to retry", thread)
        pinned = await self.repository.prepared_for(thread)
        if prepared.model_dump(mode="json") != pinned.model_dump(mode="json"):
            raise ThreadConflict("retry must use the frozen prepared run", thread)
        previous = await self._prior_attempt(thread)
        return await self._enqueue_prepared(
            thread,
            scope,
            prepared,
            expected_revision,
            previous.body.intent_item_ids,
            schedule=schedule,
        )

    async def _prior_attempt(self, thread: ThreadRecord) -> AttemptItem:
        previous = await self.repository.item_for(thread, thread.require_attempt_id())
        if previous is None or previous.type != "attempt":
            raise IntegrityViolation("frozen attempt audit is missing")
        return previous

    async def _enqueue_prepared(
        self,
        thread: ThreadRecord,
        scope: ThreadScope,
        prepared: PreparedWork,
        expected_revision: int,
        intent_ids: tuple[str, ...],
        *,
        schedule: bool,
    ) -> ThreadRecord:
        thread_id = thread.thread_id
        task = (
            "datamodel"
            if isinstance(prepared, PreparedModellingRun)
            else "extraction"
            if isinstance(prepared, PreparedExtractionRun)
            else "annotation"
        )
        if thread.task != task:
            raise ThreadConflict(
                "prepared input does not match this thread task", thread
            )
        if thread.status not in {"queued", "failed", "needs_input", "needs_review"}:
            raise ThreadConflict("this thread cannot start another attempt", thread)
        if thread.status == "queued" and thread.work:
            raise ThreadConflict("this thread already has a queued attempt", thread)
        attempt = make_attempt(prepared, intent_ids)
        await self.queue.enqueue(
            thread_id,
            scope,
            attempt,
            prepared,
            expected_revision,
            schedule=QueueSchedule(policy=self.policy, ready=schedule),
        )
        return await self.repository.get(thread_id, scope)

    async def edit(
        self,
        thread_id: str,
        scope: ThreadScope,
        *,
        draft: AnnotationDraft,
        expected_revision: int,
    ) -> ThreadRecord:
        thread = await self.repository.get(thread_id, scope)
        if (
            thread.status not in {"needs_review", "needs_input"}
            or not thread.current_draft
        ):
            raise ThreadConflict("thread has no editable draft", thread)
        prepared = await self.repository.prepared_for(thread)
        if not isinstance(prepared, PreparedRun):
            raise ThreadConflict("this draft cannot be edited as an annotation", thread)
        parent = await self.repository.item_for(thread, thread.current_draft.item_id)
        if (
            parent is None
            or parent.type != "draft"
            or parent.body.attempt_id != thread.require_attempt_id()
            or parent.body.revision != thread.current_draft.revision
        ):
            raise IntegrityViolation("annotation edit has no matching parent draft")
        checked, report = validate_annotation(
            draft,
            header_text=prepared.header.text,
            subentry_texts=tuple(section.text for section in prepared.subentries),
            allowed_labels=prepared.allowed_labels,
        )
        content = {
            "draft": checked.model_dump(mode="json"),
            "report": report.model_dump(mode="json"),
            "section_spans": [
                [section.start, section.end]
                for section in (prepared.header, *prepared.subentries)
            ],
        }
        await self.repository.add_draft(
            thread_id,
            scope,
            Draft(
                attempt_id=thread.require_attempt_id(),
                revision=thread.current_draft.revision + 1,
                content=content,
                human_annotation_edit=HumanAnnotationEdit(
                    parent_draft_item_id=thread.current_draft.item_id,
                    parent_draft_revision=thread.current_draft.revision,
                    parent_output_sha256=json_sha256(
                        parent.body.content.model_dump(mode="json", exclude_unset=True)
                    ),
                    editor_id=scope.owner_id,
                    evidence_documents=(prepared.document,),
                ),
            ),
            expected_revision,
            review_status="needs_review" if report.valid else "needs_input",
        )
        return await self.repository.get(thread_id, scope)

    async def accept(self, command: AcceptCommand) -> MongoDocument:
        # Idempotence and stale checks live solely in AcceptanceService.
        await self.repository.recover_item(command.thread_id, command)
        return await self.acceptance.accept(command)

    async def change_status(
        self,
        thread_id: str,
        scope: ThreadScope,
        *,
        action: str,
        expected_revision: int,
    ) -> ThreadRecord:
        if action not in {"cancel", "reject"}:
            raise InvalidRequest(
                "unsupported thread action", code="thread.action.unsupported"
            )
        thread = await self.repository.get(thread_id, scope)
        if thread.continuation_pending is not None:
            raise ThreadConflict(
                "finish this thread's carry-forward before changing status", thread
            )
        await self.repository.transition(
            thread_id,
            scope,
            "cancelled" if action == "cancel" else "discarded",
            expected_revision,
            reason=f"owner_{action}",
        )
        return await self.repository.get(thread_id, scope)

    async def copy(
        self,
        thread_id: str,
        scope: ThreadScope,
        *,
        new_thread_id: str,
        branch: str,
    ) -> ThreadRecord:
        source = await self.repository.get(thread_id, scope)
        current = source.current_draft
        if not current or source.work is None:
            raise ThreadConflict("thread has no draft to copy", source)
        original = await self.repository.item_for(source, current.item_id)
        if original is None or original.type != "draft":
            raise ThreadConflict("draft audit is incomplete; recover it first", source)
        if (
            original.body.revision != current.revision
            or original.body.attempt_id != source.require_attempt_id()
        ):
            raise IntegrityViolation("annotation copy has no matching source draft")
        prepared = await self.repository.prepared_for(source)
        if not isinstance(prepared, PreparedRun):
            raise ThreadConflict("this draft cannot be copied as an annotation", source)
        copied = await self.start(
            ThreadCreate(
                **scope.model_dump(),
                thread_id=new_thread_id,
                task="annotation",
                branch=branch,
                documents=(prepared.document,),
                initial_message=f"Review copy of thread {thread_id}",
            ),
            prepared,
            schedule=False,
        )
        if copied.current_draft:
            return copied
        # The attempt is never runnable, including a crash before the draft reservation.
        copied_content = original.body.content
        if not isinstance(copied_content, AnnotationOutput):
            raise IntegrityViolation(
                "annotation copy source has another workflow output"
            )
        reviewable = copied_content.report.valid
        await self.repository.add_draft(
            new_thread_id,
            scope,
            Draft(
                attempt_id=copied.require_attempt_id(),
                revision=1,
                content={
                    **copied_content.model_dump(mode="json", exclude_unset=True),
                    "copied_from": thread_id,
                },
            ),
            copied.revision,
            review_status="needs_review" if reviewable else "needs_input",
        )
        return await self.repository.get(new_thread_id, scope)
