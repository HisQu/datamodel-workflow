"""What the MCP endpoint asks of module C (mcp-endpoint.md, Handling one tool call).

- The Thread's open turn must be `running` and belong to the token's agent session
  (`no_active_turn`). A call from that session while the turn is still `dispatched` is
  its acceptance, as a `turn.finished` would be: the connector starts the agent as it
  sends `turn.accepted`, which the hub may store after the agent's first call arrives.
  The tool must be one of the turn's DMW tools (`tool_not_allowed`); the turn must have
  made fewer calls than allowed (`tool_call_limit_exceeded`), and its token fewer than
  allowed in the last minute (`rate_limited`).
- Every call becomes one `tool_call` entry with what its recording rule keeps.
- A valid structured submission becomes a `step_output` entry. Annotations are anchored
  by quote and occurrence to half-open code-point offsets; those that anchor are recorded,
  added to what the turn recorded before, and every bad item comes back with its index and
  reason, so the agent repairs it alone (TB3-03); with none that anchors, nothing is
  recorded (`output_invalid`). Instance data is checked all or nothing (K-9).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import timedelta
from typing import TYPE_CHECKING, Final, final

from dmw.content.public.process import AgentStepDefinition, proposed_item_kinds
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import TurnId
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.kernel.sliding_windows import SlidingWindows
from dmw.threads.domain.entries import AgentAuthor
from dmw.threads.domain.lifecycles import TurnState
from dmw.threads.domain.path_corrections import CORRECT_RESULT_TOOL
from dmw.threads.domain.turn_entries import (
    AnnotationSet,
    ChangeSetResult,
    InstanceDataSet,
    OutputKind,
    StepOutputPayload,
    ToolCallLine,
    ToolCallPayload,
    TurnRequestedPayload,
)
from dmw.threads.preparation.given_tools import RUN_TOOL
from dmw.threads.preparation.step_catalogue.catalogue import READ_REACH, step_dmw_tools
from dmw.threads.preparation.turn_policy import SAVE_MEMORY_TOOL
from dmw.threads.services.output_checks.annotations import anchor_annotations, span_key
from dmw.threads.services.output_checks.instance_data_submission import (
    StatementDraft,
    anchored_evidence,
    model_problems,
    recorded_statements,
)
from dmw.threads.services.output_checks.selection_anchoring import (
    anchored_documents,
    selection_anchors,
    subject_scope,
)
from dmw.threads.services.thread_log.log import DecidedEntry, EntryDraft
from dmw.threads.services.tool_turns.tool_problems import tool_problem_summary

if TYPE_CHECKING:
    from collections.abc import Sequence

    from pydantic import JsonValue

    from dmw.kernel.ids import AgentSessionKey, ThreadId
    from dmw.threads.domain.turn_entries import Annotation
    from dmw.threads.domain.turn_record import TurnRecord
    from dmw.threads.persistence.thread_records import ThreadRecord
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.output_checks.annotations import AnnotationDraft

TOOL_CALL_KIND: Final = "tool_call"
STEP_OUTPUT_KIND: Final = "step_output"
_GAINED_LATER: Final = (RUN_TOOL, SAVE_MEMORY_TOOL, CORRECT_RESULT_TOOL)
"""Tools a later turn of the session may gain, listed at once: an agent lists tools once."""


@dataclass(frozen=True, slots=True)
class ActiveTurn:
    turn: TurnRecord
    request: TurnRequestedPayload


@dataclass(frozen=True, slots=True, kw_only=True)
class ToolCallRecord:
    tool: str
    arguments: dict[str, JsonValue]
    outcome: str
    result_summary: dict[str, JsonValue]
    references_read: tuple[str, ...]
    started_at: str
    duration_milliseconds: int
    problem: DmwError | None = None
    summary: ToolCallLine | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class RecordedAnnotations:
    """What one annotation submission recorded."""

    output: AnnotationSet
    """The turn's annotation output after it."""
    entry: int
    added: int
    """How many of the submission's drafts were recorded."""
    refused: tuple[JsonValue, ...]
    """The drafts that weren't, each `{index, reason}`."""


@dataclass(frozen=True, slots=True)
class SessionTools:
    """What an agent session may call, for `tools/list`."""

    tools: tuple[str, ...]
    item_kinds: frozenset[str]
    """The item kinds its turns may propose changes to."""


