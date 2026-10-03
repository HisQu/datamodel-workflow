"""Recipe threads, immutable audit bodies and the single durable run queue."""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Coroutine
from datetime import UTC, datetime
from typing import Annotated, Any, Literal, Protocol

from pydantic import Field

from datamodel_workflow.core.artifacts import ArtifactRef
from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.text_references import DocumentRef

from datamodel_workflow.pipeline.models import Checkpoint, PreparedRun, RunResult
from datamodel_workflow.projects.permissions import Permission
from datamodel_workflow.steps.models import HumanInput
from datamodel_workflow.pipeline.runner import RunPorts, run


class PreparationBlobs(Protocol):
    async def put_blob(self, content: bytes) -> str: ...
    async def get_blob(self, sha256: str) -> bytes | None: ...


class PreparedBody(FrozenModel):
    type: Literal["prepared"] = "prepared"
    run_id: str
    payload_sha256: str
    input_sha256: str
    closure_sha256: str


class CheckpointBody(FrozenModel):
    type: Literal["checkpoint"] = "checkpoint"
    run_id: str
    ordinal: int
    item_id: str
    payload_sha256: str


class HumanBody(FrozenModel):
    type: Literal["human"] = "human"
    run_id: str
    input: HumanInput


class HumanInputsBody(FrozenModel):
    type: Literal["human_inputs"] = "human_inputs"
    run_id: str
    inputs: tuple[HumanInput, ...]


class ContinuationContext(FrozenModel):
    """Frozen instructions and explicitly bound results; history stays untouched."""

    intent: str
    input_references: dict[str, ArtifactRef] = Field(default_factory=dict)


class ContinuedBody(FrozenModel):
    type: Literal["continued"] = "continued"
    source_thread_id: str
    source_revision: int
    new_thread_id: str | None = None
    operation_id: str | None = None
    compact: bool = False
    context: ContinuationContext | None = None


class SentToDesignBody(FrozenModel):
    """An exact result goes back to design; the source thread stays unchanged."""

    type: Literal["sent_to_design"] = "sent_to_design"
    source_thread_id: str
    source_revision: int
    new_thread_id: str
    recipe_id: str
    result: ArtifactRef
    reason: str = Field(min_length=1, max_length=16000)


class MessageBody(FrozenModel):
    type: Literal["message"] = "message"
    message_id: str
    text: str


class DocumentsBody(FrozenModel):
    type: Literal["documents"] = "documents"
    documents: tuple[DocumentRef, ...]


class CreatedBody(FrozenModel):
    type: Literal["created"] = "created"
    recipe_id: str
    branch: str
    documents: tuple[DocumentRef, ...]
    intent: str


class StatusBody(FrozenModel):
    type: Literal["status"] = "status"
    status: str
    reason: str | None = None


Body = Annotated[
    PreparedBody
    | CheckpointBody
    | HumanBody
    | HumanInputsBody
    | ContinuedBody
    | SentToDesignBody
    | StatusBody
    | MessageBody
    | DocumentsBody
    | CreatedBody,
    Field(discriminator="type"),
]


class PipelineItem(FrozenModel):
    sequence: int = Field(ge=1)
    created_at: str
    actor_id: str
    body: Body


class RecipeThread(ThreadScope):
    thread_id: str
    branch: str
    recipe_id: str
    revision: int = Field(ge=1)
    status: Literal[
        "queued",
        "running",
        "paused",
        "complete",
        "invalid",
        "failed",
        "cancelled",
        "draft",
    ]
    prepared: PreparedBody | None = None
    documents: tuple[DocumentRef, ...] = ()
    created_at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
    document_ids: tuple[str, ...] = ()
    intent: str = ""
    items: tuple[PipelineItem, ...]
    batch_id: str | None = None
    claim_token: str | None = None
    pending_step_id: str | None = None


def new_thread(
    scope: ThreadScope,
    thread_id: str,
    body: CreatedBody,
    document_ids: tuple[str, ...],
    created_at: str,
) -> RecipeThread:
    """Create a draft from its recorded creation event and explicit timestamp."""
    return RecipeThread(
        **scope.model_dump(),
        thread_id=thread_id,
        branch=body.branch,
        recipe_id=body.recipe_id,
        revision=1,
        status="draft",
        documents=body.documents,
        document_ids=document_ids,
        intent=body.intent,
        created_at=created_at,
        updated_at=created_at,
        items=(
            PipelineItem(
                sequence=1, created_at=created_at, actor_id=scope.owner_id, body=body
            ),
        ),
    )


