"""A talk with the agent of a reviewed step (F105, E2; workflows.md, As built: talk with the
agent).

While a review step that offers a talk waits, the person sends their edits and a request.
The talk is a run of the agent step the reviewed input derives from, also through tool steps
between them: its tools, output contract, skills, limits and agent setup are those of that
earlier turn, and its prompt is the talk step's, filled with what the person changed in what
the review showed and the request.

Which session it runs in follows the earlier turn's:

- a step in the Thread's session talks in that session, chosen as for any step (T-5);
- an isolated step's own session is **resumed** (`resume`) when the same agent on the same
  PC ran it; the connector asks the agent for `session/resume` or `session/load`, as the
  agent offers, and rejects the turn before any provider contact if it can't;
- otherwise, and on that rejection, the session is **rebuilt**: a new isolated session gets
  the earlier exchange (each earlier turn's own prompt, answer and result) as text.

Pure but for reading the talk step, its prompt, the reviewed step's requirements and, for a
change set, module B's item changes between the head the review showed and the saved one.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.content.public.process import (
    TALK_CHANGES_PLACEHOLDER,
    TALK_REQUEST_PLACEHOLDER,
    AgentStepDefinition,
    TalkStepDefinition,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import AgentSessionKey, ChangeSetId
from dmw.kernel.refs import GitObjectId, SegmentRef, VersionRef
from dmw.threads.domain.entries import AnsweredTalk, HumanStepRequestedPayload
from dmw.threads.domain.instance_data_draft_lines import instance_data_draft_text
from dmw.threads.domain.path_corrections import CORRECT_RESULT_TOOL
from dmw.threads.domain.quote_occurrences import occurrence_at
from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
from dmw.threads.domain.turn_entries import (
    AnnotationSet,
    ChangeSetResult,
    InstanceDataSet,
    OutputKind,
    StepOutputPayload,
    TalkContinuation,
    TalkUse,
    TurnFinishedPayload,
    TurnRequestedPayload,
)
from dmw.threads.preparation.instruction_blocks import reviewed_instructions
from dmw.threads.preparation.rendering import structured_output_text
from dmw.threads.preparation.review_changes import change_set_changes, review_changes, span_of
from dmw.threads.preparation.step_drafts import talk_draft
from dmw.threads.preparation.turn_bodies import TurnBody
from dmw.threads.preparation.turn_policy import turn_agent_setup
from dmw.threads.protocol.turns import (
    AgentRoute,
    AgentSessionMode,
    AgentSessionRequest,
    InputBlock,
    InputPurpose,
    TurnOutcome,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content import ContentModule
    from dmw.content.public.corpus import CorpusDocument
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.domain.path_types import PathView
    from dmw.threads.domain.turn_entries import StructuredOutput
    from dmw.threads.preparation.instruction_blocks import StepInstructions
    from dmw.threads.preparation.review_changes import Span
    from dmw.threads.protocol.draft_messages import StepDraft
    from dmw.threads.protocol.turns import AgentSetupKind, TurnRoute

EARLIER_EXCHANGE: Final = "earlier_exchange@1"
"""The history method of a rebuilt talk, as `versions_used.history_preamble` names it."""
CORRECTION_LINE: Final = (
    f"A review waits for a person on a result an earlier step's agent made. If they ask you to "
    f"correct or change that result, call {CORRECT_RESULT_TOOL} with the numbers (#) of their "
    "messages that ask for it, and tell them so: after your answer, that agent gets those "
    "messages in its own session and submits a corrected result, "
    "which is checked and reviewed again. If they only ask a question, answer it."
)
"""The turn note's line of a reply that may hand a correction to the waiting review's talk."""


@dataclass(frozen=True, slots=True)
class TalkPlan:
    """What the person sends, checked by the action that asked for it."""

    talk_step: VersionRef
    review_entry: int
    earlier_request: int
    reviewed: StructuredOutput | None
    request: str
    rebuild: bool = False
    """The agent's own session could not be resumed: give it the earlier exchange."""

    @classmethod
    def retry_of(cls, talk: TalkUse, *, rebuild: bool = True) -> TalkPlan:
        """The same talk once more: rebuilt when its resume found no session (T-5) or the
        retry asks for DMW only; otherwise in its agent's session as any talk."""
        return cls(
            talk_step=VersionRef.parse(talk.talk_step),
            review_entry=talk.review_entry,
            earlier_request=talk.earlier_request,
            reviewed=talk.reviewed,
            request=talk.request,
            rebuild=rebuild,
        )


