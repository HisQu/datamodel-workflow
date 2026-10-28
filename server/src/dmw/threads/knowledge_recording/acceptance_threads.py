"""The acceptance step of a result no Workflow's own step decides (ADR-0026 slice 3a, D3;
built provisionally, awaiting acceptance of the slice).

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
from dmw.data import AgentGeneration, CurationState
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, ThreadId
from dmw.threads.domain.settings import ThreadBindings

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.data import ExtractionRecord, ResultReference
    from dmw.kernel.ids import UserId
    from dmw.threads.knowledge_recording.service import KnowledgeDataIntake
    from dmw.threads.services.thread_actions.result_acceptances import ResultAcceptances
    from dmw.threads.services.thread_actions.thread_starts import ThreadStarts
    from dmw.threads.services.turns.runner import Runner

RESULT_INPUT: Final = "result"
"""The Workflow's input that takes the result's key."""


@dataclass(frozen=True, slots=True)
class AcceptanceStep:
    """Where a result is decided: its Thread and the step that decides it."""

    thread_id: ThreadId
    step_key: str


@final
class AcceptanceThreads:
    __slots__ = ("_acceptances", "_content", "_knowledge", "_runner", "_starts")

    def __init__(
        self,
        *,
        content: ContentModule,
        knowledge: KnowledgeDataIntake,
        acceptances: ResultAcceptances,
        starts: ThreadStarts,
        runner: Runner,
    ) -> None:
        self._content = content
        self._knowledge = knowledge
        self._acceptances = acceptances
        self._starts = starts
        self._runner = runner

    async def ensure(self, source: ResultReference, actor: UserId) -> AcceptanceStep:
        """The step that decides the result: the one that claimed it, or a run started now
        by `actor`, who must curate the result. A decided result that no step claimed is
        history: nothing opens for it."""
        record = await self._knowledge.view(source)
        subject = record.acceptance_subject
        if subject is not None:
            return AcceptanceStep(ThreadId.parse(subject.thread_id), subject.step_key)
        if record.state is not CurationState.PROPOSED:
            raise DmwError(
                ErrorCode.ILLEGAL_STATE_TRANSITION,
                "This result was decided before acceptance became a Thread step.",
                details={"state": record.state.value, "extraction": str(source)},
            )
        if await self._reviewed_in_its_thread(record):
            # Its participant review decides what is proposed; that reviewed result is
            # accepted after it, in its own Thread (ADR-0026 D2, :52).
            raise DmwError(
                ErrorCode.ILLEGAL_STATE_TRANSITION,
                "This output waits for its review in its Thread; the reviewed result is "
                "accepted there.",
                details={"extraction": str(source), "thread_id": record.facts.thread_id},
            )
        if not await self._acceptances.curates(actor, record):
            raise DmwError(
                ErrorCode.PERMISSION_DENIED,
                "Only a curator of the result's curation scope opens its review.",
                details={"extraction": str(source)},
            )
        project_id = ProjectId.parse(record.facts.project_id)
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
        loaded = await self._starts.start(
            project_id=project_id,
            title=workflow.name,
            workflow=workflow.reference,
            bindings=ThreadBindings(
                content_version=str(version), corpus_version=None, subject=None
            ),
            settings=None,
            actor=actor,
            client_key=f"accept-result-{source}",
            input_values={RESULT_INPUT: str(source)},
        )
        step_key = (
            next((step.key for step in loaded.outline.steps if step.kind == "human"), None)
            if loaded.outline is not None
            else None
        )
        if step_key is None:
            raise DmwError(
                ErrorCode.DEFINITION_INVALID,
                "The Workflow that accepts knowledge data has no person step.",
                details={"workflow": str(workflow.reference)},
            )
        claimed = await self._knowledge.claim_acceptance(
            source, thread_id=loaded.thread.thread_id, step_key=step_key
        )
        return AcceptanceStep(ThreadId.parse(claimed.thread_id), claimed.step_key)

    async def _reviewed_in_its_thread(self, record: ExtractionRecord) -> bool:
        """An agent's output that a review step of its own Workflow reviews."""
        generation = record.facts.generation
        if not isinstance(generation, AgentGeneration) or generation.step_key is None:
            return False
        loaded = await self._runner.load(ThreadId.parse(record.facts.thread_id))
        steps = loaded.outline.steps if loaded.outline is not None else ()
        return any(
            step.reviews is not None and step.reviews[0] == generation.step_key for step in steps
        )
