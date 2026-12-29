"""The acceptance step of a result no Workflow's own step decides (ADR-0026 slice 3a, D3;
PRV-022).

An extraction Workflow ends with "Accept the knowledge data", so its results are decided in
their own Thread. A result made otherwise (a run of an older Workflow version, a carried
revision, a recording through the API) gets a small Thread here, a run of the project's
"Accept the knowledge data" Workflow (its `purpose` is `accept_results`, its libraries'
included), given the result's key, started by the curator who opens its review. The result
is then decided there, and only there. A project whose content has no such Workflow cannot
open one; its results wait.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.content.public.process import WorkflowPurpose
from dmw.data import CurationState
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, ThreadId
from dmw.threads.domain.settings import ThreadBindings
from dmw.threads.knowledge_recording.bulk_acceptances import BulkStepRefusal

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.data import ExtractionRecord, ResultReference
    from dmw.kernel.ids import UserId
    from dmw.threads.knowledge_recording.service import KnowledgeDataIntake
    from dmw.threads.services.thread_actions.result_acceptances import ResultAcceptances
    from dmw.threads.services.thread_actions.thread_starts import ThreadStarts
    from dmw.threads.services.turns.runner_parts import LoadedThread

RESULT_INPUT: Final = "result"
"""The Workflow's input that takes the result's key."""


@dataclass(frozen=True, slots=True)
class AcceptanceStep:
    """Where a result is decided: its Thread and the step that decides it."""

    thread_id: ThreadId
    step_key: str


@final
class AcceptanceThreads:
    __slots__ = ("_acceptances", "_content", "_knowledge", "_starts")

    def __init__(
        self,
        *,
        content: ContentModule,
        knowledge: KnowledgeDataIntake,
        acceptances: ResultAcceptances,
        starts: ThreadStarts,
    ) -> None:
        self._content = content
        self._knowledge = knowledge
        self._acceptances = acceptances
        self._starts = starts

    async def ensure(self, source: ResultReference, actor: UserId) -> AcceptanceStep:
        """The step that decides the result: the one that claimed it, or a run started now
        by `actor`, who must curate the result. A decided result that no step claimed is
        history: nothing opens for it."""
        record = await self._knowledge.view(source)
        subject = record.acceptance_subject
        if subject is not None:
            return AcceptanceStep(ThreadId.parse(subject.thread_id), subject.step_key)
        refusal = await self._start_refusal(record, actor)
        if refusal is not None:
            raise refusal
        key = f"accept-result-{source}"
        # The start owner answers for this curator's earlier start of the review: complete, or
        # cut off and completed as it was meant (BA16-06). Only a missing one is started now,
        # at today's model and Workflow.
        loaded = await self._starts.resume(actor, key)
        if loaded is None:
            loaded = await self._start(source, ProjectId.parse(record.facts.project_id), actor, key)
        step_key = (
            next((step.key for step in loaded.outline.steps if step.kind == "human"), None)
            if loaded.outline is not None
            else None
        )
        if step_key is None:
            raise DmwError(
                ErrorCode.DEFINITION_INVALID,
                "The Workflow that accepts knowledge data has no person step.",
                details={"workflow": str(loaded.thread.workflow)},
            )
        claimed = await self._knowledge.claim_acceptance(
            source, thread_id=loaded.thread.thread_id, step_key=step_key
        )
        return AcceptanceStep(ThreadId.parse(claimed.thread_id), claimed.step_key)

    async def startable(self, record: ExtractionRecord, actor: UserId) -> bool:
        """Whether `actor` may start a run that decides the result now, as `ensure` would:
        what a result picker offers (A8). One a step claimed is decided there instead."""
        try:
            unclaimed = record.acceptance_subject is None
            return unclaimed and await self._start_refusal(record, actor) is None
        except DmwError as error:
            if error.details.get("resource_kind") == "thread":  # `thread_not_found`
                return False  # its Run is gone: the list goes on without it
            raise

    async def _start_refusal(self, record: ExtractionRecord, actor: UserId) -> DmwError | None:
        """Why no run deciding the unclaimed result may start for `actor`, or `None`. Only its
        curator learns that its own review comes first."""
        if record.state is not CurationState.PROPOSED:
            return DmwError(
                ErrorCode.ILLEGAL_STATE_TRANSITION,
                "This result was decided before acceptance became a Thread step.",
                details={"state": record.state.value, "extraction": str(record.facts.key)},
            )
        if not await self._acceptances.curates(actor, record):
            return DmwError(
                ErrorCode.PERMISSION_DENIED,
                "Only a curator of the result's curation scope opens its review.",
                details={"extraction": str(record.facts.key)},
            )
        if await self._acceptances.waits_for_its_review(record):
            return DmwError(
                ErrorCode.ILLEGAL_STATE_TRANSITION,
                "This result waits for its own review; it is accepted after it.",
                details={"reason": BulkStepRefusal.WAITS_FOR_ITS_REVIEW.value},
            )
        return None

    async def _start(
        self, source: ResultReference, project_id: ProjectId, actor: UserId, key: str
    ) -> LoadedThread:
        """A new run of the project's latest "Accept the knowledge data", given the result."""
        version = await self._content.project_content.latest_version(project_id)
        listing = await self._content.process_contracts.list_workflows(version, text_filter=None)
        workflow = next(
            (
                entry
                for entry in listing.workflows
                if entry.purpose is WorkflowPurpose.ACCEPT_RESULTS
            ),
            None,
        )
        if workflow is None:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "The project's processes have no Workflow that accepts knowledge data.",
                details={"resource_kind": "workflow", "purpose": WorkflowPurpose.ACCEPT_RESULTS},
            )
        return await self._starts.start(
            project_id=project_id,
            title=workflow.name,
            workflow=workflow.reference,
            bindings=ThreadBindings(
                content_version=str(version), corpus_version=None, subject=None
            ),
            settings=None,
            actor=actor,
            client_key=key,
            input_values={RESULT_INPUT: str(source)},
        )