def linked_thread(
    parent: RecipeThread,
    body: ContinuedBody | SentToDesignBody,
    recipe_id: str,
    intent: str,
    created_at: str,
) -> RecipeThread:
    """Create a linked draft inheriting the parent's exact scope and sources."""
    assert body.new_thread_id is not None
    return RecipeThread(
        project_id=parent.project_id,
        owner_id=parent.owner_id,
        thread_id=body.new_thread_id,
        branch=parent.branch,
        recipe_id=recipe_id,
        revision=1,
        status="draft",
        documents=parent.documents,
        document_ids=parent.document_ids,
        intent=intent,
        created_at=created_at,
        updated_at=created_at,
        items=(
            PipelineItem(
                sequence=1, created_at=created_at, actor_id=parent.owner_id, body=body
            ),
        ),
    )


def continuation_context(
    thread: RecipeThread, prepared: PreparedRun | None, *, compact: bool
) -> ContinuationContext:
    """Carry selected inputs and latest human instructions, never approval state."""
    references = {}
    corrections = {}
    for item in thread.items:
        body = item.body
        if isinstance(body, ContinuedBody) and body.context is not None:
            references.update(body.context.input_references)
        inputs = (
            (body.input,)
            if isinstance(body, HumanBody)
            else body.inputs
            if isinstance(body, HumanInputsBody)
            else ()
        )
        for supplied in inputs:
            corrections[supplied.step_id] = supplied
    if prepared is not None:
        references.update(
            {alias: result.reference for alias, result in prepared.bound_inputs.items()}
        )
    intent = thread.intent
    if compact:
        notes = [
            f"{supplied.step_id} ({supplied.payload.get('decision', 'input')}): {supplied.reason}"
            for supplied in corrections.values()
            if supplied.reason.strip()
        ]
        intent = "\n\n".join(
            dict.fromkeys(
                part.strip()
                for part in (*thread.intent.split("\n\n"), *notes)
                if part.strip()
            )
        )
    return ContinuationContext(intent=intent, input_references=references)


class PipelineConflict(InvalidRequest):
    def __init__(self, message: str = "Thread revision changed") -> None:
        super().__init__(message, code="thread.revision_conflict")


class PipelineStore(Protocol):
    @property
    def blobs(self) -> PreparationBlobs: ...

    async def create(self, thread: RecipeThread) -> RecipeThread: ...
    async def list(
        self, scope: ThreadScope, *, limit: int = 100
    ) -> tuple[RecipeThread, ...]: ...
    async def save_prepared(
        self, thread: RecipeThread, prepared: PreparedRun
    ) -> RecipeThread: ...
    async def get(self, thread_id: str, scope: ThreadScope) -> RecipeThread: ...
    async def enqueue(
        self,
        prepared: PreparedRun,
        *,
        branch: str,
        batch_id: str | None = None,
        session: Any = None,
    ) -> RecipeThread: ...
    async def prepared_for(self, thread: RecipeThread) -> PreparedRun: ...
    async def append(
        self,
        thread: RecipeThread,
        body: Body,
        *,
        actor_id: str,
        changes: dict[str, Any] | None = None,
    ) -> RecipeThread: ...
    async def claim(self) -> RecipeThread | None: ...
    async def checkpoints(self, thread: RecipeThread) -> tuple[Checkpoint, ...]: ...
    async def recover_interrupted(self) -> None: ...
    async def continue_thread(
        self,
        thread: RecipeThread,
        body: ContinuedBody | SentToDesignBody,
        child: RecipeThread | None,
    ) -> RecipeThread: ...


PortsFactory = Callable[
    [PreparedRun, RecipeThread, Callable[[Checkpoint], Awaitable[None]]],
    Awaitable[RunPorts],
]


