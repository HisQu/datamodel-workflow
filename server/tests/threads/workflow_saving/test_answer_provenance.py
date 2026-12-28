"""Agent answers retain a producer entry that Save as Workflow can wire."""

from dmw.content.public.process import (
    HumanStepDefinition,
    InputBinding,
    InputSlot,
    OutputPartName,
    StepStart,
    StepUse,
    TextResponse,
    ValueKind,
)
from dmw.kernel.ids import TurnId
from dmw.threads.domain.entries import HumanStepInput, HumanStepRequestedPayload
from dmw.threads.domain.path_view import fold_path
from dmw.threads.domain.saved_picks import WorkflowPick, read_picks
from dmw.threads.workflow_saving.planning import reply_step, saved_workflow
from tests.threads.log_builder import OUTLINE, LogBuilder


def test_agent_answer_origin_wires_the_saved_workflows_downstream_input() -> None:
    log = LogBuilder().started(workflow=True)
    turn = TurnId.generate()
    request = log.requested(turn, step_key="annotate")
    finish = log.finished(turn, request)
    view = fold_path(log.entries, OUTLINE, first_own_number=1)
    answer = view.outputs[("annotate", OutputPartName.ANSWER)]
    human = log.human_step("review")
    entry = log.entries[-1]
    assert isinstance(entry.payload, HumanStepRequestedPayload)
    log.entries[-1] = entry.model_copy(
        update={
            "payload": entry.payload.model_copy(
                update={
                    "inputs": (
                        HumanStepInput(
                            slot="answer",
                            from_entry=answer.entry,
                            part="answer",
                            text=answer.text or "",
                            value=None,
                        ),
                    ),
                }
            )
        }
    )
    last = log.answered(human)
    picks = read_picks(
        log.entries,
        [
            WorkflowPick(request, "annotate", StepStart.AUTOMATIC),
            WorkflowPick(human, "review", StepStart.AUTOMATIC),
        ],
        saved_at=last,
    )
    producer = reply_step("Fictional workflow", "annotate", picks[0], str(OUTLINE.steps[0].step))
    reviewer = HumanStepDefinition(
        kind="human",
        name="Review answer",
        description="",
        instructions="Check the answer.",
        inputs={"answer": InputSlot(accepts=(ValueKind.TEXT,), required=True)},
        response=TextResponse(kind="text"),
    )
    saved = saved_workflow(
        name="Fictional workflow",
        description="",
        picked=picks,
        keys=["annotate", "review"],
        steps=[str(step.step) for step in OUTLINE.steps[:2]],
        definitions=[producer.definition, reviewer],
        derived_from=f"{log.thread_id}#{last}",
    )
    review = saved.steps[1]
    assert isinstance(review, StepUse)
    assert review.input_bindings == {"answer": InputBinding(from_step="annotate", part="answer")}
    assert answer.entry == finish
