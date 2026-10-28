"""What a participant's explicit run means for the Workflow's person steps (threads.md T-7,
RF-03): which waiting request a rerun withdraws, and whether a request names a person
step, which is asked again instead of run."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.threads.domain.lifecycles import StepProgressState
from dmw.threads.protocol.turns import TurnKind

if TYPE_CHECKING:
    from dmw.kernel.refs import VersionRef
    from dmw.threads.services.turns.runner_parts import LoadedThread


def withdrawn_by_rerun(
    loaded: LoadedThread, turn_kind: TurnKind, step_key: str | None
) -> int | None:
    """The waiting human step request a rerun of an agent or tool step withdraws: one after
    the rerun step, which shows an older output (RF-03). A run under a Workflow key moves
    that step's progress whatever step version it names, so a pinned rerun withdraws too.
    `None` for any other request; a human step is still not asked while another one waits
    (`thread_busy`)."""
    waiting = loaded.view.open_human_step
    outline = loaded.outline
    rerun = outline.step(step_key) if outline is not None and step_key is not None else None
    if (
        waiting is None
        or outline is None
        or rerun is None
        or rerun.kind == "human"
        or turn_kind is not TurnKind.STEP
    ):
        return None
    progress = loaded.view.step_progress.get(rerun.key)
    reruns = progress is not None and progress.state not in {
        StepProgressState.NOT_DUE,
        StepProgressState.DUE,
    }
    if not reruns or waiting.step_key not in {
        later.key for later in outline.steps_after(rerun.key)
    }:
        return None
    return waiting.request_entry


def names_human_step(
    loaded: LoadedThread, turn_kind: TurnKind, step_key: str | None, step: VersionRef | None
) -> bool:
    """Whether a step request names a human step of the Workflow by its key."""
    if turn_kind is not TurnKind.STEP or step_key is None or step is not None:
        return False
    outline_step = loaded.outline.step(step_key) if loaded.outline is not None else None
    return outline_step is not None and outline_step.kind == "human"
