"""Writing in a Thread: messages, explicit turns, cancelling, human answers (threads.md
T-6, T-7, T-8, W-11).

Every write carries the client's idempotency key, so a retry returns the entry written the
first time. Messages are unconditional appends; an explicit turn request is a conditional
one, prepared like the runner's, and refused while a turn is open (`thread_busy`). A
request for a human step asks the participants again instead; it is refused while another
human step waits.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, final

from dmw.content.public.process import ValueKind, value_problems
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.json_forms.rfc8785 import jcs_digest
from dmw.kernel.refs import ThreadEntryRef
from dmw.threads.domain.answering import addresses_agent, pending_messages
from dmw.threads.domain.entries import (
    EntryMention,
    HumanInputPayload,
    HumanStepRequestedPayload,
    MessagePayload,
    user_author,
)
from dmw.threads.domain.lifecycles import StepProgressState, TurnEvent, TurnState
from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
from dmw.threads.domain.turn_entries import ToolValueOutput, TurnRequestedPayload
from dmw.threads.protocol.turns import (
    AgentSetupKind,
    ProviderContact,
    TurnKind,
    TurnOutcome,
)
from dmw.threads.services.output_checks.human import check_human_output
from dmw.threads.services.thread_actions.change_set_reviews import REVIEW_CHANGE_SET_RESPONSE
from dmw.threads.services.thread_log.guards import (
    require_no_open_human_step,
    require_no_open_turn,
    require_writer,
)
from dmw.threads.services.thread_log.log import EntryDraft

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from pydantic import JsonValue

    from dmw.kernel.ids import ProjectId, ThreadId, TurnId, UserId
    from dmw.kernel.refs import VersionRef
    from dmw.threads.domain.entries import Mention, ThreadEntry
    from dmw.threads.domain.turn_entries import StructuredOutput
    from dmw.threads.persistence.turns import TurnRecord
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.thread_actions.change_set_reviews import (
        ChangeSetReviewAnswers,
        ReviewAnswer,
    )
    from dmw.threads.services.turns.runner_parts import LoadedThread

MESSAGE_KEY_PREFIX: Final = "message:"
TURN_REQUEST_KEY_PREFIX: Final = "turn-request:"
HUMAN_INPUT_KEY_PREFIX: Final = "human-input:"


@final
class Conversation:
    __slots__ = ("_context", "_maximum_output_items", "_reviews")

    def __init__(
        self,
        context: ServiceContext,
        *,
        maximum_output_items: int,
        reviews: ChangeSetReviewAnswers,
    ) -> None:
        self._context = context
        self._maximum_output_items = maximum_output_items
        self._reviews = reviews

    async def append_message(
        self,
        thread_id: ThreadId,
        *,
        text: str,
        mentions: Sequence[Mention],
        client_key: str,
        actor: UserId,
    ) -> ThreadEntry:
        context = self._context
        policy = context.policy
        if not text.strip() or len(text) > policy.maximum_message_characters:
            raise DmwError(
                ErrorCode.CONTENT_LIMIT_EXCEEDED,
                f"A message has 1 to {policy.maximum_message_characters} characters.",
                details={"field": "text", "setting": "threads.maximum_message_characters"},
            )
        context.screening.reject_secrets(text, field="message")
        loaded = await context.runner.load(thread_id)
        require_writer(loaded.view, actor)
        for mention in mentions:
            if isinstance(mention, EntryMention):
                await self._check_mentioned_entry(
                    ThreadEntryRef.parse(mention.entry), loaded.thread.project_id
                )
        appended = await context.log.append(
            loaded.thread,
            EntryDraft(
                author=user_author(actor),
                payload=MessagePayload(
                    kind="message",
                    text=text,
                    mentions=tuple(mentions),
                    addresses_agent=addresses_agent(
                        text, mentions, agent_mention=policy.agent_mention
                    ),
                ),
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
    ) -> ThreadEntry:
        """A participant's explicit run: a reply, an on-request step, a rerun, or a step
        version ad hoc with chosen input entries (FR-WF-4). `agent_setup` `dmw_only` is
        "Try with DMW only" (agent-profiles.md AP-6)."""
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
            if step is not None:
                # A step version ad hoc must be this project's (security review M-3).
                await context.content.collection_versions.require_in_project(
                    loaded.thread.project_id, step
                )
            if turn_kind is TurnKind.STEP and step_key is None and step is None:
                raise DmwError(
                    ErrorCode.INVALID_VALUE,
                    "A step turn names a step key or a step version.",
                    details={"field": "step_key"},
                )
            supersedes = _superseded_request(loaded, turn_kind, step_key)
            human_step_key = _human_step_key(loaded, turn_kind, step_key, step)
            if human_step_key is not None:
                # A human step has no turn: running it again asks the participants again
                # (threads.md T-7, `done -> in_progress: rerun`).
                return await self._request_human_step(loaded, human_step_key, key, actor)
            plan = runner.plan(
                loaded,
                turn_kind=turn_kind,
                step_key=step_key,
                covers=pending_messages(
                    loaded.view.uncovered_messages, loaded.view.settings.answering_policy
                ),
                requested_by=actor,
                step=step,
                input_entries=input_entries,
                agent_setup=agent_setup,
            )
            draft = await runner.turn_draft(loaded, plan)
            payload = draft.payload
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
        await context.require_hub().dispatch_thread(thread_id)
        return entry

    async def _request_human_step(
        self, loaded: LoadedThread, step_key: str, key: str, actor: UserId
    ) -> ThreadEntry:
        require_no_open_human_step(loaded.view)
        runner = self._context.runner
        draft = await runner.human_step_draft(loaded, step_key)
        entry = await runner.record(
            loaded,
            EntryDraft(author=user_author(actor), payload=draft.payload, idempotency_key=key),
        )
        await runner.refresh(loaded.thread.thread_id)
        return entry

    async def cancel_turn(self, thread_id: ThreadId, turn_id: TurnId, actor: UserId) -> TurnRecord:
        """Cancel a turn: at once if it was never sent, otherwise through the connector,
        whose result then finishes it. Cancelling a cancelling turn changes nothing."""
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
        if turn.state is TurnState.CANCELLING:
            return turn
        moved = await context.storage.turns.transition(
            turn,
            TurnEvent.CANCEL,
            now=context.now(),
            changes={"cancel_reason": "participant"},
        )
        if moved is None:
            raise DmwError(
                ErrorCode.ILLEGAL_STATE_TRANSITION,
                "The turn moved on while it was being cancelled; read it again.",
                details={"turn_id": str(turn_id)},
            )
        if moved.state is TurnState.CANCELLED:
            await context.results.fail(
                moved,
                DmwError(ErrorCode.ILLEGAL_STATE_TRANSITION, "Cancelled before it was sent."),
                provider_contact=ProviderContact.NONE,
                outcome=TurnOutcome.CANCELLED,
            )
            await context.runner.advance(thread_id)
        else:
            await context.require_hub().cancel_turn(moved)
        found = await context.storage.turns.find(turn_id)
        return found if found is not None else moved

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
        review: ReviewAnswer | None = None,
    ) -> ThreadEntry:
        """`review` answers a `review_change_set` step, with module B's decision rules."""
        context = self._context
        key = f"{HUMAN_INPUT_KEY_PREFIX}{client_key}"
        if review is not None:
            if choice is not None or result is not None or workspace_file is not None:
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
        existing = await context.storage.entries.find_by_key(thread_id, key)
        if existing is not None:
            return existing.entry()
        loaded = await context.runner.load(thread_id)
        require_writer(loaded.view, actor)
        open_step = loaded.view.open_human_step
        request = next((entry for entry in loaded.path if entry.number == answers_entry), None)
        # A superseded request may still get its one answer: it stays in the history and
        # settles nothing (RF-03).
        late = answers_entry in loaded.view.superseded_requests and not any(
            isinstance(entry.payload, HumanInputPayload)
            and entry.payload.answers_entry == answers_entry
            for entry in loaded.path
        )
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
        if request.payload.response.get("kind") == WORKSPACE_FILE_RESPONSE:
            result = _workspace_file_result(request.payload, workspace_file, result)
        elif workspace_file is not None:
            raise DmwError(
                ErrorCode.OUTPUT_INVALID,
                "Only a step that asks for a workspace file takes one.",
                details={"field": "workspace_file"},
            )
        _check_response(request.payload, comment=comment, choice=choice, result=result)
        if result is not None:
            result = await check_human_output(
                context.content, result, maximum_items=self._maximum_output_items
            )
        for text in (comment, choice):
            if text is not None:
                context.screening.reject_secrets(text, field="answer")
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
                ),
                idempotency_key=key,
                search_text=comment,
            ),
            expected_last=loaded.view.last_number,
        )
        await context.runner.advance(thread_id)
        return appended.entry

    async def _check_mentioned_entry(
        self, reference: ThreadEntryRef, project_id: ProjectId
    ) -> None:
        """The entry exists in a Thread of the same project. Another project's reads as
        missing, so a mention confirms nothing outside it (security review L-5)."""
        thread = await self._context.storage.threads.find(reference.thread_id)
        found = (
            await self._context.log.entry_on_path(thread, reference.entry_number)
            if thread is not None and thread.project_id == project_id
            else None
        )
        if found is None:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "A mentioned Thread entry does not exist.",
                details={"resource_kind": "entry", "reference": str(reference)},
            )


