"""Which waiting results a bulk decision may decide (#100, #180; built provisionally,
awaiting acceptance).

Johannes, 13 Nov 19:58, answered "Yes": bulk acceptance is an explicit decision of a curator
on results that are selected and checked; no automatic acceptance policy; an uncertain result
stays unresolved, never accepted or rejected in bulk. A bulk decision is the same answer given
to each result's own acceptance step, "Accept the knowledge data", marked with one `BulkMark`
(`BatchControls.decide_together`). This reads which of some Runs wait at such a step and, for
each result there, whether it may be decided with others or why it stays open: module D's rule
(`bulk_refusal`), then the step's own (its own review first, this step's claim, its curator),
then, when the curator checks the selection, its acceptance checks (`checks_refusal`). Each
answer asks the same rules again under its Run's lock, so a result that changed since it was
checked stays open.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, final, override

from dmw.content.public.process import CommentRule
from dmw.data import BulkDecisionRefusal, bulk_refusal, checks_refusal
from dmw.kernel.action_decisions import DecisionRefusal, RefusalConcern
from dmw.kernel.checks import CheckStatus
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads.domain.answering import DECIDE_RESULTS_RESPONSE
from dmw.threads.domain.entries import HumanStepRequestedPayload
from dmw.threads.services.thread_actions.result_acceptances import (
    decided_assembly,
    decided_result,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.data import ExtractionRecord, ResultKey
    from dmw.kernel.ids import ThreadId, UserId
    from dmw.threads.ports import ResultDecisions
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.thread_actions.result_acceptances import ResultAcceptances
    from dmw.threads.services.turns.runner_parts import LoadedThread


class BulkStepRefusal(DecisionRefusal):
    """Why a waiting acceptance step's result is left out of a bulk decision by its step."""

    NOT_ITS_CURATOR = "not_its_curator"
    """The person curates none of the result's curation scope."""
    WAITS_FOR_ITS_REVIEW = "waits_for_its_review"
    """Its own review decides first, in its Run."""
    DECIDED_IN_ANOTHER_STEP = "decided_in_another_step"
    """Another step claimed the result; this one shows it read-only."""

    @property
    @override
    def concern(self) -> RefusalConcern:
        match self:
            case BulkStepRefusal.NOT_ITS_CURATOR:
                return RefusalConcern.VIEWER
            case BulkStepRefusal.WAITS_FOR_ITS_REVIEW:
                return RefusalConcern.PREREQUISITE
            case BulkStepRefusal.DECIDED_IN_ANOTHER_STEP:
                return RefusalConcern.STATE


type BulkRefusal = BulkDecisionRefusal | BulkStepRefusal
"""Why a waiting result is left out of a bulk decision: module D's rule, or its step's."""


@dataclass(frozen=True, slots=True)
class WaitingAcceptance:
    """One result waiting at its acceptance step, and whether a bulk decision may decide it."""

    thread_id: ThreadId
    request_entry: int
    """The step's request, which the answer names."""
    result: ResultKey
    record: ExtractionRecord
    comment_required: bool
    """Its review asks for a comment with every decision (the common review part's rule)."""
    refusal: BulkRefusal | None
    """Why it stays open, to be decided on its own; `None`: it may be decided with others."""


@dataclass(frozen=True, slots=True)
class WaitingAcceptances:
    results: tuple[WaitingAcceptance, ...]
    waiting_elsewhere: int
    """Runs that wait for a person at another step, or decide a whole vita there."""


@final
class BulkAcceptances:
    __slots__ = ("_acceptances", "_context", "_knowledge")

    def __init__(
        self,
        context: ServiceContext,
        knowledge: ResultDecisions,
        acceptances: ResultAcceptances,
    ) -> None:
        self._context = context
        self._knowledge = knowledge
        self._acceptances = acceptances

    async def of_threads(
        self, thread_ids: Sequence[ThreadId], actor: UserId, *, checked: bool
    ) -> WaitingAcceptances:
        """Of these Runs, the results waiting at their acceptance steps, as `actor` may decide
        them together; the rest of the Runs are counted. `checked`: run the acceptance checks
        of each result no other rule leaves out, so only results that pass stay in."""
        results: list[WaitingAcceptance] = []
        elsewhere = 0
        for thread_id in dict.fromkeys(thread_ids):
            loaded = await self._context.runner.load(thread_id)
            waiting = await self._waiting(loaded, actor, checked=checked)
            if waiting is None:
                elsewhere += 1
            else:
                results.append(waiting)
        return WaitingAcceptances(results=tuple(results), waiting_elsewhere=elsewhere)

    async def _waiting(
        self, loaded: LoadedThread, actor: UserId, *, checked: bool
    ) -> WaitingAcceptance | None:
        """The result the Run's open acceptance step decides, if one waits for one result of
        its project (an assembled vita is decided in its own Run, as one)."""
        step = loaded.view.open_human_step
        if step is None or step.response_kind != DECIDE_RESULTS_RESPONSE:
            return None
        request = next((e for e in loaded.path if e.number == step.request_entry), None)
        payload = request.payload if request is not None else None
        if not isinstance(payload, HumanStepRequestedPayload):
            return None
        try:
            if decided_assembly(payload) is not None:
                return None
            source = decided_result(loaded, payload)
            record = await self._knowledge.view(source)
        except DmwError as error:
            if error.code in {ErrorCode.OUTPUT_INVALID, ErrorCode.RESOURCE_NOT_FOUND}:
                return None
            raise
        if record.facts.project_id != str(loaded.thread.project_id):
            return None
        return WaitingAcceptance(
            thread_id=loaded.thread.thread_id,
            request_entry=step.request_entry,
            result=source,
            record=record,
            comment_required=payload.response.get("comment") == CommentRule.REQUIRED,
            refusal=await self._refusal(loaded, step.step_key, record, actor, checked=checked),
        )

    async def _refusal(
        self,
        loaded: LoadedThread,
        step_key: str,
        record: ExtractionRecord,
        actor: UserId,
        *,
        checked: bool,
    ) -> BulkRefusal | None:
        """Module D's rule first, then the step's, as its answer would refuse, then the
        checks if asked."""
        lineage = await self._knowledge.lineage(record.facts.key)
        if (refusal := bulk_refusal(record, lineage)) is not None:
            return refusal
        subject = record.acceptance_subject
        if subject is not None and not subject.is_step(str(loaded.thread.thread_id), step_key):
            return BulkStepRefusal.DECIDED_IN_ANOTHER_STEP
        try:
            await self._acceptances.require_reviewed(record)
        except DmwError as error:
            if error.code is not ErrorCode.ILLEGAL_STATE_TRANSITION:
                raise
            return BulkStepRefusal.WAITS_FOR_ITS_REVIEW
        if not await self._acceptances.curates(actor, record):
            return BulkStepRefusal.NOT_ITS_CURATOR
        return await self._checks_refusal(record) if checked else None

    async def _checks_refusal(self, record: ExtractionRecord) -> BulkDecisionRefusal | None:
        """What the result's acceptance checks say, as accepting it alone would run them."""
        try:
            await self._knowledge.require_checks_pass([record.facts.key])
        except DmwError as error:
            if error.code is not ErrorCode.ACCEPTANCE_BLOCKED_BY_CHECKS:
                raise
            status = error.details.get("status")
            return checks_refusal(
                CheckStatus(status) if isinstance(status, str) else CheckStatus.CANNOT_RUN
            )
        return None