class RunNeedsInput(RuntimeError):
    """The owner must choose again (for example another connection); nothing ran."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class PipelineWorker:
    def __init__(self, store: PipelineStore, ports: PortsFactory) -> None:
        self.store, self.ports = store, ports

    async def execute(self, claimed: RecipeThread) -> RunResult:
        current = claimed
        prepared = await self.store.prepared_for(current)
        resume = await self.store.checkpoints(current)

        async def checkpoint(value: Checkpoint) -> None:
            nonlocal current
            address = await self.store.blobs.put_blob(value.model_dump_json().encode())
            current = await self.store.append(
                current,
                CheckpointBody(
                    run_id=value.run_id,
                    ordinal=value.ordinal,
                    item_id=f"{value.run_id}:{value.step_id}",
                    payload_sha256=address,
                ),
                actor_id=value.actor_id,
            )

        async def needs_input(error: RunNeedsInput) -> RunResult:
            await self.store.append(
                current,
                StatusBody(status="draft", reason=error.reason),
                actor_id="dmw",
                changes={"status": "draft", "claim_token": None},
            )
            return RunResult(
                run_id=prepared.run_id,
                status="invalid",
                checkpoints=await self.store.checkpoints(current),
            )

        try:
            ports = await self.ports(prepared, current, checkpoint)
        except RunNeedsInput as error:
            return await needs_input(error)
        human = {}
        for item in current.items:
            if isinstance(item.body, HumanBody) and item.body.run_id == prepared.run_id:
                human[item.body.input.step_id] = item.body.input
            elif (
                isinstance(item.body, HumanInputsBody)
                and item.body.run_id == prepared.run_id
            ):
                human.update({value.step_id: value for value in item.body.inputs})
        try:
            outcome = await run(prepared, ports, resume=resume, human_inputs=human)
        except RunNeedsInput as error:
            return await needs_input(error)
        finally:
            if ports.execution.service is not None:
                await ports.execution.service.__aexit__(None, None, None)
        await self.store.append(
            current,
            StatusBody(status=outcome.status),
            actor_id="dmw",
            changes={
                "status": outcome.status,
                "pending_step_id": outcome.pending_step_id,
                "claim_token": None,
            },
        )
        return outcome

    async def claim_work(self) -> Coroutine[Any, Any, None] | None:
        claimed = await self.store.claim()
        if claimed is None:
            return None

        async def execute() -> None:
            try:
                await self.execute(claimed)
            except Exception as error:
                current = await self.store.get(claimed.thread_id, claimed)
                if (
                    current.claim_token == claimed.claim_token
                    and current.status == "running"
                ):
                    await self.store.append(
                        current,
                        StatusBody(status="failed", reason=type(error).__name__),
                        actor_id="dmw",
                        changes={"status": "failed", "claim_token": None},
                    )

        return execute()


class PipelineService:
    def __init__(
        self,
        store: PipelineStore,
        *,
        authorize: Callable[[str, Permission], Awaitable[None]] | None = None,
    ) -> None:
        self.store, self.authorize = store, authorize

    async def _require(self, owner_id: str, permission: Permission) -> None:
        if self.authorize is not None:
            await self.authorize(owner_id, permission)

    async def create(
        self,
        thread_id: str,
        scope: ThreadScope,
        *,
        branch: str,
        recipe_id: str,
        document_ids: tuple[str, ...],
        intent: str,
    ) -> RecipeThread:
        await self._require(scope.owner_id, Permission.WORKFLOW_RUN)
        thread = new_thread(
            scope,
            thread_id,
            CreatedBody(
                recipe_id=recipe_id, branch=branch, documents=(), intent=intent
            ),
            document_ids,
            datetime.now(UTC).isoformat(),
        )
        return await self.store.create(thread)

    async def submit(
        self,
        thread_id: str,
        scope: ThreadScope,
        expected_revision: int,
        prepared: PreparedRun,
    ) -> RecipeThread:
        await self._require(scope.owner_id, Permission.WORKFLOW_RUN)
        thread = await self.store.get(thread_id, scope)
        if thread.revision != expected_revision:
            raise PipelineConflict()
        if thread.status in {"queued", "running", "paused"}:
            raise InvalidRequest("Run is already active", code="thread.run_active")
        if prepared.scope != scope or prepared.recipe.id != thread.recipe_id:
            raise InvalidRequest(
                "Prepared run differs from thread", code="thread.prepared_identity"
            )
        return await self.store.save_prepared(thread, prepared)

    async def human(
        self,
        thread_id: str,
        scope: ThreadScope,
        expected_revision: int,
        supplied: HumanInput,
    ) -> RecipeThread:
        thread = await self.store.get(thread_id, scope)
        if thread.revision != expected_revision:
            raise PipelineConflict()
        if (
            thread.status != "paused"
            or thread.pending_step_id != supplied.step_id
            or supplied.actor_id != scope.owner_id
        ):
            raise InvalidRequest(
                "Input must answer the owner's pending step", code="thread.human_input"
            )
        if thread.prepared is None:
            raise IntegrityViolation("Paused thread has no preparation")
        return await self.store.append(
            thread,
            HumanBody(run_id=thread.prepared.run_id, input=supplied),
            actor_id=scope.owner_id,
            changes={"status": "queued", "pending_step_id": None},
        )

    async def add_message(
        self,
        thread_id: str,
        scope: ThreadScope,
        expected_revision: int,
        message_id: str,
        text: str,
    ) -> RecipeThread:
        await self._require(scope.owner_id, Permission.WORKFLOW_RUN)
        thread = await self.store.get(thread_id, scope)
        if thread.revision != expected_revision:
            raise PipelineConflict()
        if not text.strip():
            raise InvalidRequest("Message cannot be empty", code="thread.message_empty")
        if any(
            isinstance(item.body, MessageBody) and item.body.message_id == message_id
            for item in thread.items
        ):
            raise InvalidRequest(
                "Message ID already exists", code="thread.message_exists"
            )
        return await self.store.append(
            thread,
            MessageBody(message_id=message_id, text=text),
            actor_id=scope.owner_id,
            changes={"intent": "\n\n".join((thread.intent, text)).strip()},
        )

    async def continue_run(
        self,
        thread_id: str,
        scope: ThreadScope,
        expected_revision: int,
        *,
        new_thread_id: str | None = None,
        operation_id: str | None = None,
        compact: bool = False,
    ) -> RecipeThread:
        await self._require(scope.owner_id, Permission.WORKFLOW_RUN)
        thread = await self.store.get(thread_id, scope)
        if thread.revision != expected_revision:
            raise PipelineConflict()
        if thread.status in {"queued", "running"}:
            raise InvalidRequest(
                "Cannot continue active work", code="thread.continue_active"
            )
        prepared = (
            await self.store.prepared_for(thread)
            if thread.prepared is not None
            else None
        )
        context = continuation_context(thread, prepared, compact=compact)
        body = ContinuedBody(
            source_thread_id=thread_id,
            source_revision=thread.revision,
            new_thread_id=new_thread_id,
            operation_id=operation_id,
            compact=compact,
            context=context,
        )
        child = None
        if new_thread_id is not None:
            child = linked_thread(
                thread,
                body,
                thread.recipe_id,
                context.intent,
                datetime.now(UTC).isoformat(),
            )
        return await self.store.continue_thread(thread, body, child)

    async def send_to_design(
        self,
        thread_id: str,
        scope: ThreadScope,
        expected_revision: int,
        *,
        result: ArtifactRef,
        reason: str,
        new_thread_id: str,
        recipe_id: str,
    ) -> RecipeThread:
        """Open a linked design thread for one exact result and the owner's reason."""
        await self._require(scope.owner_id, Permission.WORKFLOW_RUN)
        thread = await self.store.get(thread_id, scope)
        if thread.revision != expected_revision:
            raise PipelineConflict()
        if thread.status in {"queued", "running"}:
            raise InvalidRequest(
                "Cannot send active work to design", code="thread.continue_active"
            )
        if result.origin is None or result.origin.thread_id != thread_id:
            raise InvalidRequest(
                "Send back a result recorded in this thread",
                code="thread.design_result",
            )
        body = SentToDesignBody(
            source_thread_id=thread_id,
            source_revision=thread.revision,
            new_thread_id=new_thread_id,
            recipe_id=recipe_id,
            result=result,
            reason=reason.strip(),
        )
        child = linked_thread(
            thread, body, recipe_id, body.reason, datetime.now(UTC).isoformat()
        )
        return await self.store.continue_thread(thread, body, child)

    async def retry(
        self, thread_id: str, scope: ThreadScope, expected_revision: int
    ) -> RecipeThread:
        await self._require(scope.owner_id, Permission.WORKFLOW_RUN)
        thread = await self.store.get(thread_id, scope)
        if thread.revision != expected_revision:
            raise PipelineConflict()
        if thread.status != "failed" or thread.prepared is None:
            raise InvalidRequest(
                "Only failed runs can be resumed by explicit retry",
                code="thread.retry_state",
            )
        return await self.store.append(
            thread,
            StatusBody(status="queued", reason="owner_requested_retry"),
            actor_id=scope.owner_id,
            changes={"status": "queued"},
        )

    async def cancel(
        self, thread_id: str, scope: ThreadScope, expected_revision: int, reason: str
    ) -> RecipeThread:
        await self._require(scope.owner_id, Permission.CORPUS_READ)
        thread = await self.store.get(thread_id, scope)
        if thread.revision != expected_revision:
            raise PipelineConflict()
        if not reason:
            raise InvalidRequest(
                "Cancellation needs a reason",
                code="thread.cancellation.reason_required",
            )
        return await self.store.append(
            thread,
            StatusBody(status="cancelled", reason=reason),
            actor_id=scope.owner_id,
            changes={"status": "cancelled", "claim_token": None},
        )
