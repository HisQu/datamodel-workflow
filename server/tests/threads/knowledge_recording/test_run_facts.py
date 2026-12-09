"""A Thread's path folded into the facts of a run (K-3, extended; built provisionally,
awaiting acceptance): each step's request with the entry that ended it, the values it used
by the entries that hold them, the files a tool read, and the LLM that actually ran an agent
turn. Synthetic logs with fictional IDs only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.public.process import ValueKind
from dmw.data import GeneratedValue, RecordedFile, RecordedPlacement
from dmw.kernel.ids import TurnId
from dmw.kernel.json_forms import jcs_digest
from dmw.threads.domain.tool_turn_entries import (
    ToolInputFile,
    ToolInputUse,
    ToolTurnRequestedPayload,
)
from dmw.threads.domain.turn_entries import StepOutputPayload, ToolValueOutput
from dmw.threads.knowledge_recording.run_facts import run_facts
from dmw.threads.protocol.turns import AgentRan
from tests.threads.log_builder import HOST, WORKFLOW, LogBuilder
from tests.threads.tool_turn_log import built_in_tool_request, tool_turn_finished

if TYPE_CHECKING:
    from pydantic import JsonValue

PLACEMENT: Final = RecordedPlacement(workflow=str(WORKFLOW), key="align")


def _tool_request(
    turn_id: TurnId, key: str, based_on: int, use: ToolInputUse
) -> ToolTurnRequestedPayload:
    request = built_in_tool_request(turn_id, step_key=key, based_on_entry=based_on)
    versions = request.versions_used.model_copy(update={"inputs": (use,)})
    return request.model_copy(update={"versions_used": versions})


def _use(name: str, entry: int | None) -> ToolInputUse:
    return ToolInputUse(
        input=name,
        source="input",
        selector_kind=None,
        selector_version=None,
        references_read=(),
        input_entry=entry,
    )


def _file_output(
    turn_id: TurnId, part: str, path: str, metadata: JsonValue = None
) -> StepOutputPayload:
    value: JsonValue = {"path": path} if metadata is None else {"path": path, "metadata": metadata}
    return StepOutputPayload(
        kind="step_output",
        turn_id=str(turn_id),
        part=part,
        output=ToolValueOutput(
            output_kind="value",
            value_kind=ValueKind.WORKSPACE_FILE,
            value=value,
            digest=jcs_digest(value),
        ),
    )


def test_a_file_one_tool_step_wrote_and_the_next_read_is_one_entry() -> None:
    log = LogBuilder().started(workflow=True)
    align, reslice = TurnId.generate(), TurnId.generate()
    first = log.appended(_tool_request(align, "align", 1, _use("image", None)), by_system=True)
    warp = log.appended(
        _file_output(align, "warp", "warp1.warp", {"global maximum": "4095"}), by_system=True
    )
    read = ToolInputFile(path="anatomy1.img", sha256=f"sha256:{'a' * 64}", size_bytes=3)
    log.appended(
        tool_turn_finished(align, first).model_copy(
            update={"output_entries": (warp,), "input_files": {"image": read}}
        ),
        by_system=True,
    )
    second = log.appended(_tool_request(reslice, "reslice", 4, _use("warp", warp)), by_system=True)
    log.appended(tool_turn_finished(reslice, second), by_system=True)
    thread = str(log.thread_id)

    facts = run_facts(log.entries, thread, {f"{thread}#{first}": PLACEMENT})

    aligned, resliced = facts.step_runs
    assert aligned.generated == (
        GeneratedValue(
            entry=f"{thread}#{warp}",
            part="warp",
            file=RecordedFile(path="warp1.warp", metadata={"global maximum": "4095"}),
        ),
    )
    assert resliced.used[0].entry == f"{thread}#{warp}"
    assert aligned.used[0].entry is None
    assert aligned.used[0].file is not None
    assert (aligned.used[0].file.path, aligned.used[0].file.sha256) == ("anatomy1.img", "a" * 64)
    # A tool turn's request records no placement; the Workflow's plan gives it, or none.
    assert (aligned.placement, resliced.placement) == (PLACEMENT, None)
    assert facts.workflow == str(WORKFLOW)
    assert facts.host == str(HOST)


def test_an_agent_step_records_the_llm_that_ran_and_a_chat_turn_is_no_step_run() -> None:
    log = LogBuilder().started(workflow=True)
    chat, describe = TurnId.generate(), TurnId.generate()
    asked = log.requested(chat, step_key=None)
    log.finished(chat, asked)
    request = log.requested(describe, step_key="describe")
    output = log.appended(_file_output(describe, "result", "notes.md"), by_system=True)
    finished = log.finished(describe, request, output_entry=output)
    ran = AgentRan(name="Fictional agent", version="1.0", model_id="fictional-llm-2")
    entry = log.entries[finished - 1]
    log.entries[finished - 1] = entry.model_copy(
        update={"payload": entry.payload.model_copy(update={"agent": ran})}
    )

    facts = run_facts(log.entries, str(log.thread_id), {})

    (step_run,) = facts.step_runs
    assert step_run.kind == "agent"
    assert step_run.ran is not None
    assert step_run.ran.model == "fictional-llm-2"
    assert step_run.result == f"{log.thread_id}#{finished}"
    assert [value.entry for value in step_run.generated] == [f"{log.thread_id}#{output}"]