@dataclass(frozen=True, slots=True)
class EarlierTurn:
    """An agent step's turn as the log recorded it."""

    entry: int
    request: TurnRequestedPayload
    finished: TurnFinishedPayload | None
    output: StructuredOutput | None


def retried_talk(path: Sequence[ThreadEntry], request_entry: int) -> TalkPlan:
    """The talk of `request_entry` once more, rebuilt: its resume found no session (T-5)."""
    talk = earlier_turn(path, request_entry).request.talk
    if talk is None:
        raise DmwError(
            ErrorCode.THREAD_LOG_INVALID,
            "A talk retry names a turn that was no talk.",
            details={"entry_number": request_entry},
        )
    return TalkPlan.retry_of(talk)


def with_talk(
    path: Sequence[ThreadEntry], review: HumanStepRequestedPayload
) -> HumanStepRequestedPayload:
    """A review request as its talk stands (F105): it offers its talk only where an agent
    step made what it reviews, and a review renewed by a talk records that talk's request
    and the agent's answer, shown with the review (TR-B1b-04)."""
    request_entry = reviewed_agent_turn(path, review)
    if request_entry is None:
        response = {key: value for key, value in review.response.items() if key != "talk"}
        return review.model_copy(update={"response": response})
    made_by = earlier_turn(path, request_entry)
    talk = made_by.request.talk
    if talk is None:
        return review
    messages = made_by.finished.agent_messages if made_by.finished is not None else ()
    answered = AnsweredTalk(request=talk.request, answer=messages[-1] if messages else None)
    return review.model_copy(update={"answered_talk": answered})


def correctable_review(view: PathView, path: Sequence[ThreadEntry]) -> int | None:
    """The request entry of the waiting review whose talk a reply may hand a person's correction
    to (`path_corrections`): one that offers a talk with the one agent turn that made what it
    shows; `None` when no such review waits."""
    waiting = view.open_human_step
    review = _payload(path, waiting.request_entry) if waiting is not None else None
    if (
        waiting is None
        or not isinstance(review, HumanStepRequestedPayload)
        or not isinstance(review.response.get("talk"), str)
        or reviewed_agent_turn(path, review) is None
    ):
        return None
    return waiting.request_entry


def reviewed_agent_turn(
    path: Sequence[ThreadEntry], review: HumanStepRequestedPayload
) -> int | None:
    """The request entry of the agent turn a review's input derives from (F105, E2): the
    turn that made it, or, where tool steps (consolidate, check) stand between, the agent
    turn whose output those tool turns read, by the inputs each recorded. A person's answer
    or a fork point's output ends the trace. `None` when no agent turn made what the review
    shows, or more than one did: a talk is never sent to an agent chosen by guess. A talk from
    this review's step on that turn that ended with an answer only made no new result: it
    stands for the turn, so the renewed review shows its answer and the next talk continues its
    session (M8 F1). Another review of the same result shows no such talk."""
    reviewed = review.reviewed_input()
    if reviewed is None or reviewed.from_entry is None:
        return None
    payloads = {entry.number: entry.payload for entry in path}
    requests = {
        payload.turn_id: (entry.number, payload)
        for entry in path
        if isinstance(payload := entry.payload, TurnRequestedPayload | ToolTurnRequestedPayload)
    }
    agent_turns: set[int] = set()
    pending, seen = [reviewed.from_entry], set[int]()
    while pending:
        number = pending.pop()
        output = payloads.get(number)
        if number in seen or not isinstance(output, StepOutputPayload):
            continue
        seen.add(number)
        request_entry, request = requests.get(output.turn_id, (None, None))
        if isinstance(request, TurnRequestedPayload) and request_entry is not None:
            agent_turns.add(request_entry)
        elif isinstance(request, ToolTurnRequestedPayload):
            pending.extend(
                used.input_entry
                for used in request.versions_used.inputs
                if used.input_entry is not None
            )
    if len(agent_turns) != 1:
        return None
    latest = next(iter(agent_turns))
    for entry in path:
        talk = entry.payload.talk if isinstance(entry.payload, TurnRequestedPayload) else None
        if talk is not None and talk.earlier_request == latest:
            sent_from = _payload(path, talk.review_entry)
            ran = earlier_turn(path, entry.number).finished
            if (
                isinstance(sent_from, HumanStepRequestedPayload)
                and sent_from.step_key == review.step_key
                and ran is not None
                and ran.outcome is TurnOutcome.COMPLETED
                and ran.output_entry is None
            ):
                latest = entry.number
    return latest