def _superseded_request(
    loaded: LoadedThread, turn_kind: TurnKind, step_key: str | None
) -> int | None:
    """The waiting human step request a rerun of an agent or tool step withdraws: one after
    the rerun step, which shows an older output (RF-03). A run under a Workflow key moves
    that step's progress whatever step version it names, so a pinned rerun withdraws too.
    `None` for any other request; a human step is still not asked while another one waits
    (`thread_busy`)."""
    waiting = loaded.view.open_human_step
    outline = loaded.outline
    rerun = outline.step(step_key) if outline is not None and step_key is not None else None
    if (
        waiting is None
        or outline is None
        or rerun is None
        or rerun.kind == "human"
        or turn_kind is not TurnKind.STEP
    ):
        return None
    progress = loaded.view.step_progress.get(rerun.key)
    reruns = progress is not None and progress.state not in {
        StepProgressState.NOT_DUE,
        StepProgressState.DUE,
    }
    if not reruns or waiting.step_key not in {
        later.key for later in outline.steps_after(rerun.key)
    }:
        return None
    return waiting.request_entry


def _human_step_key(
    loaded: LoadedThread, turn_kind: TurnKind, step_key: str | None, step: VersionRef | None
) -> str | None:
    """The key of the Workflow's human step a step request names, if it names one."""
    if turn_kind is not TurnKind.STEP or step_key is None or step is not None:
        return None
    outline_step = loaded.outline.step(step_key) if loaded.outline is not None else None
    return step_key if outline_step is not None and outline_step.kind == "human" else None


