"""Writing in a Thread: messages, explicit turns, cancelling, human answers (threads.md
T-6, T-7, T-8, W-11).

Every write carries the client's idempotency key, so a retry returns the entry written the
first time. Messages are unconditional appends; an explicit turn request is a conditional
one, prepared like the runner's, and refused while a turn is open (`thread_busy`). A
request for a human step asks the participants again instead; it is refused while another
human step waits."""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING, Final, final

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.state_machine import IllegalStateTransitionError
from dmw.threads.domain.answering import (
    DECIDE_RESULTS_RESPONSE,
    REVIEW_MEMORY_RESPONSE,
    request_audience,
    require_retried_reply,
    turn_covers,
)
from dmw.threads.domain.entries import HumanInputPayload, HumanStepRequestedPayload, user_author
from dmw.threads.domain.lifecycles import TURN_STATE_MACHINE, TurnEvent
from dmw.threads.domain.message_entries import MessagePayload
from dmw.threads.domain.runner import asked_again
from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
from dmw.threads.domain.turn_control import Cancel, Verdict
from dmw.threads.domain.turn_entries import TurnRequestedPayload
from dmw.threads.events import publish_state_changed
from dmw.threads.protocol.turns import AgentSetupKind, TurnKind, TurnOutcome
from dmw.threads.services.output_checks.human import check_human_output
from dmw.threads.services.thread_actions.agent_talks import checked_talk
from dmw.threads.services.thread_actions.human_responses import (
    WORKSPACE_FILE_RESPONSE,
    check_response,
    workspace_file_answer,
)
from dmw.threads.services.thread_actions.memory_answers import KEEP_MEMORY_RESPONSE
from dmw.threads.services.thread_actions.mentions import check_mentions
from dmw.threads.services.thread_actions.release_parts import (
    RELEASE_PART_RESPONSE,
    release_part_result,
    require_destination,
)
from dmw.threads.services.thread_actions.run_admission import RunAdmission
from dmw.threads.services.thread_log.guards import (
    require_no_open_human_step,
    require_no_open_turn,
    require_not_closed,
    require_own_route,
    require_writer,
)
from dmw.threads.services.thread_log.log import EntryDraft
from dmw.threads.services.turns.preparation_problems import (
    person_turn_draft,
    recorded_if_failed,
)
from dmw.threads.services.turns.rerun_rules import (
    names_human_step,
    takes_late_answer,
    withdrawn_by_rerun,
)
from dmw.threads.services.turns.review_subjects import PROPOSE_CHANGE_RESPONSE, proposed_change_set
from dmw.threads.services.turns.sessions import require_workspace_open_to_tools
from dmw.threads.services.turns.talk_plans import failed_talk

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from pydantic import JsonValue

    from dmw.data import BulkMark
    from dmw.kernel.ids import ThreadId, TurnId, UserId
    from dmw.kernel.refs import VersionRef
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.domain.message_entries import Mention
    from dmw.threads.domain.turn_entries import StructuredOutput
    from dmw.threads.domain.turn_record import TurnRecord
    from dmw.threads.preparation.turn_builder import TurnPlan
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.thread_actions.agent_talks import TalkRequest
    from dmw.threads.services.thread_actions.change_set_reviews import (
        ChangeSetReviewAnswers,
        ReviewAnswer,
    )
    from dmw.threads.services.thread_actions.memory_answers import KeepMemoryAnswer, MemoryAnswering
    from dmw.threads.services.thread_actions.result_acceptances import ResultAcceptances
    from dmw.threads.services.tool_turns.release_effects import KnowledgeReleases
    from dmw.threads.services.turns.runner_parts import LoadedThread

_PARTICIPANT: Final = "participant"
"""A cancel's reason on the record: a participant asked for it."""
MESSAGE_KEY_PREFIX: Final = "message:"
TURN_REQUEST_KEY_PREFIX: Final = "turn-request:"
HUMAN_INPUT_KEY_PREFIX: Final = "human-input:"


