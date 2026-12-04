"""A `tool_runs/2` result as the outcome the server records (tool-agnostic connector, §3.1).

The connector reports each output's value and digest, not its kind: the kinds are the run's
declaration, which this server applies here, so a new value kind never needs a connector
release. The outcome then goes through the same checks as every tool result
(`ToolTurnResults`). The SDK the connector reports having staged must be one this server sends:
a version its lock records, with exactly that version's files (attack A-14).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.public.process import ToolRuntime
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.threads.domain.tool_turn_entries import (
    ToolInputFile,
    ToolRunOutcome,
    ToolRuntimeUsed,
)
from dmw.threads.domain.turn_entries import RecordedProblem
from dmw.threads.protocol.tool_turns import ToolValue
from dmw.threads.protocol.turns import TurnOutcome
from dmw.threads.tool_runs.sdk_files import sdk_identity

if TYPE_CHECKING:
    from dmw.kernel.ids import ConnectorId
    from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
    from dmw.threads.protocol.tool_runs import ToolRunFinished
    from dmw.threads.screening import SecretScreening


def reported_run(
    result: ToolRunFinished,
    request: ToolTurnRequestedPayload,
    connector_id: ConnectorId,
    screening: SecretScreening,
) -> ToolRunOutcome:
    """The connector's report with the declared kinds applied; failed, with no outputs, when
    its outputs are not the declared ones or its SDK is not one this server sends."""
    report = result.run_report
    runtime = report.runtime
    outcome = ToolRunOutcome(
        outcome=result.outcome,
        outputs={},
        runtime=ToolRuntimeUsed(
            runtime=runtime.runtime.value,
            version=runtime.runtime_version,
            sdk_version=runtime.sdk_version,
            sdk_digest=runtime.sdk_digest,
            environment_digest=runtime.environment_digest,
            model=runtime.model,
        ),
        memoized=report.memoized,
        usage=report.usage,
        provider_contact=result.provider_contact,
        problem=RecordedProblem.of_reported(result.problem, screening)
        if result.problem is not None
        else None,
        connector_id=str(connector_id),
        started_at=result.started_at,
        finished_at=result.finished_at,
        reported_by="connector",
        input_files={
            name: ToolInputFile(path=file.path, sha256=file.sha256, size_bytes=file.size_bytes)
            for name, file in report.input_files.items()
        },
    )
    if result.outcome is not TurnOutcome.COMPLETED:
        # A failed or cancelled run keeps its own problem; nothing of it is recorded as output.
        return outcome
    suffix = ToolRuntime(runtime.runtime.value).file_suffix
    expected = sdk_identity(runtime.sdk_version, suffix)
    if expected is None or runtime.sdk_digest != expected:
        return _failed(
            outcome,
            DmwError(
                ErrorCode.TOOL_FAILED,
                "The connector reports a tool SDK this server did not send.",
                details={"reason": "sdk_mismatch", "sdk_version": runtime.sdk_version},
            ),
        )
    declared = request.run.outputs
    if set(report.outputs) != set(declared):
        difference = (
            f"Outputs {sorted(report.outputs)} differ from the declared {sorted(declared)}."
        )
        return _failed(
            outcome,
            DmwError(
                ErrorCode.TOOL_FAILED,
                "The tool's result does not match its declared outputs.",
                details={"problems": [difference]},
            ),
        )
    return outcome.model_copy(
        update={
            "outputs": {
                name: ToolValue(kind=declared[name], value=output.value, digest=output.digest)
                for name, output in report.outputs.items()
            }
        }
    )


def _failed(outcome: ToolRunOutcome, error: DmwError) -> ToolRunOutcome:
    return outcome.model_copy(
        update={
            "outcome": TurnOutcome.FAILED,
            "problem": RecordedProblem.of(error),
            "outputs": {},
        }
    )
