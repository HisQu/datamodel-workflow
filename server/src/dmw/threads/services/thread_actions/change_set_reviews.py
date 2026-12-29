"""Curators answer a Thread's `review_change_set` step (ADR-0026-D2, D7).

Each curator answers on the exact head they saw: approve, request changes, scrap or merge.
Module A says which touched items they curate (`ChangeSetCuration`); module B records the
decision and keeps the review rules; this records the answer in the Thread after B did, so
an entry never claims a decision B refused. B keeps the decision under the answer's key, so
a repeated answer is decided once, and leaves the answer in its outbox until this confirms
it: after a stop between the two writes, the outbox sweep records the answer (`deliver`)
if its step still waits (ADR-0026, option A). An approval leaves the step waiting for the
other curators. Asking to merge is admitted by B's merge rules and settles the step; the
Workflow's merge step then merges, as the curator who asked. A send-back makes the step
that produced the change set due again, on request; a scrap ends the run's way forward.

A curator answers whether or not the host is online: a review waits durably (ADR-0026-D5).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.content.public.reviews import ReviewDecisionKind, ThreadAnswer
from dmw.kernel.action_decisions import StepRefusal
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import ThreadEntryRef
from dmw.threads.domain.action_rules import closed_refusal
from dmw.threads.domain.answering import REVIEW_CHANGE_SET_RESPONSE
from dmw.threads.domain.entries import (
    ChangeSetReviewAnswer,
    HumanInputPayload,
    HumanStepRequestedPayload,
    MergeAcknowledgementAnswer,
    ReleaseAnswer,
    user_author,
)
from dmw.threads.domain.turn_entries import ChangeSetResult
from dmw.threads.services.thread_actions.conversation import HUMAN_INPUT_KEY_PREFIX
from dmw.threads.services.thread_actions.human_responses import comment_rule_problem
from dmw.threads.services.thread_actions.review_folds import fold_in_review
from dmw.threads.services.thread_actions.review_refusals import TakesNoAnswerError, one_reason
from dmw.threads.services.thread_actions.run_admission import RunAdmission
from dmw.threads.services.thread_log.log import EntryDraft
from dmw.threads.services.turns.review_subjects import reviewed_change_set

if TYPE_CHECKING:
    from dmw.content.public.project import ChangeSetView, QuestionFold
    from dmw.content.public.reviews import ReviewDecision
    from dmw.kernel.ids import ChangeSetId, ThreadId, UserId
    from dmw.kernel.refs import GitObjectId
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.domain.path_types import OpenHumanStep
    from dmw.threads.ports import ChangeSetCuration
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.turns.runner_parts import LoadedThread


_APPEND_ATTEMPTS: Final = 5
"""Appends tried while other entries keep arriving, each on a freshly read head."""


@dataclass(frozen=True, slots=True)
class ReviewAnswer:
    """What a curator sends: their decision on exactly the head they saw."""

    decision: ReviewDecisionKind
    reviewed_head: GitObjectId
    comment: str
    acknowledgement: MergeAcknowledgementAnswer | None = None
    release: ReleaseAnswer | None = None


@final
class ChangeSetReviewAnswers:
    __slots__ = ("_context", "_curation")

    def __init__(self, context: ServiceContext, curation: ChangeSetCuration | None) -> None:
        self._context = context
        self._curation = curation

    async def answer(  # noqa: PLR0913 - keyword-only facts of one answer
        self,
        thread_id: ThreadId,
        *,
        answers_entry: int,
        answer: ReviewAnswer,
        idempotency_key: str,
        actor: UserId,
        change_set_id: ChangeSetId | None = None,
    ) -> ThreadEntry:
        """With `change_set_id`, the answer is refused unless the waiting step reviews
        exactly that change set: a rerun may have put another one before it."""
        context = self._context
        runner = context.runner
        async with runner.locks.held(thread_id):
            existing = await context.storage.entries.find_by_key(thread_id, idempotency_key)
            if existing is not None:
                return existing.entry()
            loaded = await self._loaded(thread_id)
            request, change_set_id = await self._reviewed_request(
                loaded, answers_entry, change_set_id
            )
            await RunAdmission(context.run_permissions).require_taking_part(loaded, actor)
            _check_merge_parts(answer)
            if (missing := comment_rule_problem(request, answer.comment)) is not None:
                raise DmwError(ErrorCode.OUTPUT_INVALID, missing, details={"field": "comment"})
            subject = await context.content.review_subjects.claim(
                change_set_id, thread_id=thread_id, step_key=request.step_key
            )
            if not subject.is_step(thread_id, request.step_key):
                raise DmwError(
                    ErrorCode.ILLEGAL_STATE_TRANSITION,
                    "This change set is reviewed in another Thread; here it is read-only.",
                    details={"review_thread_id": str(subject.thread_id)},
                )
            for text in (answer.comment, *_merge_notes(answer)):
                context.screening.reject_secrets(text, field="answer")
            await self._decide(
                loaded,
                change_set_id,
                answer,
                actor,
                ThreadAnswer(
                    key=idempotency_key,
                    request=ThreadEntryRef(thread_id=thread_id, entry_number=answers_entry),
                ),
            )
            draft = _answer_draft(
                loaded,
                request,
                change_set_id,
                answer,
                answers_entry=answers_entry,
                actor=actor,
                key=idempotency_key,
            )
            appended = await self._append_answer(thread_id, answers_entry, draft)
            await self._confirm(change_set_id, answer.decision, idempotency_key)
        await runner.advance(thread_id)
        return appended

    async def deliver(self, change_set_id: ChangeSetId, answer_key: str) -> None:
        """Record the answer whose decision B recorded before a stop, if the request it
        answers still waits; then confirm it to B either way. A skip or close that came
        first ended that request: B's decision stands, and its outcome, if it has one,
        reaches the Thread as a notice."""
        context = self._context
        decision = await context.content.change_sets.decision_for_answer(change_set_id, answer_key)
        answered = decision.thread_answer if decision is not None else None
        if decision is not None and answered is not None:
            thread_id = answered.request.thread_id
            async with context.runner.locks.held(thread_id):
                await self._deliver(decision, answered)
            await context.runner.advance(thread_id)
        await context.content.change_sets.confirm_delivered(change_set_id, answers=(answer_key,))

    async def _deliver(self, decision: ReviewDecision, answered: ThreadAnswer) -> None:
        context = self._context
        thread_id, answers_entry = answered.request.thread_id, answered.request.entry_number
        if await context.storage.entries.find_by_key(thread_id, answered.key) is not None:
            return
        loaded = await context.runner.load(thread_id)
        try:
            request = _open_review_request(loaded, answers_entry)
        except DmwError:
            return  # that request no longer waits, or the Thread is closed
        answer = ReviewAnswer(
            decision=decision.kind, reviewed_head=decision.reviewed_head, comment=decision.comment
        )
        draft = _answer_draft(
            loaded,
            request,
            decision.change_set_id,
            answer,
            answers_entry=answers_entry,
            actor=decision.reviewer,
            key=answered.key,
        )
        try:
            await self._append_answer(thread_id, answers_entry, draft)
        except DmwError as error:
            if error.code not in {ErrorCode.ILLEGAL_STATE_TRANSITION, ErrorCode.THREAD_NOT_LIVE}:
                raise

    async def _confirm(
        self, change_set_id: ChangeSetId, decision: ReviewDecisionKind, answer_key: str
    ) -> None:
        """The answer is in the Thread: drop it from B's outbox. A merge answer left none,
        since B records the merge decision when the merge step runs."""
        if decision is not ReviewDecisionKind.MERGE:
            await self._context.content.change_sets.confirm_delivered(
                change_set_id, answers=(answer_key,)
            )

    async def answer_subject(
        self,
        change_set_id: ChangeSetId,
        *,
        answer: ReviewAnswer,
        client_key: str,
        actor: UserId,
    ) -> ThreadEntry | None:
        """Answer the change set's review in the Thread step that decides it: the review
        routes act through it (ADR-0026-D6). `None` if no Thread step decides it yet."""
        with one_reason():
            found = await self._waiting_subject(change_set_id)
            if found is None:
                return None
            loaded, waiting = found
            return await self.answer(
                loaded.thread.thread_id,
                answers_entry=waiting.request_entry,
                answer=answer,
                idempotency_key=f"{HUMAN_INPUT_KEY_PREFIX}{client_key}",
                actor=actor,
                change_set_id=change_set_id,
            )

    async def fold_subject(  # noqa: PLR0913 - one fold, by keyword
        self,
        change_set_id: ChangeSetId,
        *,
        fold: QuestionFold,
        reviewed_head: GitObjectId,
        comment: str | None,
        client_key: str,
        actor: UserId,
    ) -> ChangeSetView:
        """Fold questions while the Thread step that decides the change set waits (D6 fold,
        ADR-0026-D6); it keeps waiting, for answers on the new head. Refused unless that
        step waits on this change set; `fold_in_review` says the rest."""
        subject = await self._context.content.review_subjects.find(change_set_id)
        if subject is not None:
            async with self._context.runner.locks.held(subject.thread_id):
                with one_reason():
                    found = await self._waiting_subject(change_set_id)
                    if found is not None:
                        await self._reviewed_request(
                            found[0], found[1].request_entry, change_set_id
                        )
                if found is not None:
                    return await fold_in_review(
                        self._context,
                        self._curation,
                        found[0].thread.project_id,
                        change_set_id,
                        fold=fold,
                        reviewed_head=reviewed_head,
                        comment=comment,
                        client_key=client_key,
                        actor=actor,
                    )
        raise DmwError(
            ErrorCode.ILLEGAL_STATE_TRANSITION,
            "No review step decides this change set, so its questions can't be folded.",
            details={"change_set_id": str(change_set_id)},
        )

    async def subject_refusal(self, change_set_id: ChangeSetId) -> StepRefusal | None:
        """Why the change set's review takes no answer in the Thread step that decides it now,
        by the guards `answer_subject` refuses with; `None` when it does, or when no Thread
        step decides it. B's served review decisions take it as a value."""
        try:
            found = await self._waiting_subject(change_set_id)
            if found is not None:
                loaded, waiting = found
                await self._reviewed_request(loaded, waiting.request_entry, change_set_id)
        except TakesNoAnswerError:
            return StepRefusal.STEP_NOT_ANSWERABLE
        return None

    async def _loaded(self, thread_id: ThreadId) -> LoadedThread:
        """The Run a review is answered in. One that is gone, also since it was looked up, takes
        no answer; any other failure is raised."""
        try:
            return await self._context.runner.load(thread_id)
        except DmwError as error:
            if await self._context.storage.threads.find(thread_id) is not None:
                raise
            raise TakesNoAnswerError(error.code, error.message, details=error.details) from error

    async def _waiting_subject(
        self, change_set_id: ChangeSetId
    ) -> tuple[LoadedThread, OpenHumanStep] | None:
        """The Run whose step decides the change set and the request that step waits on;
        `None` if no Thread step decides it. Refused if that step isn't waiting, as where its
        Run was removed."""
        subject = await self._context.content.review_subjects.find(change_set_id)
        if subject is None:
            return None
        loaded = await self._loaded(subject.thread_id)
        waiting = loaded.view.open_human_step
        if waiting is None or waiting.step_key != subject.step_key:
            raise TakesNoAnswerError(
                ErrorCode.ILLEGAL_STATE_TRANSITION, "The review step is not waiting for an answer."
            )
        return loaded, waiting

    async def _reviewed_request(
        self, loaded: LoadedThread, answers_entry: int, change_set_id: ChangeSetId | None
    ) -> tuple[HumanStepRequestedPayload, ChangeSetId]:
        """The open review request `answers_entry` names and the change set it reviews;
        refused unless that is `change_set_id`, where given: a rerun may have put another one
        before it."""
        request = _open_review_request(loaded, answers_entry)
        reviewed = request.reviewed_input()
        reviewed_id = await reviewed_change_set(
            self._context.content,
            loaded.thread.project_id,
            reviewed.value if reviewed is not None else None,
        )
        if change_set_id is not None and reviewed_id != change_set_id:
            raise TakesNoAnswerError(
                ErrorCode.ILLEGAL_STATE_TRANSITION,
                "The Thread's review step now reviews another change set.",
            )
        return request, reviewed_id

    async def _append_answer(
        self, thread_id: ThreadId, answers_entry: int, draft: EntryDraft
    ) -> ThreadEntry:
        """Append the answer on a head where its request still waits. Module B has recorded
        the decision; a skip or close appended meanwhile, without this lock, refuses it
        instead of leaving an answer to no open step in the log. The answer itself, written
        meanwhile by another process's outbox sweep, is found by its key."""
        storage = self._context.storage
        for _attempt in range(_APPEND_ATTEMPTS):
            if draft.idempotency_key is not None:
                written = await storage.entries.find_by_key(thread_id, draft.idempotency_key)
                if written is not None:
                    return written.entry()
            loaded = await self._loaded(thread_id)
            try:
                _open_review_request(loaded, answers_entry)
            except DmwError:
                key = draft.idempotency_key
                written = await storage.entries.find_by_key(thread_id, key) if key else None
                if written is None:
                    raise
                return written.entry()  # written by a sweep between the two reads
            try:
                appended = await self._context.log.append(
                    loaded.thread, draft, expected_last=loaded.view.last_number
                )
            except DmwError as error:
                if error.code is not ErrorCode.THREAD_LOG_CONFLICT:
                    raise
            else:
                return appended.entry
        raise DmwError(
            ErrorCode.THREAD_LOG_CONFLICT,
            "The Thread kept moving while the answer was recorded; read it again.",
        )

    async def _decide(
        self,
        loaded: LoadedThread,
        change_set_id: ChangeSetId,
        answer: ReviewAnswer,
        actor: UserId,
        thread_answer: ThreadAnswer,
    ) -> None:
        """Module B records the decision, or admits the merge, with module A's answers."""
        if self._curation is None:
            raise DmwError(ErrorCode.DEPENDENCY_UNAVAILABLE, "Curation answers are not connected.")
        content = self._context.content
        touched = await content.project_change_sets.touched_items(change_set_id)
        standing = await self._curation.standing(
            loaded.thread.project_id, actor, touched, answer.decision, change_set_id=change_set_id
        )
        if answer.decision is ReviewDecisionKind.MERGE:
            await content.reviews.merge_admission(
                change_set_id,
                reviewed_head=answer.reviewed_head,
                covered_items=standing.covered_items,
                acknowledgement=(
                    answer.acknowledgement.request() if answer.acknowledgement else None
                ),
                reason=answer.comment,
                actor=actor,
                second_reviewer_required=standing.second_reviewer_required,
                release=answer.release.release_note() if answer.release is not None else None,
            )
            return
        await content.reviews.decide(
            change_set_id,
            kind=answer.decision,
            reviewed_head=answer.reviewed_head,
            covered_items=standing.covered_items,
            comment=answer.comment,
            actor=actor,
            reviewer_grants=standing.grants,
            second_reviewer_required=standing.second_reviewer_required,
            thread_answer=thread_answer,
        )


