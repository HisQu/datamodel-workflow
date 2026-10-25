"""What the MCP endpoint asks of module C (mcp-endpoint.md, Handling one tool call).

- The Thread's open turn must be `running` and belong to the token's agent session
  (`no_active_turn`); the tool must be one of the turn's DMW tools (`tool_not_allowed`);
  the turn must have made fewer calls than allowed (`tool_call_limit_exceeded`).
- Every call becomes one `tool_call` entry with what its recording rule keeps.
- A valid structured submission becomes a `step_output` entry. Annotations are checked
  all or nothing and anchored by quote and occurrence to half-open code-point offsets;
  a failure lists every bad item with its index and reason (`output_invalid`).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.content.public.process import AgentStepDefinition
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import TurnId
from dmw.kernel.refs import CollectionVersionRef, SegmentRef, VersionRef
from dmw.threads.domain.entries import AgentAuthor
from dmw.threads.domain.lifecycles import TurnState
from dmw.threads.domain.turn_entries import (
    Annotation,
    AnnotationSet,
    ChangeSetResult,
    InstanceDataSet,
    OutputKind,
    StepOutputPayload,
    ToolCallLine,
    ToolCallPayload,
    TurnRequestedPayload,
)
from dmw.threads.preparation.step_catalogue.catalogue import step_dmw_tools
from dmw.threads.services.mcp_calls.instance_data_submission import (
    StatementDraft,
    anchored_evidence,
    model_problems,
    recorded_statements,
)
from dmw.threads.services.mcp_calls.selection_anchoring import (
    anchored_documents,
    selection_anchors,
    subject_scope,
)
from dmw.threads.services.mcp_calls.span_anchoring import anchor_span
from dmw.threads.services.thread_log.log import EntryDraft
from dmw.threads.services.tool_turns.tool_problems import tool_problem_summary

if TYPE_CHECKING:
    from collections.abc import Sequence

    from pydantic import JsonValue

    from dmw.content.public.corpus import CorpusDocument
    from dmw.kernel.ids import AgentSessionKey, ThreadId
    from dmw.threads.persistence.turns import TurnRecord
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.mcp_calls.selection_anchoring import SelectionAnchors

TOOL_CALL_KIND: Final = "tool_call"
STEP_OUTPUT_KIND: Final = "step_output"


@dataclass(frozen=True, slots=True)
class ActiveTurn:
    turn: TurnRecord
    request: TurnRequestedPayload


@dataclass(frozen=True, slots=True)
class AnnotationDraft:
    """What an agent submits: a quote and its occurrence, never offsets."""

    segment_path: str
    quote: str
    occurrence: int
    label: str
    note: str
    document: str | None = None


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


@final
class ToolSupport:
    __slots__ = ("_context", "_maximum_annotations", "_maximum_calls")

    def __init__(
        self, context: ServiceContext, *, maximum_calls_per_turn: int, maximum_annotations: int
    ) -> None:
        self._context = context
        self._maximum_calls = maximum_calls_per_turn
        self._maximum_annotations = maximum_annotations

    async def active_turn(self, thread_id: ThreadId, session_key: AgentSessionKey) -> ActiveTurn:
        """The Thread's open turn, if it is running in this agent session."""
        active = await self._open_turn_of_session(thread_id, session_key)
        if active is None or active.turn.state is not TurnState.RUNNING:
            raise DmwError(
                ErrorCode.NO_ACTIVE_TURN,
                "No turn of this agent session is running in the Thread now.",
            )
        return active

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

    async def check_tool(self, active: ActiveTurn, tool: str) -> None:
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

    async def session_tools(self, thread_id: ThreadId, session_key: AgentSessionKey) -> list[str]:
        """For `tools/list`: an isolated session's step tools; otherwise every tool the
        Thread's Workflow steps and reply settings allow."""
        session = await self._context.storage.sessions.find(session_key)
        if session is not None and session.isolated:
            open_turn = await self._open_turn_of_session(thread_id, session_key)
            return list(open_turn.request.tools.dmw) if open_turn is not None else []
        loaded = await self._context.runner.load(thread_id)
        tools = set(loaded.view.settings.reply_tools.dmw)
        if loaded.outline is not None:
            for step in loaded.outline.steps:
                opened = await self._context.content.process_items.open_step(step.step)
                if isinstance(opened.definition, AgentStepDefinition):
                    tools.update(step_dmw_tools(opened.definition))
        return sorted(tools)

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
    ) -> tuple[AnnotationSet, int]:
        """Check, anchor and record a submission; the set and its entry number."""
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
        annotations, problems = _anchor(
            next(iter(sources.documents.values())),
            sources.default,
            drafts,
            labels,
            scope=scope,
            sources=sources,
        )
        if problems:
            raise _invalid(problems)
        navigation = (expected.document if sources.selection else None) or str(target)
        output = AnnotationSet(
            output_kind="annotations",
            document=navigation,
            documents=anchored_documents([item.segment for item in annotations], navigation),
            label_list=expected.label_list,
            annotations=tuple(annotations),
        )
        number = await self._append(
            active,
            StepOutputPayload(
                kind="step_output", turn_id=str(active.turn.turn_id), part="result", output=output
            ),
            key=f"step-output:{active.turn.turn_id}:{uuid.uuid4()}",
        )
        return output, number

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
        thread = await self._context.storage.threads.find(active.turn.thread_id)
        if thread is None:
            raise DmwError(ErrorCode.THREAD_LOG_INVALID, "A turn's Thread is missing.")
        appended = await self._context.log.append(
            thread,
            EntryDraft(
                author=AgentAuthor(kind="agent", turn_id=str(active.turn.turn_id)),
                payload=payload,
                idempotency_key=key,
                turn_id=active.turn.turn_id,
            ),
            expected_last=None,
        )
        return appended.entry.number