async def talk_body(
    content: ContentModule,
    path: Sequence[ThreadEntry],
    talk: TalkPlan,
    *,
    route: TurnRoute,
    attached: str | None,
) -> TurnBody:
    """The reviewed step's tools, skills, output and limits, as its turn had them, with the
    talk step's prompt; `attached`, the Thread's connector now."""
    earlier = earlier_turn(path, talk.earlier_request)
    request = earlier.request
    if request.step is None:
        raise DmwError(ErrorCode.THREAD_LOG_INVALID, "A talk's earlier turn ran no step.")
    reviewed = VersionRef.parse(request.step)
    step = (await content.process_items.open_step(talk.talk_step)).definition
    reviewed_step = (await content.process_items.open_step(reviewed)).definition
    if not isinstance(step, TalkStepDefinition) or not isinstance(
        reviewed_step, AgentStepDefinition
    ):
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "A talk pairs a talk step with the agent step whose output was reviewed.",
            details={"field": "talk_step"},
        )
    prompt = VersionRef.parse(step.prompt)
    template = (await content.process_items.open_prompt(prompt)).template()
    text = template.render(
        {
            TALK_CHANGES_PLACEHOLDER: await _changes(content, path, talk),
            TALK_REQUEST_PLACEHOLDER: talk.request,
        }
    )
    continuation, session = _continuation(earlier, talk, route=route, attached=attached)
    history = (
        InputBlock(purpose=InputPurpose.HISTORY_PREAMBLE, text=earlier_exchange(path, earlier))
        if continuation is TalkContinuation.REBUILT
        else None
    )
    return TurnBody(
        prompt_block=InputBlock(purpose=InputPurpose.STEP_PROMPT, text=text),
        step=reviewed,
        prompt=prompt,
        placeholder_uses=(),
        input_entries=(talk.earlier_request, talk.review_entry),
        compaction=None,
        tools=request.tools,
        skills=request.skills,
        expected=request.expected_output,
        limits=request.limits,
        requirements=tuple(reviewed_step.requirements),
        isolated=False,
        item_tools=tuple(VersionRef.parse(tool) for tool in request.item_tools),
        history=history,
        session=session,
        instructions=_step_instructions(path, request),
        draft=await _draft(content, path, talk, earlier, attached),
        talk=TalkUse(
            talk_step=str(talk.talk_step),
            review_entry=talk.review_entry,
            earlier_request=talk.earlier_request,
            reviewed=talk.reviewed,
            request=talk.request,
            continuation=continuation,
        ),
    )


def _step_instructions(
    path: Sequence[ThreadEntry], request: TurnRequestedPayload
) -> StepInstructions | None:
    """The reviewed step's own instructions as a turn of it sent them. A talk sends them again
    only where its session opened fresh, so a talk that continued one is followed back, through
    the turn it reviewed, to the step's own turn."""
    found = reviewed_instructions(request)
    while found is None and request.talk is not None:
        request = earlier_turn(path, request.talk.earlier_request).request
        found = reviewed_instructions(request)
    return found


