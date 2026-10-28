"""Curators answer a Thread's `decide_results` step, "Accept the knowledge data" (ADR-0026
slice 3a, D2, D3; built provisionally, awaiting acceptance of the slice).

The step decides one extraction result: the result the step before it reviewed, or the
result whose key a run started for it was given. Module A says who curates the result
(`ResultCuration`: its label list's curators for annotations, the project's knowledge-data
curators for instance data); module D records the decision under the answer's key, so an
answer repeated after a stop decides once; this records the answer in the Thread after D
did. The first step asked for a result claims it in D, so no fork or second Thread decides
it again. The answer settles the step: accept or reject, with a reason to reject.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, final

from dmw.data import AgentGeneration, CurationDecisionKind, ResultKey
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ThreadId
from dmw.threads.domain.entries import EntryKind, HumanStepRequestedPayload
from dmw.threads.domain.turn_entries import AnnotationSet, InstanceDataSet, ToolValueOutput
from dmw.threads.persistence.presentations_due import PresentationDue

if TYPE_CHECKING:
    from dmw.data import AcceptanceSubject, ExtractionRecord
    from dmw.kernel.ids import UserId
    from dmw.threads.events import ThreadEntryAppended
    from dmw.threads.ports import ResultCuration, ResultDecisions
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.turns.runner_parts import LoadedThread

DECIDE_RESULTS_RESPONSE: Final = "decide_results"
DECISIONS: Final = {
    kind.value: kind for kind in (CurationDecisionKind.ACCEPT, CurationDecisionKind.REJECT)
}
"""What a curator answers: accept, or reject with a reason."""


def decided_result(loaded: LoadedThread, request: HumanStepRequestedPayload) -> ResultKey:
    """The result a `decide_results` request decides: the reviewed output of the step before
    it, recorded at the entry that answered it, in the Thread that entry belongs to (a
    fork's path holds its parent's entries), or the key a run was given."""
    reviewed = request.reviewed_input()
    value = reviewed.value if reviewed is not None else None
    if reviewed is not None and isinstance(value, AnnotationSet | InstanceDataSet):
        entry = next((item for item in loaded.path if item.number == reviewed.from_entry), None)
        if entry is not None:
            return ResultKey(ThreadId.parse(entry.thread_id), entry.number, 0)
    elif reviewed is not None:
        text = value.value if isinstance(value, ToolValueOutput) else reviewed.text
        try:
            return ResultKey.parse(str(text).strip())
        except (DmwError, ValueError):
            pass
    raise DmwError(ErrorCode.OUTPUT_INVALID, "The acceptance step names no result to decide.")


@final
class ResultAcceptances:
    __slots__ = ("_context", "_curation", "_knowledge")

    def __init__(
        self,
        context: ServiceContext,
        knowledge: ResultDecisions,
        curation: ResultCuration | None,
    ) -> None:
        self._context = context
        self._knowledge = knowledge
        self._curation = curation

    async def on_entry_appended(self, event: ThreadEntryAppended) -> None:
        """An acceptance step asked for a result of its project claims it, unless another
        step did first; a result not recorded yet is claimed by its first answer instead,
        and another project's result by none."""
        stored = await self._context.storage.entries.find(event.thread_id, event.number)
        payload = stored.entry().payload if stored is not None else None
        if (
            stored is None
            or stored.entry().kind is not EntryKind.HUMAN_STEP_REQUESTED
            or not isinstance(payload, HumanStepRequestedPayload)
            or payload.response.get("kind") != DECIDE_RESULTS_RESPONSE
        ):
            return
        try:
            source, _ = await self._admitted(
                await self._context.runner.load(event.thread_id), payload
            )
            await self._knowledge.claim_acceptance(
                source, thread_id=event.thread_id, step_key=payload.step_key
            )
        except DmwError as error:
            if error.code not in {ErrorCode.OUTPUT_INVALID, ErrorCode.RESOURCE_NOT_FOUND}:
                raise

    async def decide(  # noqa: PLR0913 - keyword-only facts of one answer
        self,
        loaded: LoadedThread,
        request: HumanStepRequestedPayload,
        *,
        choice: str | None,
        comment: str | None,
        actor: UserId,
        answer_key: str,
    ) -> None:
        """Decide the step's result as `actor`, who must curate it, in this Thread only."""
        thread = loaded.thread
        kind = DECISIONS.get(choice or "")
        if kind is None:
            raise DmwError(
                ErrorCode.OUTPUT_INVALID,
                "Accept the result, or reject it with a reason.",
                details={"field": "choice"},
            )
        source, record = await self._admitted(loaded, request)
        await self.require_reviewed(record)
        subject = await self._knowledge.claim_acceptance(
            source, thread_id=thread.thread_id, step_key=request.step_key
        )
        _require_this_step(subject, thread.thread_id, request.step_key)
        if self._curation is None or not await self._curation.curates(actor, record):
            raise DmwError(
                ErrorCode.PERMISSION_DENIED,
                "Only a curator of the result's curation scope accepts or rejects it.",
                details={"extraction": str(source)},
            )
        await self._knowledge.decide(
            source,
            kind=kind,
            comment=(comment or "").strip(),
            curator=actor,
            answer_key=f"{thread.thread_id}:{answer_key}",
        )
        if kind is CurationDecisionKind.ACCEPT and record.facts.instance_data is not None:
            # The renders of its documents are due before the answer is appended, so no stop
            # between the two loses them; an answer repeated after a stop notes them again
            # (`DocumentPresentations` delivers them; BA15C-02).
            await self._context.storage.presentations_due.note(
                PresentationDue(result=str(source), curator=actor, due_at=self._context.now())
            )

    async def _admitted(
        self, loaded: LoadedThread, request: HumanStepRequestedPayload
    ) -> tuple[ResultKey, ExtractionRecord]:
        """The result the step may claim and decide: one of its Thread's project. Knowing
        another project's key gives no right to claim it, so a foreign result is refused
        before anything is claimed."""
        source = decided_result(loaded, request)
        record = await self._knowledge.view(source)
        if record.facts.project_id != str(loaded.thread.project_id):
            raise DmwError(
                ErrorCode.OUTPUT_INVALID,
                "The result belongs to another project than the Thread.",
                details={"extraction": str(source)},
            )
        return source, record

    async def require_reviewed(self, record: ExtractionRecord) -> None:
        """Refuse an agent's output that a review step of its own Workflow reviews: that
        review decides what is proposed, and the reviewed result is accepted after it, in
        its Thread (ADR-0026 D2 and the gap it names at :52). Every acceptance step, a run
        started by hand included, decides through this."""
        generation = record.facts.generation
        if not isinstance(generation, AgentGeneration) or generation.step_key is None:
            return
        loaded = await self._context.runner.load(ThreadId.parse(record.facts.thread_id))
        steps = loaded.outline.steps if loaded.outline is not None else ()
        if any(
            step.reviews is not None and step.reviews[0] == generation.step_key for step in steps
        ):
            raise DmwError(
                ErrorCode.ILLEGAL_STATE_TRANSITION,
                "This output waits for its review in its Thread; the reviewed result is "
                "accepted there.",
                details={"extraction": str(record.facts.key), "thread_id": record.facts.thread_id},
            )

    async def curates(self, actor: UserId, record: ExtractionRecord) -> bool:
        """Whether `actor` may decide the result: the one rule the step's answer uses."""
        return self._curation is not None and await self._curation.curates(actor, record)


def _require_this_step(subject: AcceptanceSubject, thread_id: ThreadId, step_key: str) -> None:
    if not subject.is_step(str(thread_id), step_key):
        raise DmwError(
            ErrorCode.ILLEGAL_STATE_TRANSITION,
            "This result is decided in another Thread; here it is read-only.",
            details={"review_thread_id": subject.thread_id, "step_key": subject.step_key},
        )
