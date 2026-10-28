"""What the MCP endpoint's `run_tool` asks of module C (W2-6, processes.md P-5, P-10).

- The tool version must be one the turn may run (`item_tools`, frozen with the turn:
  its step's, its skills' and the ones its messages gave it); otherwise
  `tool_not_allowed`.
- The run is prepared as every tool run is: a reviewed version only (`tool_not_reviewed`),
  not withdrawn, the given values checked against the tool's header. It is recorded as a
  `tool_turn_requested` entry naming the agent turn (`called_in`), so it opens no turn of
  its own and moves no step, and runs on the Thread's connector like a tool step: the
  existing `turn.start`, journal, consent and result.
- The call answers with the recorded result, waiting at most the tool's timeout and
  `run_tool_start_seconds`; a run still open then is `tool_timed_out`, and its result
  still arrives in the Thread.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, final

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import TurnId
from dmw.threads.domain.tool_turn_entries import ToolTurnFinishedPayload, ToolTurnRequestedPayload
from dmw.threads.domain.turn_entries import StepOutputPayload, ToolValueOutput
from dmw.threads.protocol.turns import TurnKind, TurnOutcome

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

    from dmw.kernel.ids import ThreadId
    from dmw.kernel.refs import VersionRef
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.mcp_calls.mcp_tool_calls import ActiveTurn


@dataclass(frozen=True, slots=True, kw_only=True)
class ToolRunAnswer:
    """A finished run of a tool the agent asked for."""

    turn_id: TurnId
    tool_name: str
    request_entry: int
    finished_entry: int
    outputs: Mapping[str, ToolValueOutput]
    """Each declared output, by name."""


@final
class AgentToolRuns:
    __slots__ = ("_context", "_start_seconds")

    def __init__(self, context: ServiceContext, *, start_seconds: int) -> None:
        self._context = context
        self._start_seconds = start_seconds

    async def run(
        self,
        active: ActiveTurn,
        *,
        tool: VersionRef,
        parameters: Mapping[str, JsonValue],
        inputs: Mapping[str, JsonValue],
    ) -> ToolRunAnswer:
        """Run `tool` for the agent turn `active` and answer with its result; a run that
        failed, was refused on the PC or was not prepared raises its problem."""
        allowed = active.request.item_tools
        if str(tool) not in allowed:
            raise DmwError(
                ErrorCode.TOOL_NOT_ALLOWED,
                f"The tool {tool} is not one this turn may run.",
                details={"tool": str(tool), "allowed": list(allowed)},
            )
        context = self._context
        runner = context.runner
        thread_id = active.turn.thread_id
        loaded = await runner.load(thread_id)
        plan = runner.plan(
            loaded,
            turn_kind=TurnKind.STEP,
            step_key=None,
            covers=(),
            requested_by=None,
            input_values=inputs,
        )
        draft = await runner.tool_run_draft(
            loaded, plan, tool=tool, parameters=parameters, called_in=active.turn.turn_id
        )
        request = draft.payload
        if not isinstance(request, ToolTurnRequestedPayload) or request.run.limits is None:
            raise DmwError(ErrorCode.INTERNAL_ERROR, "A tool run was prepared without limits.")
        requested = await runner.record(loaded, draft)
        turn_id = TurnId.parse(plan.turn_id)
        await context.require_hub().dispatch_thread(thread_id)
        finished = await context.results.finished_entry(
            turn_id, within_seconds=request.run.limits.timeout_seconds + self._start_seconds
        )
        if finished is None:
            raise DmwError(
                ErrorCode.TOOL_TIMED_OUT,
                "The tool has not finished in time. Its result will appear in the Thread; "
                "read it there with read_thread_entries instead of running the tool again.",
                details={"turn_id": str(turn_id), "request_entry": requested.number},
            )
        result = await self._result(thread_id, finished)
        return ToolRunAnswer(
            turn_id=turn_id,
            tool_name=request.run.tool_name,
            request_entry=requested.number,
            finished_entry=finished,
            outputs=result,
        )

    async def _result(self, thread_id: ThreadId, finished: int) -> dict[str, ToolValueOutput]:
        """The recorded outputs of a completed run; the run's problem otherwise."""
        entries = self._context.storage.entries
        stored = await entries.find(thread_id, finished)
        result = stored.entry().payload if stored is not None else None
        if not isinstance(result, ToolTurnFinishedPayload):
            raise DmwError(ErrorCode.THREAD_LOG_INVALID, "A tool run's result entry is missing.")
        if result.outcome is not TurnOutcome.COMPLETED:
            if result.problem is None:
                raise DmwError(ErrorCode.TOOL_FAILED, "The tool run was cancelled.")
            raise result.problem.error(ErrorCode.TOOL_FAILED)
        outputs: dict[str, ToolValueOutput] = {}
        for number in result.output_entries:
            output = await entries.find(thread_id, number)
            payload = output.entry().payload if output is not None else None
            if isinstance(payload, StepOutputPayload) and isinstance(
                payload.output, ToolValueOutput
            ):
                outputs[payload.part] = payload.output
        return outputs