def planned_agent_setup(
    path: Sequence[ThreadEntry],
    thread_setup: AgentSetupKind,
    talk: TalkPlan | None,
    requested: AgentSetupKind,
) -> AgentSetupKind:
    """The setup a planned turn runs with, before its route is chosen (AP-6): a talk keeps its
    earlier turn's, which a resumed session was made with; DMW only wins."""
    setup = (
        thread_setup
        if talk is None
        else earlier_turn(path, talk.earlier_request).request.agent_setup
    )
    return turn_agent_setup(setup, requested)


def earlier_turn(path: Sequence[ThreadEntry], request_entry: int) -> EarlierTurn:
    request = _payload(path, request_entry)
    if not isinstance(request, TurnRequestedPayload):
        raise DmwError(
            ErrorCode.THREAD_LOG_INVALID,
            "A talk names an earlier turn the path does not hold.",
            details={"entry_number": request_entry},
        )
    finished = next(
        (
            entry.payload
            for entry in path
            if isinstance(entry.payload, TurnFinishedPayload)
            and entry.payload.turn_id == request.turn_id
        ),
        None,
    )
    output = (
        _payload(path, finished.output_entry)
        if finished is not None and finished.output_entry is not None
        else None
    )
    return EarlierTurn(
        entry=request_entry,
        request=request,
        finished=finished,
        output=output.output if isinstance(output, StepOutputPayload) else None,
    )


def earlier_exchange(path: Sequence[ThreadEntry], earlier: EarlierTurn) -> str:
    """The agent's earlier turns of this step, oldest first, as the session held them: each
    one's prompt, answer and submitted result. A rebuilt talk's own input already holds the
    exchange before it, so the chain stops there."""
    exchanges: list[str] = []
    turn: EarlierTurn | None = earlier
    while turn is not None:
        exchanges.append(_exchange(turn))
        talk = turn.request.talk
        resumed = talk is not None and talk.continuation is not TalkContinuation.REBUILT
        turn = earlier_turn(path, talk.earlier_request) if resumed and talk is not None else None
    return "Earlier in this session:\n\n" + "\n\n---\n\n".join(reversed(exchanges))


def _exchange(turn: EarlierTurn) -> str:
    # The run's instructions opened that session; the rebuilt one opens with them itself (F-4).
    given = "\n\n".join(
        block.text
        for block in turn.request.input
        if block.purpose not in {InputPurpose.TURN_NOTE, InputPurpose.AGENT_INSTRUCTIONS}
    )
    messages = turn.finished.agent_messages if turn.finished is not None else ()
    answer = messages[-1] if messages else "(no answer)"
    submitted = "(none)" if turn.output is None else structured_output_text(turn.output)
    return (
        f"You were given:\n{given}\n\nYour answer:\n{answer}\n\n"
        f"The result you submitted:\n{submitted}"
    )


async def _changes(content: ContentModule, path: Sequence[ThreadEntry], talk: TalkPlan) -> str:
    """What the person changed in what the review showed (E2): a change set's commits saved
    since the head it showed, item by item, or an edited result against the shown one."""
    review = _payload(path, talk.review_entry)
    reviewed_input = (
        review.reviewed_input() if isinstance(review, HumanStepRequestedPayload) else None
    )
    shown = reviewed_input.value if reviewed_input is not None else None
    saved = talk.reviewed
    if (
        isinstance(shown, ChangeSetResult)
        and isinstance(saved, ChangeSetResult)
        and saved.collection == "project_content"
        and saved.head != shown.head
    ):
        items = await content.project_change_sets.changes_between(
            ChangeSetId.parse(saved.change_set_id),
            since=GitObjectId.parse(shown.head),
            until=GitObjectId.parse(saved.head),
        )
        return change_set_changes(saved, items)
    return review_changes(shown, saved, await _occurrences(content, shown, saved))