def _anchor(  # noqa: PLR0913 - legacy helper with the selected-source resolver
    document: CorpusDocument,
    reference: VersionRef,
    drafts: Sequence[AnnotationDraft],
    labels: frozenset[str],
    *,
    scope: SegmentRef | None = None,
    sources: SelectionAnchors | None = None,
) -> tuple[list[Annotation], list[JsonValue]]:
    annotations: list[Annotation] = []
    problems: list[JsonValue] = []
    seen: set[tuple[str, int, int, str]] = set()
    for index, draft in enumerate(drafts):
        reason = _problem_of(draft, labels)
        if reason is None:
            anchored = (
                sources.anchor(
                    document=draft.document,
                    segment_path=draft.segment_path,
                    quote=draft.quote,
                    occurrence=draft.occurrence,
                )
                if sources is not None
                else anchor_span(
                    document,
                    reference,
                    segment_path=draft.segment_path,
                    quote=draft.quote,
                    occurrence=draft.occurrence,
                    scope=scope,
                )
            )
            if isinstance(anchored, str):
                reason = anchored
            elif (
                anchored.segment.partition("#")[0],
                anchored.start,
                anchored.end,
                draft.label,
            ) in seen:
                reason = "The same span already has this label."
            else:
                seen.add(
                    (anchored.segment.partition("#")[0], anchored.start, anchored.end, draft.label)
                )
                annotations.append(
                    Annotation(
                        segment=anchored.segment,
                        start=anchored.start,
                        end=anchored.end,
                        quote=draft.quote,
                        label=draft.label,
                        note=draft.note,
                    )
                )
        if reason is not None:
            problems.append({"index": index, "reason": reason})
    return annotations, problems


def _problem_of(draft: AnnotationDraft, labels: frozenset[str]) -> str | None:
    if draft.label not in labels:
        return f"'{draft.label}' is no label of the label list."
    if not draft.quote:
        return "The quote is empty."
    if draft.occurrence < 1:
        return "The occurrence counts from 1."
    return None


def _invalid(problems: list[JsonValue]) -> DmwError:
    return DmwError(
        ErrorCode.OUTPUT_INVALID,
        "The submission is invalid; nothing was recorded. Correct the listed items.",
        details={"problems": problems},
    )
