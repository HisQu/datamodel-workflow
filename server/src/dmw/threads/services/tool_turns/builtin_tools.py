"""Built-in tools: tool turns the server runs itself (processes.md P-3, ADR-0015).

A built-in tool turn is queued like any turn but never sent to a connector. The runner
calls `run_queued` after each round: it claims the Thread's queued built-in turn (moving
its record to `dispatched`, so two tasks never both run it), runs the tool inside the
module that owns the data, and records the result like a connector's.

`builtin:run_checks@1` checks the head of the change set its input names with module B's
check run (SHACL shapes, competency questions, consistency and unsatisfiable classes,
through D's check contract), and outputs the report as a `check_report`.

`builtin:merge_change_set@1` merges what a curator asked to merge in a review step
(`ChangeSetMerges`, ADR-0026-D2).

`builtin:release_dataset@1` and `builtin:export_release@1` release, and publish, what a
person confirmed in the review step of "Release the knowledge data" (`ReleaseEffects`).

After a stop, a turn the server was running is run again only where the effect's owner
says whether it happened (`recover`): the checks write only their run, module B's
recorded merge decision is its durable intent, and module D's release and publication are
idempotent by their own keys. Any other built-in turn is recorded as
interrupted; a person decides whether to run it again (ADR-0026-D5).

The memory cleanup's four tools (`builtin:flag_unused_memories@1` and its siblings,
memory.md MEM-6) run in the Thread's project through `MemoryCleanupTools`.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Final, final

from dmw.content.public.process import BuiltinToolRef, ValueKind
from dmw.kernel.errors import DmwError, ErrorCode, to_dmw_error
from dmw.kernel.ids import ChangeSetId
from dmw.kernel.structured_logging import log_fields
from dmw.threads.domain.lifecycles import TurnEvent, TurnState
from dmw.threads.domain.tool_turn_entries import ToolRuntimeUsed, ToolTurnRequestedPayload
from dmw.threads.domain.turn_entries import StepOutputPayload, ToolValueOutput
from dmw.threads.preparation.step_catalogue.batch_catalogue import BATCH_TOOLS
from dmw.threads.preparation.step_catalogue.catalogue import (
    CHECK_REPORT_OUTPUT,
    CHECKED_CHANGE_SET_INPUT,
    MERGE_CHANGE_SET,
    RUN_CHECKS,
)
from dmw.threads.preparation.step_catalogue.release_catalogue import RELEASE_TOOLS
from dmw.threads.protocol.tool_turns import ToolValue, tool_value_digest
from dmw.threads.protocol.turns import ProviderContact, TurnOutcome
from dmw.threads.protocol.values import format_timestamp
from dmw.threads.services.tool_turns.batch_tools import BatchTools
from dmw.threads.services.tool_turns.change_set_merges import ChangeSetMerges
from dmw.threads.services.tool_turns.memory_cleanup_tools import MemoryCleanupTools, is_cleanup_tool
from dmw.threads.services.tool_turns.release_effects import ReleaseEffects
from dmw.threads.services.tool_turns.tool_turn_results import (
    TOOL_OUTPUT_KEY_PREFIX,
    ToolRunOutcome,
    tool_turn_request,
)
from dmw.threads.services.turns.turn_results import EMPTY_USAGE

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import datetime

    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.content.public.project import CheckRun
    from dmw.kernel.checks import CheckResult
    from dmw.kernel.ids import ThreadId
    from dmw.threads.frozen_scopes.service import SourceInputs
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.persistence.turns import TurnRecord
    from dmw.threads.ports import ChangeSetCuration, ReleasePermission
    from dmw.threads.services.thread_log.log import ThreadLog
    from dmw.threads.services.tool_turns.release_effects import KnowledgeReleases
    from dmw.threads.services.tool_turns.tool_turn_results import ToolTurnResults

_logger: Final = logging.getLogger(__name__)

_RECONCILED_BY_OWNER: Final = frozenset({RUN_CHECKS, MERGE_CHANGE_SET, *RELEASE_TOOLS})
"""Built-in tools safe to run again after a stop: their owner reconciles the effect."""


@final
class BuiltinToolRunner:
    __slots__ = (
        "_batch",
        "_content",
        "_memory_cleanup",
        "_merges",
        "_now",
        "_releases",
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
        log: ThreadLog,
        curation: ChangeSetCuration | None,
        releases: KnowledgeReleases | None,
        release_permission: ReleasePermission | None,
        server_version: str,
        now: Callable[[], datetime],
    ) -> None:
        self._batch = BatchTools(content, storage, source_inputs)
        self._merges = ChangeSetMerges(content, storage, log, curation)
        self._releases = ReleaseEffects(storage, log, releases, release_permission)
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

    async def recover(self, turn: TurnRecord) -> None:
        """A built-in turn the server stopped while it ran (`dispatched`, no result): finished
        from its outputs if it recorded them all, run again if it recorded none and its
        effect's owner reconciles it, otherwise recorded as interrupted."""
        request = await tool_turn_request(self._storage, turn)
        recorded = await self._recorded_outputs(turn, request)
        if recorded is not None and len(recorded) == len(request.run.outputs):
            await self._completed(turn, recorded, started=self._now())
            return
        if not recorded and BuiltinToolRef.parse(request.run.tool) in _RECONCILED_BY_OWNER:
            await self._run(turn)
            return
        await self._results.fail(
            turn,
            DmwError(
                ErrorCode.TURN_INTERRUPTED,
                "The server stopped while this built-in tool ran, so whether its work was "
                "done is unknown. Check, then run the step again if it is needed.",
            ),
            provider_contact=ProviderContact.NONE,
        )

    async def _recorded_outputs(
        self, turn: TurnRecord, request: ToolTurnRequestedPayload
    ) -> dict[str, ToolValue] | None:
        """The outputs the turn recorded before a stop, by their own keys; `None` if none."""
        recorded: dict[str, ToolValue] = {}
        for name in request.run.outputs:
            stored = await self._storage.entries.find_by_key(
                turn.thread_id, f"{TOOL_OUTPUT_KEY_PREFIX}{turn.turn_id}:{name}"
            )
            payload = stored.entry().payload if stored is not None else None
            if isinstance(payload, StepOutputPayload) and isinstance(
                payload.output, ToolValueOutput
            ):
                output = payload.output
                recorded[name] = ToolValue(
                    kind=output.value_kind, value=output.value, digest=output.digest
                )
        return recorded or None

    async def _run(self, turn: TurnRecord) -> None:
        started = self._now()
        try:
            request = await tool_turn_request(self._storage, turn)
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
        await self._completed(turn, outputs, started=started)

    async def _completed(
        self, turn: TurnRecord, outputs: dict[str, ToolValue], *, started: datetime
    ) -> None:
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
        if tool == MERGE_CHANGE_SET:
            return await self._merges.run(turn, request)
        if tool in RELEASE_TOOLS:
            return await self._releases.run(tool, turn, request)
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
        "rule_set": (
            {"name": result.rule_set.name, "rules": list(result.rule_set.rules)}
            if result.rule_set is not None
            else None
        ),
    }
