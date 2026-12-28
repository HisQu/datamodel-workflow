"""Spec: W2-6. Save as Workflow keeps what a reply turn could do: a reply that could run a
tool with `run_tool` becomes a step that may run the same tool version, so replaying it is
not `tool_not_allowed`. The Run's reads (threads.md T-3a) every turn has, so the step does
not name them. Pure, over a synthetic log; fictional IDs."""

from __future__ import annotations

from typing import Final

from dmw.content.public.process import AgentStepDefinition, StepStart
from dmw.kernel.ids import TurnId
from dmw.threads.domain.saved_picks import WorkflowPick, read_picks
from dmw.threads.domain.turn_entries import TurnRequestedPayload
from dmw.threads.workflow_saving.planning import reply_step
from tests.threads.log_builder import OUTLINE, LogBuilder

TOOL: Final = "0192f0d2-0000-7000-8000-00000000000b@" + "b" * 40


def test_a_saved_reply_step_may_run_the_tools_the_reply_could() -> None:
    log = LogBuilder().started(workflow=False)
    asked = log.message("Expand this with the fictional tool")
    turn = TurnId.generate()
    request = log.requested(turn, step_key=None, covers=(asked,))
    entry = log.entries[request - 1]
    assert isinstance(entry.payload, TurnRequestedPayload)
    log.entries[request - 1] = entry.model_copy(
        update={
            "payload": entry.payload.model_copy(
                update={
                    "item_tools": (TOOL,),
                    "tools": entry.payload.tools.model_copy(
                        update={"dmw": ["run_tool", "read_source_text", "search_corpus"]}
                    ),
                }
            )
        }
    )
    finished = log.finished(turn, request)

    picks = read_picks(
        log.entries, [WorkflowPick(request, "expand", StepStart.AUTOMATIC)], saved_at=finished
    )
    step = reply_step("Fictional workflow", "expand", picks[0], str(OUTLINE.steps[0].step))

    assert isinstance(step.definition, AgentStepDefinition)
    assert step.definition.tools.dmw == ("run_tool",)
    assert step.definition.tools.item_tools == (TOOL,)