@final
class Conversation:
    __slots__ = (
        "_acceptances",
        "_context",
        "_maximum_output_items",
        "_memory_answers",
        "_releases",
        "_reviews",
    )

    def __init__(  # noqa: PLR0913 - the answers it composes, by keyword
        self,
        context: ServiceContext,
        *,
        maximum_output_items: int,
        reviews: ChangeSetReviewAnswers,
        memory_answers: MemoryAnswering,
        acceptances: ResultAcceptances,
        releases: KnowledgeReleases | None,
    ) -> None:
        self._context = context
        self._maximum_output_items = maximum_output_items
        self._reviews = reviews
        self._memory_answers = memory_answers
        self._acceptances = acceptances
        self._releases = releases

    async def append_message(
        self,
        thread_id: ThreadId,
        *,
        text: str,
        mentions: Sequence[Mention],
        client_key: str,
        actor: UserId,
    ) -> ThreadEntry:
        """A request to the agent (F70); it runs as its sender's turn (T-6, R2)."""
        context = self._context
        policy = context.policy
        if not text.strip() or len(text) > policy.maximum_message_characters:
            raise DmwError(
                ErrorCode.CONTENT_LIMIT_EXCEEDED,
                f"A message has 1 to {policy.maximum_message_characters} characters.",
                details={"field": "text", "setting": "threads.maximum_message_characters"},
            )
        context.screening.reject_secrets(text, field="message")
        # The check and the append under the Thread's own lock, released before the runner
        # takes it: a close or an imported Run's retirement (import_retirements) decided under
        # it either sees the message or comes before its check.
        async with context.runner.locks.held(thread_id):
            loaded = await context.runner.load(thread_id)
            require_writer(loaded.view, actor)
            await check_mentions(context, loaded.thread.project_id, mentions)
            appended = await context.log.append(
                loaded.thread,
                EntryDraft(
                    author=user_author(actor),
                    payload=MessagePayload(kind="message", text=text, mentions=tuple(mentions)),
                    idempotency_key=f"{MESSAGE_KEY_PREFIX}{client_key}",
                    search_text=text,
                ),
                expected_last=None,
            )
        if appended.created:
            await context.runner.advance(thread_id)
        return appended.entry

    async def request_turn(  # noqa: PLR0913 - keyword-only facts of one request
        self,
        thread_id: ThreadId,
        *,
        turn_kind: TurnKind,
        step_key: str | None,
        step: VersionRef | None,
        input_entries: Mapping[str, int],
        client_key: str,
        actor: UserId,
        agent_setup: AgentSetupKind = AgentSetupKind.EXTEND,
        input_values: Mapping[str, JsonValue] | None = None,
        tool: VersionRef | None = None,
        parameters: Mapping[str, JsonValue] | None = None,
        talk: TalkRequest | None = None,
        propose: bool = True,
        retries_reply: int | None = None,
    ) -> ThreadEntry:
        """A participant's explicit run: a reply, an on-request step, a rerun, a step
        version ad hoc with chosen input entries (FR-WF-4), or a tool version run without a
        step, `input_values` filling its inputs (W2-6). `agent_setup` `dmw_only` is "Try
        with DMW only" (agent-profiles.md AP-6). An agent turn is the participant's own: it
        hands over their messages only, and runs only where their route may run it (R2).
        `talk` runs the agent step a waiting review reviews, in its session (F105).
        `propose` False: the step proposes nothing; the caller commits its output (ADR-0044)."""
        context = self._context
        key = f"{TURN_REQUEST_KEY_PREFIX}{client_key}"
        runner = context.runner
        async with runner.locks.held(thread_id):
            loaded = await runner.refresh(thread_id)
            existing = await context.storage.entries.find_by_key(thread_id, key)
            if existing is not None:
                return existing.entry()
            require_writer(loaded.view, actor)
            require_no_open_turn(loaded.view)
            require_retried_reply(loaded.view, retries_reply, turn_kind, str(actor))
            # A talk, or Try again on a step whose talk failed, which talks again (`failed_talk`).
            talking = failed_talk(loaded, step_key if step is None else None, agent_setup)
            if talk is not None:
                checked = await recorded_if_failed(
                    partial(runner.record, loaded),
                    checked_talk(context, loaded, talk, maximum_items=self._maximum_output_items),
                    None,
                )
                step_key, talking = checked.step_key, checked.plan
            for named in (step, tool):
                if named is not None:
                    # A version run ad hoc must be this project's (security review M-3).
                    await context.content.collection_versions.require_in_project(
                        loaded.thread.project_id, named
                    )
            if tool is not None and (
                turn_kind is not TurnKind.STEP or step_key is not None or step is not None
            ):
                raise DmwError(
                    ErrorCode.INVALID_VALUE,
                    "A tool run names the tool alone: a step turn without a step.",
                    details={"field": "tool"},
                )
            if turn_kind is TurnKind.STEP and step_key is None and step is None and tool is None:
                raise DmwError(
                    ErrorCode.INVALID_VALUE,
                    "A step turn names a step key or a step version.",
                    details={"field": "step_key"},
                )
            supersedes = withdrawn_by_rerun(loaded, turn_kind, step_key)
            if names_human_step(loaded, turn_kind, step_key, step):
                # A human step has no turn: running it again asks the participants again
                # (threads.md T-7, `done -> in_progress: rerun`), with this run's values.
                plan = runner.plan(
                    loaded,
                    turn_kind=turn_kind,
                    step_key=step_key,
                    covers=(),
                    requested_by=actor,
                    input_values=input_values,
                )
                return await self._request_human_step(loaded, plan, key, actor)
            plan = runner.plan(
                loaded,
                turn_kind=turn_kind,
                step_key=step_key,
                covers=turn_covers(loaded.view, str(actor), turn_kind) if tool is None else (),
                requested_by=actor,
                step=step,
                input_entries=input_entries,
                input_values=input_values,
                agent_setup=agent_setup,
                talk=talking,
            )
            draft = await person_turn_draft(runner, loaded, plan, tool=tool, parameters=parameters)
            payload = draft.payload
            if not propose and isinstance(payload, ToolTurnRequestedPayload):
                payload = payload.model_copy(update={"proposes": None})
            if isinstance(payload, TurnRequestedPayload):
                require_own_route(
                    loaded.view,
                    actor,
                    serves_participants=await runner.route_sharing.serves_participants(loaded.view),
                )
            if supersedes is not None and isinstance(
                payload, TurnRequestedPayload | ToolTurnRequestedPayload
            ):
                # One entry with the rerun, prepared before anything is written and appended
                # on the head it was prepared from: a refused rerun withdraws nothing, and an
                # answer appended since makes this append conflict (RF-03, R2-01).
                payload = payload.model_copy(update={"supersedes": supersedes})
            entry = await runner.record(
                loaded,
                EntryDraft(
                    author=draft.author,
                    payload=payload,
                    idempotency_key=key,
                    turn_id=draft.turn_id,
                ),
            )
            # The projection names the open turn, which the MCP endpoint looks up for
            # every tool call of this turn; write it before the turn is dispatched.
            await runner.refresh(thread_id)
        # The runner runs a built-in turn with its claim, then dispatches the rest: the hub's
        # dispatch alone skips server turns, so a requested built-in would stay queued.
        await runner.advance(thread_id)
        return entry

    async def _request_human_step(
        self, loaded: LoadedThread, plan: TurnPlan, key: str, actor: UserId
    ) -> ThreadEntry:
        require_no_open_human_step(loaded.view)
        runner = self._context.runner
        draft = await person_turn_draft(runner, loaded, plan, human=True)
        entry = await runner.record(
            loaded,
            EntryDraft(author=user_author(actor), payload=draft.payload, idempotency_key=key),
        )
        await runner.refresh(loaded.thread.thread_id)
        return entry

    async def cancel_turn(self, thread_id: ThreadId, turn_id: TurnId, actor: UserId) -> TurnRecord:
        """Cancel a turn: at once if it was never sent, its result kept on its record before any
        send can take it (M3, `cancelled`, `provider_contact: none`); else through the connector,
        whose result finishes it. One being cancelled, or whose result was decided, stays as is."""
        context = self._context
        loaded = await context.runner.load(thread_id)
        require_writer(loaded.view, actor)
        turn = await context.storage.turns.find(turn_id)
        if turn is None or turn.thread_id != thread_id:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "This Thread has no turn with this ID.",
                details={"resource_kind": "turn", "turn_id": str(turn_id)},
            )
        unsent = await context.results.server_completion(
            turn,
            DmwError(ErrorCode.ILLEGAL_STATE_TRANSITION, "Cancelled before it was sent."),
            TurnOutcome.CANCELLED,
        )
        hub = context.require_hub()
        # In the turn's lane: a `turn.start` its record granted before goes out first.
        async with hub.lane(turn_id):
            decision = await context.storage.turns.apply(
                turn_id, Cancel(_PARTICIPANT, unsent), now=context.now()
            )
            if decision.cancel_at is not None:
                await hub.send_cancel(decision.cancel_at, turn_id)
        if decision.verdict is not Verdict.APPLIED:
            if decision.record.state.is_final:
                current = await context.runner.load(thread_id)
                again = asked_again(current.view, current.path, turn.request_entry)
                if again is not None:
                    return await self.cancel_turn(thread_id, again, actor)
                raise IllegalStateTransitionError(
                    state_machine_name=TURN_STATE_MACHINE.name,
                    state=decision.record.state,
                    event=TurnEvent.CANCEL,
                    allowed_events=frozenset(),
                )
            return decision.record
        await publish_state_changed(context.events, context.storage.threads, thread_id)
        if decision.record.completion is not None:
            await context.results.deliver(decision.record)
            await context.runner.advance(thread_id)
        found = await context.storage.turns.find(turn_id)
        return found if found is not None else decision.record

    async def record_human_input(  # noqa: PLR0913 - keyword-only facts of one answer
        self,
        thread_id: ThreadId,
        *,
        answers_entry: int,
        comment: str | None,
        choice: str | None,
        result: StructuredOutput | None,
        client_key: str,
        actor: UserId,
        workspace_file: str | None = None,
        file_metadata: Mapping[str, str] | None = None,
        review: ReviewAnswer | None = None,
        memory: KeepMemoryAnswer | None = None,
        bulk: BulkMark | None = None,
    ) -> ThreadEntry:
        """`review` answers a `review_change_set` step, with module B's decision rules;
        `memory` a `keep_memory` step, through the memories service (ADR-0031 D5); `bulk` a
        `decide_results` step as one of several decided together (#100)."""
        context = self._context
        key = f"{HUMAN_INPUT_KEY_PREFIX}{client_key}"
        names_file = workspace_file is not None or file_metadata is not None
        if review is not None:
            if choice is not None or result is not None or names_file:
                raise DmwError(
                    ErrorCode.OUTPUT_INVALID,
                    "A change set review is answered with a decision and a comment only.",
                    details={"field": "review"},
                )
            return await self._reviews.answer(
                thread_id,
                answers_entry=answers_entry,
                answer=review,
                idempotency_key=key,
                actor=actor,
            )
        # Under the Thread's lock, as a talk or a rerun is requested: a decision another module
        # records here (a result's acceptance) is never made on a request they withdrew meanwhile.
        async with context.runner.locks.held(thread_id):
            existing = await context.storage.entries.find_by_key(thread_id, key)
            if existing is not None:
                await self._acceptances.require_given_by(existing.entry(), answers_entry, key, bulk)
                return existing.entry()
            loaded = await context.runner.load(thread_id)
            open_step = loaded.view.open_human_step
            request = next((entry for entry in loaded.path if entry.number == answers_entry), None)
            late = takes_late_answer(loaded, request, answers_entry)
            if (
                (not late and (open_step is None or open_step.request_entry != answers_entry))
                or request is None
                or not isinstance(request.payload, HumanStepRequestedPayload)
            ):
                raise DmwError(
                    ErrorCode.ILLEGAL_STATE_TRANSITION,
                    "This entry is no human step waiting for an answer.",
                    details={"entry_number": answers_entry},
                )
            response_kind = request.payload.response.get("kind")
            if request_audience(str(response_kind), loaded.view.state).writes:
                require_writer(loaded.view, actor)
            else:
                # The memories service, or the result's curators, decide who answers
                # (ADR-0031 D5, ADR-0026 slice 3a), not the host.
                require_not_closed(loaded.view)
            # Who may answer holds what the Run's Workflow needs, said after whose answer it is.
            await RunAdmission(context.run_permissions).require_taking_part(loaded, actor)
            result = workspace_file_answer(request.payload, workspace_file, file_metadata, result)
            if response_kind == WORKSPACE_FILE_RESPONSE:
                await require_workspace_open_to_tools(context.storage, loaded.view)
            if response_kind == RELEASE_PART_RESPONSE:
                result = release_part_result(request.payload, result)
                await require_destination(
                    request.payload, result, loaded.thread.project_id, self._releases
                )
            check_response(request.payload, comment=comment, choice=choice, result=result)
            for text in (comment, choice):
                if text is not None:
                    context.screening.reject_secrets(text, field="answer")
            if response_kind == DECIDE_RESULTS_RESPONSE or bulk is not None:
                await self._acceptances.decide(
                    loaded,
                    request.payload,
                    choice=choice,
                    comment=comment,
                    actor=actor,
                    answer_key=key,
                    bulk=bulk,
                )
            result, ends_workflow = await self._answer_result(
                loaded, request.payload, result=result, choice=choice, memory=memory, actor=actor
            )
            appended = await context.log.append(
                loaded.thread,
                EntryDraft(
                    author=user_author(actor),
                    payload=HumanInputPayload(
                        kind="human_input",
                        answers_entry=answers_entry,
                        comment=comment,
                        choice=choice,
                        result=result,
                        ends_workflow=ends_workflow,
                    ),
                    idempotency_key=key,
                    search_text=comment,
                ),
                expected_last=loaded.view.last_number,
            )
        await context.runner.advance(thread_id)
        return appended.entry

    async def _answer_result(  # noqa: PLR0913 - keyword-only parts of one answer
        self,
        loaded: LoadedThread,
        request: HumanStepRequestedPayload,
        *,
        result: StructuredOutput | None,
        choice: str | None,
        memory: KeepMemoryAnswer | None,
        actor: UserId,
    ) -> tuple[StructuredOutput | None, bool]:
        """The `result` recorded and whether it ends the Workflow. A memory step writes through the
        memories service; a `propose_change` one names the person's change set (ADR-0031 D2, D5)."""
        kind = request.response.get("kind")
        if memory is not None and kind != KEEP_MEMORY_RESPONSE:
            raise DmwError(
                ErrorCode.OUTPUT_INVALID,
                "Only a keep memory step is answered with a memory.",
                details={"field": "memory"},
            )
        context = self._context
        thread = loaded.thread
        if kind == KEEP_MEMORY_RESPONSE:
            kept = await self._memory_answers.keep(loaded, request, memory, actor)
            return kept.result, kept.ends_workflow
        if kind == REVIEW_MEMORY_RESPONSE:
            await self._memory_answers.review(loaded, request, choice, actor)
            return result, False
        if kind == PROPOSE_CHANGE_RESPONSE:
            proposed = await proposed_change_set(
                context.content, thread.thread_id, thread.project_id, actor, result
            )
            return proposed, False
        if result is not None:
            result = await check_human_output(
                context.content, result, maximum_items=self._maximum_output_items
            )
        return result, False