WORKSPACE_FILE_RESPONSE: Final = "workspace_file"


def _workspace_file_result(
    request: HumanStepRequestedPayload, path: str | None, result: StructuredOutput | None
) -> ToolValueOutput:
    """The `workspace_file` value of an answer: the path, checked against the step's
    suffixes; the file itself is read on the host's PC by the tool step that uses it."""
    suffixes = request.response.get("suffixes")
    allowed = (
        tuple(suffix for suffix in suffixes if isinstance(suffix, str))
        if isinstance(suffixes, list)
        else ()
    )
    value: JsonValue = {"path": path}
    problems: list[JsonValue] = []
    if result is not None:
        problems.append("A workspace file is named by its path, not by a result.")
    if path is None:
        problems.append("Name the file by its path in your workspace.")
    else:
        problems.extend(value_problems(ValueKind.WORKSPACE_FILE, value))
        if allowed and not path.lower().endswith(allowed):
            problems.append(f"The file must end with {' or '.join(allowed)}.")
    if problems:
        raise DmwError(
            ErrorCode.OUTPUT_INVALID,
            " ".join(str(problem) for problem in problems),
            details={"problems": problems},
        )
    return ToolValueOutput(
        output_kind="value",
        value_kind=ValueKind.WORKSPACE_FILE,
        value=value,
        digest=jcs_digest(value),
    )


def _check_response(
    request: HumanStepRequestedPayload,
    *,
    comment: str | None,
    choice: str | None,
    result: StructuredOutput | None,
) -> None:
    """The answer fits the step's response definition (W-11)."""
    response = request.response
    kind = response.get("kind")
    problems: list[str] = []
    if kind == "text" and not (comment and comment.strip()):
        problems.append("A text response needs a comment.")
    if kind == "choice":
        options = response.get("options")
        keys = (
            {option.get("key") for option in options if isinstance(option, dict)}
            if isinstance(options, list)
            else set()
        )
        if choice not in keys:
            problems.append("The choice is none of the step's options.")
    if kind == REVIEW_CHANGE_SET_RESPONSE:
        problems.append("A change set review is answered with the curator's decision.")
    if kind == "review_output":
        reviewed_input = request.reviewed_input()
        reviewed = reviewed_input.value if reviewed_input is not None else None
        if result is None:
            problems.append("A review answer confirms or edits the reviewed result.")
        elif reviewed is None:
            problems.append("The review input has no structured result to confirm or edit.")
        elif (
            result.output_kind != reviewed.output_kind
            or getattr(result, "document", None) != getattr(reviewed, "document", None)
            or getattr(result, "label_list", None) != getattr(reviewed, "label_list", None)
            or getattr(result, "model", None) != getattr(reviewed, "model", None)
            or getattr(result, "documents", None) != getattr(reviewed, "documents", None)
        ):
            problems.append("The edited result must keep the reviewed result's kind and versions.")
        if response.get("comment") == "required" and not (comment and comment.strip()):
            problems.append("This review needs a comment.")
    if problems:
        raise DmwError(
            ErrorCode.OUTPUT_INVALID,
            " ".join(problems),
            details={"problems": list(problems)},
        )
