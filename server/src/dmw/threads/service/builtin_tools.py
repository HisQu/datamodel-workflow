"""Built-in tools: tool turns the server runs itself (processes.md P-3, ADR-0015).

A built-in tool turn is queued like any turn but never sent to a connector. The runner
calls `run_queued` after each round: it claims the Thread's queued built-in turn (moving
its record to `dispatched`, so two tasks never both run it), runs the tool inside the
module that owns the data, and records the result like a connector's.

`builtin:run_checks@1` checks the head of the change set its input names with module B's
check run (SHACL shapes, competency questions, consistency and unsatisfiable classes,
through D's check contract), and outputs the report as a `check_report`.

The memory cleanup's four tools (`builtin:flag_unused_memories@1` and its siblings,
memory.md MEM-6) run in the Thread's project through `MemoryCleanupTools`.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Final, final

from dmw.content import BuiltinToolRef, ValueKind
from dmw.kernel.errors import DmwError, ErrorCode, to_dmw_error
from dmw.kernel.ids import ChangeSetId
from dmw.kernel.structured_logging import log_fields
from dmw.threads.connector_hub.protocol.tool_turns import ToolValue, tool_value_digest
from dmw.threads.connector_hub.protocol.turns import ProviderContact, TurnOutcome
from dmw.threads.connector_hub.protocol.values import format_timestamp
from dmw.threads.domain.lifecycles import TurnEvent, TurnState
from dmw.threads.domain.tool_turn_entries import ToolRuntimeUsed, ToolTurnRequestedPayload
from dmw.threads.preparation.batch_catalogue import BATCH_TOOLS
from dmw.threads.preparation.catalogue import (
    CHECK_REPORT_OUTPUT,
    CHECKED_CHANGE_SET_INPUT,
    RUN_CHECKS,
)
from dmw.threads.service.batch_tools import BatchTools
from dmw.threads.service.memory_cleanup_tools import MemoryCleanupTools, is_cleanup_tool
from dmw.threads.service.tool_turn_results import ToolRunOutcome
from dmw.threads.service.turn_results import EMPTY_USAGE

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import datetime

    from pydantic import JsonValue

    from dmw.content import CheckRun, ContentModule
    from dmw.kernel.checks import CheckResult
    from dmw.kernel.ids import ThreadId
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.persistence.turns import TurnRecord
    from dmw.threads.service.tool_turn_results import ToolTurnResults
    from dmw.threads.source_inputs.service import SourceInputs

_logger: Final = logging.getLogger(__name__)


@final
class BuiltinToolRunner:
    __slots__ = (
        "_batch",
        "_content",
        "_memory_cleanup",
        "_now",
        "_results",
        "_server_version",
        "_storage",
    )

    def __init__(  # noqa: PLR0913 - explicit runner dependencies
        self,
        *,
        storage: ThreadsStorage,
        source_inputs: SourceInputs,
        content: ContentModule,
        results: ToolTurnResults,
        server_version: str,
        now: Callable[[], datetime],
    ) -> None:
        self._batch = BatchTools(content, storage, source_inputs)
        self._storage = storage
        self._content = content
        self._results = results
        self._server_version = server_version
        self._now = now
        self._memory_cleanup: MemoryCleanupTools | None = None

    def connect_memory_cleanup(self, tools: MemoryCleanupTools) -> None:
        """Connected after the memories are built: they read Thread entries."""
        self._memory_cleanup = tools

    async def run_queued(self, thread_id: ThreadId) -> bool:
        for turn in await self._storage.turns.list_of_thread(thread_id, [TurnState.QUEUED]):
            if not turn.runs_on_server:
                continue
            claimed = await self._storage.turns.transition(
                turn,
                TurnEvent.DISPATCH,
                now=self._now(),
                changes={"dispatched_at": self._now()},
            )
            if claimed is None:
                return False
            await self._run(claimed)
            return True
        return False

    async def _run(self, turn: TurnRecord) -> None:
        started = self._now()
        try:
            request = await self._request(turn)
            outputs = await self._outputs(turn, request)
        except DmwError as error:
            await self._results.fail(turn, error, provider_contact=ProviderContact.NONE)
            return
        except Exception as error:
            _logger.exception("A built-in tool failed", extra=log_fields(turn_id=str(turn.turn_id)))
            await self._results.fail(
                turn, to_dmw_error(error), provider_contact=ProviderContact.NONE
            )
            return
        await self._results.record(
            turn,
            ToolRunOutcome(
                outcome=TurnOutcome.COMPLETED,
                outputs=outputs,
                runtime=ToolRuntimeUsed(
                    runtime="built_in", version=self._server_version, sdk_version=None
                ),
                memoized=False,
                usage=EMPTY_USAGE,
                provider_contact=ProviderContact.NONE,
                problem=None,
                connector_id=None,
                input_files={},
                started_at=format_timestamp(started),
                finished_at=format_timestamp(self._now()),
                reported_by="server",
            ),
        )

    async def _outputs(
        self, turn: TurnRecord, request: ToolTurnRequestedPayload
    ) -> dict[str, ToolValue]:
        tool = BuiltinToolRef.parse(request.run.tool)
        if tool in BATCH_TOOLS:
            return await self._batch.run(tool, turn.thread_id, request)
        if is_cleanup_tool(tool) and self._memory_cleanup is not None:
            thread = await self._storage.threads.find(turn.thread_id)
            if thread is None:
                raise DmwError(ErrorCode.THREAD_LOG_INVALID, "A tool turn's Thread is missing.")
            return await self._memory_cleanup.run(
                tool, thread.project_id, request.run.parameters, actor=turn.host
            )
        if tool != RUN_CHECKS:
            raise DmwError(
                ErrorCode.TOOL_RUNTIME_UNAVAILABLE,
                "This server has no such built-in tool.",
                details={"tool": request.run.tool},
            )
        checked = request.run.inputs.get(CHECKED_CHANGE_SET_INPUT)
        change_set_id = (
            checked.value.get("change_set_id")
            if checked is not None and isinstance(checked.value, dict)
            else None
        )
        if not isinstance(change_set_id, str):
            raise DmwError(
                ErrorCode.OUTPUT_INVALID,
                "run_checks needs the change set to check.",
                details={"input": CHECKED_CHANGE_SET_INPUT},
            )
        run = await self._content.project_change_sets.run_checks(ChangeSetId.parse(change_set_id))
        report = check_report_value(run)
        return {
            CHECK_REPORT_OUTPUT: ToolValue(
                kind=ValueKind.CHECK_REPORT, value=report, digest=tool_value_digest(report)
            )
        }

    async def _request(self, turn: TurnRecord) -> ToolTurnRequestedPayload:
        stored = await self._storage.entries.find(turn.thread_id, turn.request_entry)
        payload = stored.entry().payload if stored is not None else None
        if not isinstance(payload, ToolTurnRequestedPayload):
            raise DmwError(ErrorCode.THREAD_LOG_INVALID, "A tool turn's request entry is missing.")
        return payload


def check_report_value(run: CheckRun) -> JsonValue:
    """A check run as a `check_report` value: overall status, what was checked, and each
    result with its findings; the process graph's results apart, when it was checked
    (process-governance.md PG-3)."""
    report = run.report
    value: dict[str, JsonValue] = {
        "status": run.status.value,
        "change_set_id": str(run.change_set_id),
        "check_run_id": str(run.check_run_id),
        "version": str(run.version),
        "engine": report.engine,
        "asserted_triple_count": report.asserted_triple_count,
        "inferred_triple_count": report.inferred_triple_count,
        "results": [_result_value(result) for result in report.results],
    }
    if run.process_report is not None:
        value["process_results"] = [_result_value(result) for result in run.process_report.results]
    return value


def _result_value(result: CheckResult) -> JsonValue:
    return {
        "check_id": result.check_id,
        "kind": result.kind.value,
        "status": result.status.value,
        "summary": result.summary,
        "cannot_run_reason": (result.cannot_run_reason.value if result.cannot_run_reason else None),
        "finding_count": result.finding_count,
        "findings": [
            {
                "message": finding.message,
                "severity": finding.severity.value,
                "focus": finding.focus,
                "rule": finding.rule,
            }
            for finding in result.findings
        ],
    }