async def _draft(
    content: ContentModule,
    path: Sequence[ThreadEntry],
    talk: TalkPlan,
    earlier: EarlierTurn,
    attached: str | None,
) -> StepDraft | None:
    """The talk's draft, started with the result it is about: the reviewer's edited one, else
    the one the review showed, else the earlier turn's own; `attached`, the connector that
    runs the talk."""
    request = earlier.request
    if request.expected_output.kind is not OutputKind.INSTANCE_DATA:
        return None
    review = _payload(path, talk.review_entry)
    shown = review.reviewed_input() if isinstance(review, HumanStepRequestedPayload) else None
    result = next(
        (
            output
            for output in (talk.reviewed, shown.value if shown else None, earlier.output)
            if isinstance(output, InstanceDataSet)
        ),
        None,
    )
    start = (
        None
        if result is None
        else instance_data_draft_text(result, await _occurrences(content, result))
    )
    return talk_draft(path, request.step_key, request.expected_output, start, attached)


async def _occurrences(
    content: ContentModule, *outputs: StructuredOutput | None
) -> dict[Span, int]:
    """Each mark's or span's quote occurrence in its segment, as the agent names it when it
    submits it, read from the exact document versions they anchor to."""
    documents: dict[VersionRef, CorpusDocument] = {}
    found: dict[Span, int] = {}
    for span, quote in (pair for output in outputs for pair in _quoted_spans(output)):
        segment_ref = SegmentRef.parse(span[0])
        if segment_ref.document not in documents:
            opened = await content.corpora.open_document(segment_ref.document)
            documents[segment_ref.document] = opened.document
        document = documents[segment_ref.document]
        segment = document.root_segment.descendant(segment_ref.segment_path)
        if segment is None:
            continue
        occurrence = occurrence_at(document.text_of(segment), quote, span[1] - segment.start)
        if occurrence is not None:
            found[span] = occurrence
    return found


def _quoted_spans(output: StructuredOutput | None) -> list[tuple[Span, str]]:
    """An output's annotation marks or instance-data evidence, each with its quote."""
    if isinstance(output, AnnotationSet):
        return [(span_of(annotation), annotation.quote) for annotation in output.annotations]
    if isinstance(output, InstanceDataSet):
        return [
            ((span.segment, span.start, span.end), span.quote)
            for statement in output.statements
            for span in statement.evidence
        ]
    return []


def _continuation(
    earlier: EarlierTurn, talk: TalkPlan, *, route: TurnRoute, attached: str | None
) -> tuple[TalkContinuation, AgentSessionRequest | None]:
    session = earlier.request.session
    if session.mode in {AgentSessionMode.CONTINUE, AgentSessionMode.FRESH}:
        return TalkContinuation.THREAD, None
    if not talk.rebuild and _resumable(earlier, route, attached):
        return TalkContinuation.RESUMED, AgentSessionRequest(
            mode=AgentSessionMode.RESUME, key=str(AgentSessionKey.generate()), resumes=session.key
        )
    return TalkContinuation.REBUILT, AgentSessionRequest(
        mode=AgentSessionMode.ISOLATED, key=str(AgentSessionKey.generate())
    )


def _resumable(earlier: EarlierTurn, route: TurnRoute, attached: str | None) -> bool:
    """Only an agent keeps a session of its own, on the PC that ran it, for the same agent;
    an API-key route's history lived in memory and ended with its isolated turn."""
    ran = earlier.finished
    return (
        ran is not None
        and ran.session_use is not None
        and ran.connector_id is not None
        and ran.connector_id == attached
        and isinstance(route, AgentRoute)
        and isinstance(earlier.request.route, AgentRoute)
        and route.agent_id == earlier.request.route.agent_id
    )


def _payload(path: Sequence[ThreadEntry], number: int) -> object:
    return next((entry.payload for entry in path if entry.number == number), None)
