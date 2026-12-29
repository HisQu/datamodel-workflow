"""Curators answer a Thread's `decide_results` step, "Accept the knowledge data" (ADR-0026
slice 3a, D2, D3; PRV-022).

The step decides one extraction result: the result the step before it reviewed, or the
result whose key a run started for it was given. Module A says who curates the result
(`ResultCuration`: its label list's curators for annotations, the project's knowledge-data
curators for instance data); module D records the decision under the answer's key, so an
answer repeated after a stop decides once; this records the answer in the Thread after D
did. The first step asked for a result claims it in D, so no fork or second Thread decides
it again. The answer settles the step: accept or reject, with a reason to reject.

An assembled vita (E4) is decided as one: the step reads its `dmw-abox-batch/1` manifest,
claims every part's result, and decides them all with the one answer. It accepts only a
complete assembly whose parts are still current at the decision: each part its unit's final
output now, made from current earlier parts. A result whose own reviews were skipped or
deferred, as a batch's review at the end does, is reviewed here; one still waiting for its
review is refused (`require_reviewed`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, final

from pydantic import ValidationError

from dmw.content.public.process import AboxBatchContent, ArtifactContent, ValueKind
from dmw.data import (
    AgentGeneration,
    BulkDecisionRefusal,
    CurationDecisionKind,
    ResultKey,
    replay_refusal,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ThreadId
from dmw.kernel.refs import ThreadEntryRef
from dmw.threads.domain.answering import DECIDE_RESULTS_RESPONSE
from dmw.threads.domain.entries import EntryKind, HumanInputPayload, HumanStepRequestedPayload
from dmw.threads.domain.lifecycles import StepProgressState
from dmw.threads.domain.turn_entries import AnnotationSet, InstanceDataSet, ToolValueOutput

if TYPE_CHECKING:
    from dmw.data import AcceptanceSubject, BulkMark, ExtractionRecord
    from dmw.kernel.ids import UserId
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.events import ThreadEntryAppended
    from dmw.threads.ports import ResultCuration, ResultDecisions
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.tool_turns.batch_steps import BatchSteps
    from dmw.threads.services.turns.runner_parts import LoadedThread

DECISIONS: Final = {
    kind.value: kind for kind in (CurationDecisionKind.ACCEPT, CurationDecisionKind.REJECT)
}
"""What a curator answers: accept, or reject with a reason."""


def decided_assembly(request: HumanStepRequestedPayload) -> AboxBatchContent | None:
    """The assembled vita a `decide_results` request decides, if it reads one (E4)."""
    reviewed = request.reviewed_input()
    value = reviewed.value if reviewed is not None else None
    if not isinstance(value, ToolValueOutput) or value.value_kind is not ValueKind.ITEM:
        return None
    item = value.value
    try:
        artifact = ArtifactContent.model_validate(
            item.get("content") if isinstance(item, dict) else None
        )
        if artifact.schema_name != "dmw-abox-batch/1":
            raise DmwError(
                ErrorCode.OUTPUT_INVALID, "An acceptance step decides an item only as a vita."
            )
        return AboxBatchContent.model_validate(artifact.content)
    except ValidationError as error:
        raise DmwError(ErrorCode.OUTPUT_INVALID, "The assembled vita is invalid.") from error


def assembly_parts(manifest: AboxBatchContent) -> tuple[ResultKey, ...]:
    """Each part's result: its unit's final output entry."""
    parts: list[ResultKey] = []
    for reference in manifest.part_outputs:
        ref = ThreadEntryRef.parse(reference)
        parts.append(ResultKey(ref.thread_id, ref.entry_number, 0))
    return tuple(parts)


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
    __slots__ = ("_context", "_curation", "_knowledge", "_steps")

    def __init__(
        self,
        context: ServiceContext,
        knowledge: ResultDecisions,
        curation: ResultCuration | None,
    ) -> None:
        self._context = context
        self._knowledge = knowledge
        self._curation = curation
        self._steps: BatchSteps | None = None

    def connect_batches(self, steps: BatchSteps) -> None:
        """Connected once the batch runs are built: they say which vita parts are current."""
        self._steps = steps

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
            assembly = decided_assembly(payload)
            loaded = await self._context.runner.load(event.thread_id)
            sources = (
                assembly_parts(assembly)
                if assembly is not None
                else ((await self.admitted(loaded, payload))[0],)
            )
            for source in sources:
                if assembly is not None:
                    await self._admitted_part(loaded, source)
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
        bulk: BulkMark | None = None,
    ) -> None:
        """Decide the step's result as `actor`, who must curate it, in this Thread only.
        `bulk`: as one of several results decided together (#100): its checks must pass,
        rejecting too, and module D decides it only while it may go with others. A retry
        finishes the decision as module D wrote it, whatever it sends."""
        thread = loaded.thread
        kind = DECISIONS.get(choice or "")
        if kind is None:
            raise DmwError(
                ErrorCode.OUTPUT_INVALID,
                "Accept the result, or reject it with a reason.",
                details={"field": "choice"},
            )
        assembly = decided_assembly(request)
        if bulk is not None and (
            assembly is not None or request.response.get("kind") != DECIDE_RESULTS_RESPONSE
        ):
            raise DmwError(
                ErrorCode.OUTPUT_INVALID,
                "Only one result's acceptance step is decided together with others.",
                details={"field": "bulk"},
            )
        if assembly is not None:
            await self._decide_assembly(
                loaded,
                request,
                assembly,
                kind=kind,
                comment=comment,
                actor=actor,
                answer_key=answer_key,
            )
            return
        source, record = await self.admitted(loaded, request)
        await self.require_reviewed(record)
        subject = await self._knowledge.claim_acceptance(
            source, thread_id=thread.thread_id, step_key=request.step_key
        )
        _require_this_step(subject, thread.thread_id, request.step_key)
        if not await self.curates(actor, record):
            raise DmwError(
                ErrorCode.PERMISSION_DENIED,
                "Only a curator of the result's curation scope accepts or rejects it.",
                details={"extraction": str(source)},
            )
        decision_key = f"{thread.thread_id}:{answer_key}"
        text = (comment or "").strip()
        if kind is CurationDecisionKind.ACCEPT or bulk is not None:
            await self._knowledge.require_checks_pass([source], answer_key=decision_key)
        await self._knowledge.decide(
            source, kind=kind, comment=text, curator=actor, answer_key=decision_key, bulk=bulk
        )

    async def _decide_assembly(  # noqa: PLR0913 - keyword-only facts of one answer
        self,
        loaded: LoadedThread,
        request: HumanStepRequestedPayload,
        assembly: AboxBatchContent,
        *,
        kind: CurationDecisionKind,
        comment: str | None,
        actor: UserId,
        answer_key: str,
    ) -> None:
        """Decide every part of an assembled vita with one answer (E4). Accepting needs a
        complete assembly whose parts are current now; rejecting decides the parts there."""
        thread = loaded.thread
        sources = assembly_parts(assembly)
        # Accepting first asks for a complete, current assembly: one whose parts all went
        # stale lists none, and the person is told to assemble it again.
        if kind is CurationDecisionKind.ACCEPT:
            await self._require_current(loaded, assembly)
        if not sources:
            raise DmwError(ErrorCode.OUTPUT_INVALID, "The assembled vita has no part to decide.")
        records = [await self._admitted_part(loaded, source) for source in sources]
        for record in records:
            await self.require_reviewed(record)
        for source in sources:
            subject = await self._knowledge.claim_acceptance(
                source, thread_id=thread.thread_id, step_key=request.step_key
            )
            _require_this_step(subject, thread.thread_id, request.step_key)
        for source, record in zip(sources, records, strict=True):
            if not await self.curates(actor, record):
                raise DmwError(
                    ErrorCode.PERMISSION_DENIED,
                    "Only a curator of the result's curation scope accepts or rejects it.",
                    details={"extraction": str(source)},
                )
        decision_key = f"{thread.thread_id}:{answer_key}"
        if kind is CurationDecisionKind.ACCEPT:
            # Every part in one call: a contradiction across parts shows only in their union.
            await self._knowledge.require_checks_pass(sources, answer_key=decision_key)
            # A part revised while the checks ran makes the assembly stale: ask again.
            await self._require_current(loaded, assembly)
        for source in sources:
            await self._knowledge.decide(
                source,
                kind=kind,
                comment=(comment or "").strip(),
                curator=actor,
                answer_key=decision_key,
            )

    async def _require_current(self, loaded: LoadedThread, assembly: AboxBatchContent) -> None:
        """A complete assembly whose parts are still current: none was changed since, and
        none was made from an earlier part that changed (E4). Checked at the decision."""
        if not assembly.complete:
            raise DmwError(
                ErrorCode.ILLEGAL_STATE_TRANSITION,
                "This vita is assembled from only some of its parts, so it cannot be accepted "
                "as complete. Assemble it again once every part is there.",
                details={
                    "missing_units": ", ".join(assembly.missing_units),
                    "stale_units": ", ".join(assembly.stale_units),
                },
            )
        named = dict(zip(assembly.required_units, assembly.part_outputs, strict=True))
        unit_threads = {
            ThreadEntryRef.parse(reference).thread_id for reference in named.values()
        } - {loaded.thread.thread_id}
        if not unit_threads:
            return
        if self._steps is None:
            raise DmwError(ErrorCode.TOOL_RUNTIME_UNAVAILABLE, "Batch runs are not connected.")
        run = await self._steps.run_units(
            loaded.thread.thread_id, assembly.plan_digest, unit_threads
        )
        stale = run.stale(named)
        if stale:
            raise DmwError(
                ErrorCode.ILLEGAL_STATE_TRANSITION,
                "A part of this vita changed after it was assembled, or was made from a part "
                "that changed. Assemble it again and review the new assembly.",
                details={
                    "stale_units": ", ".join(u for u in assembly.required_units if u in stale)
                },
            )

    async def _admitted_part(self, loaded: LoadedThread, source: ResultKey) -> ExtractionRecord:
        record = await self._knowledge.view(source)
        if record.facts.project_id != str(loaded.thread.project_id):
            raise DmwError(
                ErrorCode.OUTPUT_INVALID,
                "The result belongs to another project than the Thread.",
                details={"extraction": str(source)},
            )
        return record

    async def admitted(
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
        """Refuse an agent's output that waits for its review (`waits_for_its_review`)."""
        if await self.waits_for_its_review(record):
            raise DmwError(
                ErrorCode.ILLEGAL_STATE_TRANSITION,
                "This output waits for its review in its Thread; the reviewed result is "
                "accepted there.",
                details={"extraction": str(record.facts.key), "thread_id": record.facts.thread_id},
            )

    async def waits_for_its_review(self, record: ExtractionRecord) -> bool:
        """Whether a review step of the agent's output's own Workflow still reviews it: that
        review decides what is proposed, and the reviewed result is accepted after it, in
        its Thread (ADR-0026 D2 and the gap it names at :52). Every review of its chain
        counts, a review of a review included. Once each was skipped or deferred ("review
        at the end"), the acceptance step reviews it: a vita's
        part its batch left to the vita review (E4), and any result whose review a batch
        deferred (ADR-0047, D3).
        Every acceptance step, a run started by hand included, decides through
        this."""
        generation = record.facts.generation
        if not isinstance(generation, AgentGeneration) or generation.step_key is None:
            return False
        source = ThreadId.parse(record.facts.thread_id)
        if await self._context.storage.threads.find(source) is None:
            return True  # its Run is gone, and with it the review that decides it
        loaded = await self._context.runner.load(source)
        reviews = (
            loaded.outline.reviews_of(generation.step_key) if loaded.outline is not None else ()
        )
        progress = loaded.view.step_progress
        return not all(
            (found := progress.get(step.key)) is not None
            and found.state is StepProgressState.SKIPPED
            for step in reviews
        )

    async def require_given_by(
        self, answer: ThreadEntry, answers_entry: int, answer_key: str, bulk: BulkMark | None
    ) -> None:
        """Refuse an answer recorded already as one of `bulk`'s unless it answers this request
        of a single result's step and module D's decision for it carries that mark: a result
        decided on its own, or by another decision together, was not decided by this one
        (#100, Sol r1 S1, r2). No `bulk`: nothing to ask."""
        if bulk is None:
            return
        thread_id = ThreadId.parse(answer.thread_id)
        loaded = await self._context.runner.load(thread_id)
        request = next((e for e in loaded.path if e.number == answers_entry), None)
        if (
            not isinstance(answer.payload, HumanInputPayload)
            or answer.payload.answers_entry != answers_entry
            or request is None
            or not isinstance(request.payload, HumanStepRequestedPayload)
            or decided_assembly(request.payload) is not None
        ):
            raise DmwError(ErrorCode.OUTPUT_INVALID, "This answer decides no single result here.")
        _, record = await self.admitted(loaded, request.payload)
        recorded = record.decision_of_answer(f"{thread_id}:{answer_key}")
        if recorded is None or replay_refusal(recorded, bulk) is not None:
            raise DmwError(
                ErrorCode.ILLEGAL_STATE_TRANSITION,
                "This result was decided apart from this decision.",
                details={"refusal": BulkDecisionRefusal.RESULT_DECIDED.value},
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