@final
class ToolSupport:
    __slots__ = (
        "_calls_per_minute",
        "_context",
        "_maximum_annotations",
        "_maximum_calls",
        "_token_calls",
    )

    def __init__(
        self,
        context: ServiceContext,
        *,
        maximum_calls_per_turn: int,
        calls_per_minute_per_token: int,
        maximum_annotations: int,
    ) -> None:
        self._context = context
        self._maximum_calls = maximum_calls_per_turn
        self._calls_per_minute = calls_per_minute_per_token
        self._token_calls = SlidingWindows(timedelta(minutes=1))
        self._maximum_annotations = maximum_annotations

    async def active_turn(self, thread_id: ThreadId, session_key: AgentSessionKey) -> ActiveTurn:
        """The Thread's open turn, if it is running in this agent session; a turn still
        `dispatched` to it is accepted by this call."""
        active = await self._open_turn_of_session(thread_id, session_key)
        if active is not None and active.turn.state is TurnState.DISPATCHED:
            active = await self._accepted_by_call(active)
        if active is None or active.turn.state is not TurnState.RUNNING:
            raise DmwError(
                ErrorCode.NO_ACTIVE_TURN,
                "No turn of this agent session is running in the Thread now.",
            )
        return active

    async def _accepted_by_call(self, active: ActiveTurn) -> ActiveTurn | None:
        """The turn as this call left it: accepted now, or moved by another task first (the
        hub's `turn.accepted`, a rejection, a cancel), whichever state that is."""
        turn = await self._context.require_hub().accept_turn(active.turn)
        if turn is None:
            turn = await self._context.storage.turns.find(active.turn.turn_id)
        return ActiveTurn(turn=turn, request=active.request) if turn is not None else None

    async def _open_turn_of_session(
        self, thread_id: ThreadId, session_key: AgentSessionKey
    ) -> ActiveTurn | None:
        storage = self._context.storage
        thread = await storage.threads.find(thread_id)
        turn = (
            await storage.turns.find(TurnId(thread.open_turn_id))
            if thread is not None and thread.open_turn_id is not None
            else None
        )
        if turn is None or turn.state.is_final or turn.session_key != session_key:
            return None
        request = await storage.entries.find(thread_id, turn.request_entry)
        payload = request.entry().payload if request is not None else None
        if not isinstance(payload, TurnRequestedPayload):
            raise DmwError(ErrorCode.THREAD_LOG_INVALID, "A turn's request entry is missing.")
        return ActiveTurn(turn=turn, request=payload)

    async def check_tool(self, active: ActiveTurn, tool: str, token_id: str) -> None:
        if tool not in active.request.tools.dmw:
            raise DmwError(
                ErrorCode.TOOL_NOT_ALLOWED,
                f"The tool {tool} is not allowed in this turn.",
                details={"tool": tool, "allowed": list(active.request.tools.dmw)},
            )
        calls = await self._context.storage.entries.count_of_turn(
            active.turn.turn_id, TOOL_CALL_KIND
        )
        if calls >= self._maximum_calls:
            raise DmwError(
                ErrorCode.TOOL_CALL_LIMIT_EXCEEDED,
                "This turn has made as many tool calls as it may.",
                details={"setting": "threads.mcp_endpoint.maximum_tool_calls_per_turn"},
            )
        now = self._context.now()
        if self._token_calls.recent(token_id, now) >= self._calls_per_minute:
            raise DmwError(ErrorCode.RATE_LIMITED, "Too many tool calls in the last minute.")
        self._token_calls.count(token_id, now)

    async def session_tools(
        self, thread_id: ThreadId, session_key: AgentSessionKey
    ) -> SessionTools:
        """For `tools/list`: an isolated session's step tools and item kinds; otherwise the
        Run's reads (T-3a), every tool and item kind its Workflow steps and reply settings
        allow, and `run_tool` and `save_memory`, which later turns may gain while the agent
        lists tools only once. Each turn's effective tools still decide which calls may run."""
        session = await self._context.storage.sessions.find(session_key)
        if session is not None and session.isolated:
            open_turn = await self._open_turn_of_session(thread_id, session_key)
            if open_turn is None:
                return SessionTools(tools=(), item_kinds=frozenset())
            return SessionTools(
                tools=tuple(open_turn.request.tools.dmw),
                item_kinds=frozenset(open_turn.request.expected_output.allowed_item_kinds),
            )
        loaded = await self._context.runner.load(thread_id)
        settings = loaded.view.settings
        tools = {*settings.reply_tools.dmw, *READ_REACH, *_GAINED_LATER}
        item_kinds = set(settings.reply_item_kinds)
        if loaded.outline is not None:
            for step in loaded.outline.steps:
                opened = await self._context.content.process_items.open_step(step.step)
                if isinstance(opened.definition, AgentStepDefinition):
                    tools.update(step_dmw_tools(opened.definition))
                    item_kinds.update(kind.value for kind in proposed_item_kinds(opened.definition))
        return SessionTools(tools=tuple(sorted(tools)), item_kinds=frozenset(item_kinds))

    async def record_tool_call(self, active: ActiveTurn, record: ToolCallRecord) -> int:
        return await self._append(
            active,
            ToolCallPayload(
                kind="tool_call",
                turn_id=str(active.turn.turn_id),
                tool=record.tool,
                arguments=record.arguments,
                outcome=record.outcome,
                result_summary=(
                    tool_problem_summary(record.problem, self._context.screening)
                    if record.problem is not None
                    else record.result_summary
                ),
                references_read=record.references_read,
                started_at=record.started_at,
                duration_milliseconds=record.duration_milliseconds,
                summary=record.summary,
            ),
            key=f"tool-call:{active.turn.turn_id}:{uuid.uuid4()}",
        )

    async def submit_annotations(
        self,
        active: ActiveTurn,
        drafts: Sequence[AnnotationDraft],
        *,
        document: VersionRef | None,
    ) -> RecordedAnnotations:
        """Check and anchor a submission, and record the drafts that anchor (TB3-03): added
        to what this turn recorded for the same document and label list, a span with the
        same label replaced, never doubled. Nothing is recorded when no draft anchors."""
        expected = active.request.expected_output
        if expected.kind is not OutputKind.ANNOTATIONS or expected.label_list is None:
            raise DmwError(
                ErrorCode.TOOL_NOT_ALLOWED,
                "This turn's step does not ask for annotations.",
                details={"tool": "submit_annotations"},
            )
        target = document or (
            VersionRef.parse(expected.document) if expected.document is not None else None
        )
        if target is None:
            raise _invalid([{"index": None, "reason": "The Thread binds no subject document."}])
        scope = subject_scope(active.request.versions_used)
        if scope is not None and target != scope.document:
            raise _invalid(
                [{"index": None, "reason": "The document differs from the subject segment."}]
            )
        if len(drafts) > self._maximum_annotations:
            raise _invalid(
                [{"index": None, "reason": f"At most {self._maximum_annotations} annotations."}]
            )
        content = self._context.content
        sources = await selection_anchors(content, active.request.versions_used, target)
        labels = (
            await content.process_items.open_label_list(VersionRef.parse(expected.label_list))
        ).label_keys()
        annotations, problems = anchor_annotations(
            next(iter(sources.documents.values())),
            sources.default,
            drafts,
            labels,
            scope=scope,
            sources=sources,
        )
        # An empty submission is a result too (no span fits the labels); only drafts that were
        # all refused record nothing (Sol S5).
        if problems and not annotations:
            raise _invalid(problems)
        navigation = (expected.document if sources.selection else None) or str(target)
        label_list = expected.label_list
        key = f"step-output:{active.turn.turn_id}:{uuid.uuid4()}"

        async def merged() -> DecidedEntry:
            # Decided on the log as read: if another submission of the turn lands first, the
            # append fails and this merge is made again on top of it (Sol S2).
            thread = await self._thread_of(active)
            based_on = await self._context.log.last_number(thread)
            recorded = {
                span_key(annotation): annotation
                for annotation in (
                    *await self._turn_annotations(active, navigation, label_list),
                    *annotations,
                )
            }
            if len(recorded) > self._maximum_annotations:
                raise _invalid(
                    [{"index": None, "reason": f"At most {self._maximum_annotations} annotations."}]
                )
            output = AnnotationSet(
                output_kind="annotations",
                document=navigation,
                documents=anchored_documents(
                    [item.segment for item in recorded.values()], navigation
                ),
                label_list=label_list,
                annotations=tuple(recorded.values()),
            )
            payload = StepOutputPayload(
                kind="step_output", turn_id=str(active.turn.turn_id), part="result", output=output
            )
            return DecidedEntry(
                thread=thread, draft=self._draft(active, payload, key=key), based_on=based_on
            )

        appended = await self._context.log.append_decided(merged)
        entry = appended.entry if appended is not None else None
        if (
            entry is None
            or not isinstance(entry.payload, StepOutputPayload)
            or not isinstance(entry.payload.output, AnnotationSet)
        ):
            raise DmwError(ErrorCode.THREAD_LOG_INVALID, "The annotation output wasn't recorded.")
        return RecordedAnnotations(
            output=entry.payload.output,
            entry=entry.number,
            added=len(annotations),
            refused=tuple(problems),
        )

    async def _turn_annotations(
        self, active: ActiveTurn, navigation: str, label_list: str
    ) -> tuple[Annotation, ...]:
        """What this turn recorded for the same document and label list, which a later
        submission adds to; another turn's output, or another document's, is not added to."""
        stored = await self._context.storage.entries.last_of_turn(
            active.turn.turn_id, STEP_OUTPUT_KIND
        )
        payload = stored.entry().payload if stored is not None else None
        if (
            not isinstance(payload, StepOutputPayload)
            or not isinstance(payload.output, AnnotationSet)
            or payload.output.document != navigation
            or payload.output.label_list != label_list
        ):
            return ()
        return payload.output.annotations

    async def submit_instance_data(
        self,
        active: ActiveTurn,
        drafts: Sequence[StatementDraft],
        *,
        prefixes: str,
        document: VersionRef | None,
    ) -> tuple[InstanceDataSet, int]:
        """Check, anchor and record instance data (K-9): all or nothing, every problem listed."""
        expected = active.request.expected_output
        if expected.kind is not OutputKind.INSTANCE_DATA:
            raise DmwError(
                ErrorCode.TOOL_NOT_ALLOWED,
                "This turn's step does not ask for instance data.",
                details={"tool": "submit_instance_data"},
            )
        target = document or (
            VersionRef.parse(expected.document) if expected.document is not None else None
        )
        if target is None:
            raise _invalid([{"index": None, "reason": "The Thread binds no subject document."}])
        scope = subject_scope(active.request.versions_used)
        if scope is not None and target != scope.document:
            raise _invalid(
                [{"index": None, "reason": "The document differs from the subject segment."}]
            )
        if not drafts or len(drafts) > self._maximum_annotations:
            raise _invalid(
                [
                    {
                        "index": None,
                        "reason": f"Between 1 and {self._maximum_annotations} statements.",
                    }
                ]
            )
        content = self._context.content
        sources = await selection_anchors(content, active.request.versions_used, target)
        evidence, problems = anchored_evidence(
            next(iter(sources.documents.values())),
            sources.default,
            drafts,
            scope=scope,
            sources=sources,
        )
        model = CollectionVersionRef.parse(active.request.versions_used.content_version)
        checked = await content.instance_data.check(
            model, prefixes=prefixes, statements=[draft.turtle for draft in drafts]
        )
        problems.extend(model_problems(checked))
        if problems:
            raise _invalid(problems)
        navigation = (expected.document if sources.selection else None) or str(target)
        output = InstanceDataSet(
            output_kind="instance_data",
            document=navigation,
            documents=anchored_documents(
                [span.segment for spans in evidence for span in spans],
                navigation,
            ),
            model=str(model),
            statements=recorded_statements(drafts, evidence, checked),
        )
        number = await self._append(
            active,
            StepOutputPayload(
                kind="step_output", turn_id=str(active.turn.turn_id), part="result", output=output
            ),
            key=f"step-output:{active.turn.turn_id}:{uuid.uuid4()}",
        )
        return output, number

    async def change_set_opened_here(self, thread_id: ThreadId, change_set_id: str) -> bool:
        """Whether a `propose_change_set` call on this Thread's path opened it."""
        loaded = await self._context.runner.load(thread_id)
        return any(
            isinstance(entry.payload, ToolCallPayload)
            and entry.payload.tool == "propose_change_set"
            and entry.payload.result_summary.get("change_set_id") == change_set_id
            for entry in loaded.path
        )

    async def record_change_set(self, active: ActiveTurn, change_set_id: str, head: str) -> int:
        """The latest successful proposal of a change-set step is its result (W-6)."""
        return await self._append(
            active,
            StepOutputPayload(
                kind="step_output",
                turn_id=str(active.turn.turn_id),
                part="result",
                output=ChangeSetResult(
                    output_kind="change_set", change_set_id=change_set_id, head=head
                ),
            ),
            key=f"step-output:{active.turn.turn_id}:{uuid.uuid4()}",
        )

    async def _append(
        self, active: ActiveTurn, payload: ToolCallPayload | StepOutputPayload, *, key: str
    ) -> int:
        thread = await self._thread_of(active)
        appended = await self._context.log.append(
            thread, self._draft(active, payload, key=key), expected_last=None
        )
        return appended.entry.number

    async def _thread_of(self, active: ActiveTurn) -> ThreadRecord:
        thread = await self._context.storage.threads.find(active.turn.thread_id)
        if thread is None:
            raise DmwError(ErrorCode.THREAD_LOG_INVALID, "A turn's Thread is missing.")
        return thread

    @staticmethod
    def _draft(
        active: ActiveTurn, payload: ToolCallPayload | StepOutputPayload, *, key: str
    ) -> EntryDraft:
        """An entry the turn's agent writes."""
        return EntryDraft(
            author=AgentAuthor(kind="agent", turn_id=str(active.turn.turn_id)),
            payload=payload,
            idempotency_key=key,
            turn_id=active.turn.turn_id,
        )


def _invalid(problems: list[JsonValue]) -> DmwError:
    return DmwError(
        ErrorCode.OUTPUT_INVALID,
        "The submission is invalid; nothing was recorded. Correct the listed items.",
        details={"problems": problems},
    )
