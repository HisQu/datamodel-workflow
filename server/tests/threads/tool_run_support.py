"""A fake connector's side of a tool run (`tool_runs/2`), the one helper every server test uses:
what a `turn.start` asks for (its run, and the `request.json` the server wrote for the tool's
SDK), and the `turn.finished` a connector sends back. Output values carry no kind; the runtime
names the SDK by the digest of the files the server sent, which the server checks (design
A-14). Fictional data only."""

from __future__ import annotations

import hashlib
import json
from typing import TYPE_CHECKING, Final

from dmw.kernel.json_forms.rfc8785 import jcs_digest
from dmw.threads.protocol.tool_runs import TOOL_RUNS_V2_FEATURE, ToolRun, sdk_digest
from tests.support import at

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

    from tests.threads.connector_socket import FakeConnectorSocket

TOOL_RUNS: Final = TOOL_RUNS_V2_FEATURE
"""The feature a connector lists to get tool runs."""

NO_USAGE: Final[JsonValue] = {
    "records": [],
    "total": {
        "input_tokens": None,
        "output_tokens": None,
        "cached_input_tokens": None,
        "reasoning_tokens": None,
        "cost": None,
    },
}
"""A tool's usage when it calls no LLM or agent route."""


def run_of(start: object) -> ToolRun:
    """The run a tool run's `turn.start` payload carries."""
    return ToolRun.model_validate(at(start, "run"))


def request_of(start: object) -> dict[str, JsonValue]:
    """The `request.json` the server wrote for the tool's SDK (`dmw-tool-request/2`)."""
    document = json.loads(run_of(start).request.text)
    assert isinstance(document, dict)
    return document


def input_value(start: object, name: str) -> object:
    """An input's value as the server put it into `request.json`."""
    return at(request_of(start), "inputs", name, "value")


def runtime_of(
    start: object,
    *,
    runtime_version: str = "24.3.0",
    environment_digest: str | None = None,
    sdk: str | None = None,
) -> dict[str, JsonValue]:
    """The runtime identity a connector reports: the run's runtime and model, and the SDK it
    staged by version and by the digest of its files (or `sdk`, to report another)."""
    run = run_of(start)
    files = {
        file.name: f"sha256:{hashlib.sha256(file.text.encode('utf-8')).hexdigest()}"
        for file in run.sdk.files
    }
    runtime: dict[str, JsonValue] = {
        "runtime": run.runtime.value,
        "runtime_version": runtime_version,
        "sdk_version": run.sdk.version,
        "sdk_digest": sdk if sdk is not None else sdk_digest(files),
    }
    if environment_digest is not None:
        runtime["environment_digest"] = environment_digest
    if run.model is not None:
        runtime["model"] = run.model.model_dump(mode="json")
    return runtime


def run_finished(
    start: object,
    outputs: Mapping[str, JsonValue],
    *,
    runtime: JsonValue = None,
    outcome: str = "completed",
    problem: JsonValue = None,
    input_files: Mapping[str, JsonValue] | None = None,
    memoized: bool = False,
) -> dict[str, JsonValue]:
    """The `turn.finished` payload of a tool run with `outputs`, each output's value by its
    name as the tool wrote it, in the run's runtime unless `runtime` names another."""
    report: dict[str, JsonValue] = {
        "runtime": runtime if runtime is not None else runtime_of(start),
        "run_digest": run_of(start).run_digest,
        "memoized": memoized,
        "outputs": {
            name: {"value": value, "digest": jcs_digest(value)} for name, value in outputs.items()
        },
        "usage": NO_USAGE,
    }
    if input_files:
        report["input_files"] = dict(input_files)
    attempt = at(start, "attempt")
    assert isinstance(attempt, int)
    return {
        "turn_id": str(at(start, "turn_id")),
        "attempt": attempt,
        "outcome": outcome,
        "run_report": report,
        "provider_contact": "none",
        "problem": problem,
        "started_at": "2026-11-03T12:00:00.000Z",
        "finished_at": "2026-11-03T12:00:01.000Z",
    }


async def finish_run(
    socket: FakeConnectorSocket,
    start: object,
    outputs: Mapping[str, JsonValue],
    *,
    runtime: JsonValue = None,
) -> None:
    """The connector accepts the run and finishes it with `outputs`; then the server's ack."""
    finished = run_finished(start, outputs, runtime=runtime)
    socket.push("turn.accepted", {"turn_id": finished["turn_id"], "attempt": finished["attempt"]})
    message_id = socket.push("turn.finished", finished)
    await socket.wait_for("turn.finished.ack", in_reply_to=message_id)