def _answer_draft(  # noqa: PLR0913 - one answer, by keyword
    loaded: LoadedThread,
    request: HumanStepRequestedPayload,
    change_set_id: ChangeSetId,
    answer: ReviewAnswer,
    *,
    answers_entry: int,
    actor: UserId,
    key: str,
) -> EntryDraft:
    return EntryDraft(
        author=user_author(actor),
        payload=HumanInputPayload(
            kind="human_input",
            answers_entry=answers_entry,
            comment=answer.comment or None,
            choice=None,
            result=ChangeSetResult(
                output_kind="change_set",
                change_set_id=str(change_set_id),
                head=str(answer.reviewed_head),
            ),
            review=ChangeSetReviewAnswer(
                decision=answer.decision,
                send_back_to=(
                    _producing_step(loaded, request)
                    if answer.decision is ReviewDecisionKind.REQUEST_CHANGES
                    else None
                ),
                acknowledgement=answer.acknowledgement,
                release=answer.release,
            ),
        ),
        idempotency_key=key,
        search_text=answer.comment or None,
    )


def _open_review_request(loaded: LoadedThread, answers_entry: int) -> HumanStepRequestedPayload:
    """The waiting `review_change_set` request `answers_entry` names. Anyone who may answer
    reviews answers while the Thread is saved; a closed Thread is read-only."""
    view = loaded.view
    if closed_refusal(view):
        raise TakesNoAnswerError(
            ErrorCode.THREAD_NOT_LIVE,
            "The Thread is closed; its review can no longer be answered.",
            details={"state": view.state.value},
        )
    open_step = view.open_human_step
    request = next((entry for entry in loaded.path if entry.number == answers_entry), None)
    if (
        open_step is None
        or open_step.request_entry != answers_entry
        or request is None
        or not isinstance(request.payload, HumanStepRequestedPayload)
        or request.payload.response.get("kind") != REVIEW_CHANGE_SET_RESPONSE
    ):
        raise TakesNoAnswerError(
            ErrorCode.ILLEGAL_STATE_TRANSITION,
            "This entry is no change set review waiting for an answer.",
            details={"entry_number": answers_entry},
        )
    return request.payload


def _producing_step(loaded: LoadedThread, request: HumanStepRequestedPayload) -> str | None:
    """The Workflow step whose output the review reads: a send-back makes it due again.
    `None` if the change set came from outside the Workflow (a fork point)."""
    outline = loaded.outline
    review_step = outline.step(request.step_key) if outline is not None else None
    slot = request.response.get("input")
    binding = (
        review_step.input_bindings.get(slot)
        if review_step is not None and isinstance(slot, str)
        else None
    )
    if outline is None or binding is None or outline.step(binding[0]) is None:
        return None
    return binding[0]


def _check_merge_parts(answer: ReviewAnswer) -> None:
    """An acknowledgement and a release note belong to a merge only."""
    if answer.decision is not ReviewDecisionKind.MERGE and (
        answer.acknowledgement is not None or answer.release is not None
    ):
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "Only a merge carries an acknowledgement or a release note.",
            details={"field": "review"},
        )


def _merge_notes(answer: ReviewAnswer) -> tuple[str, ...]:
    """The free texts a merge answer carries besides its comment."""
    notes = []
    if answer.acknowledgement is not None:
        notes.append(answer.acknowledgement.note)
    if answer.release is not None:
        notes.append(answer.release.note)
    return tuple(notes)
