"""What a switch to another Workflow does with what a Thread's steps made (F126; ADR-0040,
built provisionally, awaiting acceptance).

A Thread that follows a Workflow and starts another one keeps what the left one's steps
made, but moves it aside: outputs are kept by step key, so the new Workflow's steps would
otherwise read an output of the left one under a key they share. The outputs the switch
names are carried into the new Workflow's inputs. Pure; the fold applies it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.public.process import FORK_POINT_STEP
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.threads.domain.lifecycles import StepProgressState
from dmw.threads.domain.path_types import EarlierOutput

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.threads.domain.path_types import PartOutput, PathView
    from dmw.threads.domain.workflow_event_entries import CarriedOutput

_SETTLED = frozenset({StepProgressState.DONE, StepProgressState.SKIPPED})


def step_outputs_of(
    outputs: Mapping[tuple[str, str], PartOutput], workflow: str
) -> tuple[EarlierOutput, ...]:
    """The step outputs of the Workflow `workflow`, in the order they were made. A fork
    point's result is the branch's, not a step's, so it is left out."""
    return tuple(
        sorted(
            (
                EarlierOutput(workflow=workflow, step_key=key, part=part, output=output)
                for (key, part), output in outputs.items()
                if key != FORK_POINT_STEP
            ),
            key=lambda made: (made.output.entry, made.part),
        )
    )


def made_so_far(view: PathView) -> tuple[EarlierOutput, ...]:
    """What the Thread's steps made so far, oldest first: the Workflows' it followed before,
    then the latest of each step part of the one it follows now."""
    current = () if view.workflow is None else step_outputs_of(view.outputs, view.workflow)
    return (*view.earlier_outputs, *current)


def furthest_settled(view: PathView) -> str | None:
    """The furthest step of the Workflow followed now that was done or skipped."""
    settled = [key for key, progress in view.step_progress.items() if progress.state in _SETTLED]
    return settled[-1] if settled else None


def carried_outputs(
    carried: Sequence[CarriedOutput], earlier: Sequence[EarlierOutput]
) -> dict[str, EarlierOutput]:
    """Each output a switch carries, by destination, found among those made earlier: the
    latest with its entry and part. One the earlier Workflows did not make is a defect of
    the log (`thread_log_invalid`)."""
    found: dict[str, EarlierOutput] = {}
    for item in carried:
        made = next(
            (
                output
                for output in reversed(earlier)
                if output.output.entry == item.entry and output.part == item.part
            ),
            None,
        )
        if made is None:
            raise DmwError(
                ErrorCode.THREAD_LOG_INVALID,
                "A switch carries an output the Thread's earlier Workflows did not make.",
            )
        found[item.destination] = made
    return found
