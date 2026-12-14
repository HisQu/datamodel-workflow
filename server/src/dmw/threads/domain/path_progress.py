"""Workflow progress per step key while a path is folded (threads.md T-7, States).

Each step key moves only along the step progress state machine; a log that does not fit
it is a defect (`thread_log_invalid`). Progress is tracked for the path's current
Workflow only; ancestors may have followed another, and their outputs still count by step
key (the fold keeps those).
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads.domain.lifecycles import (
    STEP_PROGRESS_STATE_MACHINE,
    StepProgressEvent,
    StepProgressState,
)
from dmw.threads.domain.path_rules import apply_step
from dmw.threads.domain.path_types import StepProgress

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from dmw.threads.domain.entries import ForkOriginPayload, RetainedStep
    from dmw.threads.domain.path_types import WorkflowOutline

_RETAINED: Final = {
    StepProgressState.DONE: StepProgressEvent.RETAINED_DONE,
    StepProgressState.SKIPPED: StepProgressEvent.RETAINED_SKIPPED,
}


@dataclass(slots=True)
class WorkflowProgress:
    outline: WorkflowOutline | None
    steps: dict[str, StepProgress] = field(default_factory=dict)
    completed_entry: int | None = None
    """The entry where the runner recorded the Workflow as completed, while no step ran again
    since: a rerun,
    a fork's continuation or another Workflow clears it (E-02). Ancestors' `completed`
    events stay as they are."""
    tracking: bool = False
    """The path follows the outline's Workflow now. While an ancestor followed another one,
    its entries add history and outputs but no progress (RF-01)."""

    def tracks(self, key: str) -> bool:
        return key in self.steps

    def view(self) -> Mapping[str, StepProgress]:
        return MappingProxyType(dict(self.steps))

    def reset(self, workflow: str | None) -> None:
        """Every step of `workflow` not due, if it is the outline's Workflow; else none."""
        self.steps = {}
        self.completed_entry = None
        self.tracking = self.outline is not None and workflow == str(self.outline.workflow)
        if self.outline is None or not self.tracking:
            return
        self.steps = {
            step.key: StepProgress(state=StepProgressState.NOT_DUE, automatic_eligible=False)
            for step in self.outline.steps
        }

    def start(self, *, own: bool) -> None:
        """The first step becomes due: a Thread starts on the Workflow."""
        if self.steps and self.outline is not None:
            self.became_due(self.outline.steps[0].key, own=own)

    def nothing_starts_by_itself(self) -> None:
        """At a fork: progress stays, but no step starts by itself."""
        self.steps = {
            key: replace(progress, automatic_eligible=False) for key, progress in self.steps.items()
        }

    def retain(self, retained: tuple[RetainedStep, ...], continue_with: str | None) -> None:
        """A fork's recorded continuation (`fork_continuation`): the kept steps as they were
        at the fork point, the next one due but not eligible to start by itself. An
        ancestor's fork onto another Workflow than the outline's applies nothing: its keys
        are that Workflow's, and the path's own fork records its own continuation (RF-01)."""
        if not self.tracking:
            return
        for step in retained:
            self.event(step.step_key, _RETAINED[step.state])
        if continue_with is None:
            return
        if continue_with not in self.steps:
            raise DmwError(
                ErrorCode.THREAD_LOG_INVALID,
                f"The fork continues with step key '{continue_with}', which its Workflow lacks.",
            )
        self.became_due(continue_with, own=False)

    def forked(
        self, payload: ForkOriginPayload, *, same_workflow: bool, answered: Callable[[str], bool]
    ) -> None:
        """Progress on a branch (T-10). With its recorded continuation, the kept steps and the
        next one (`retain`); the fork's completion is its own. On the same Workflow without
        one, progress stays but nothing starts by itself. A fork recorded before continuations
        starts over, from the step named or the first without an answer."""
        if payload.retained_steps is not None:
            self.reset(payload.workflow)
            self.retain(payload.retained_steps, payload.continue_with_step)
            return
        if same_workflow:
            self.nothing_starts_by_itself()
            return
        self.reset(payload.workflow)
        if not self.steps or self.outline is None:
            return
        continue_with = payload.continue_with_step or next(
            (step.key for step in self.outline.steps if not answered(step.key)), None
        )
        if continue_with is not None:
            self.became_due(continue_with, own=False)

    def became_due(self, key: str, *, own: bool) -> None:
        progress = self.steps.get(key)
        if progress is None or progress.state is not StepProgressState.NOT_DUE:
            return
        self.steps[key] = StepProgress(
            state=apply_step(progress.state, StepProgressEvent.BECAME_DUE),
            automatic_eligible=own,
        )

    def following_due(self, key: str, *, own: bool) -> None:
        if self.outline is None:
            return
        following = self.outline.following(key)
        if following is not None:
            self.became_due(following.key, own=own)

    def requested(self, key: str, requested: StepProgressEvent) -> None:
        """A turn or human request for the step. Running a step that had already run
        reopens every later step."""
        progress = self.steps.get(key)
        if progress is None or progress.state is StepProgressState.NOT_DUE:
            return  # an ad-hoc run of a step that is not due: no Workflow progress
        if progress.state is StepProgressState.DUE:
            self.event(key, requested)
            return
        self.event(key, StepProgressEvent.RERUN)
        self._reopen_after(key)

    def _reopen_after(self, key: str) -> None:
        """A rerun reopens every later step, so each follows the new output in turn: a
        review asks again by itself (D22 (1)). A human step still waiting for its answer
        keeps waiting. The Workflow is completed again only once every step is."""
        self.completed_entry = None
        if self.outline is None:
            return
        for later in self.outline.steps_after(key):
            state = self.steps[later.key].state
            if StepProgressEvent.REOPENED in STEP_PROGRESS_STATE_MACHINE.allowed_events(state):
                self.event(later.key, StepProgressEvent.REOPENED)

    def finished(self, key: str, event: StepProgressEvent, *, own: bool) -> None:
        """A step's turn or request ended; only a step in progress moves."""
        progress = self.steps.get(key)
        if progress is None or progress.state is not StepProgressState.IN_PROGRESS:
            return
        self.event(key, event)
        if event is StepProgressEvent.OUTPUT_RECORDED:
            self.following_due(key, own=own)

    def settled(self, key: str, event: StepProgressEvent, *, own: bool) -> None:
        """An answer or a skip settled the step: the next one becomes due."""
        if key in self.steps:
            self.event(key, event)
            self.following_due(key, own=own)

    def ended_here(self, key: str) -> None:
        """An answer settled the step and ends the run's way forward: a scrapped change set
        has nothing left to merge. No later step becomes due; a rerun of an earlier step
        starts again."""
        if key in self.steps:
            self.event(key, StepProgressEvent.OUTPUT_RECORDED)

    def completes_here(self, key: str) -> None:
        """An answer settled the step and finished the run: every later step is skipped,
        so the Workflow completes (ADR-0031 D5: a memory kept at once needs no review)."""
        if key not in self.steps:
            return
        self.event(key, StepProgressEvent.OUTPUT_RECORDED)
        for later in self.outline.steps_after(key) if self.outline is not None else ():
            if self.steps[later.key].state is StepProgressState.NOT_DUE:
                self.event(later.key, StepProgressEvent.BECAME_DUE)
            allowed = STEP_PROGRESS_STATE_MACHINE.allowed_events(self.steps[later.key].state)
            if StepProgressEvent.SKIP in allowed:
                self.event(later.key, StepProgressEvent.SKIP)

    def sent_back(self, key: str, to: str | None) -> None:
        """A curator sent the change set back (ADR-0026-D2, Q6): the review step waits again,
        and `to`, the step that produced the change set, is due on request, with every step
        between them reopened. Without `to` (the change set came from outside the
        Workflow), only the review step waits."""
        if key not in self.steps:
            return
        self.event(key, StepProgressEvent.SENT_BACK)
        self.completed_entry = None
        target = self.steps.get(to) if to is not None else None
        if self.outline is None or to is None or target is None:
            return
        if target.state is not StepProgressState.DONE:
            return
        self.event(to, StepProgressEvent.REOPENED)
        self.became_due(to, own=False)
        for later in self.outline.steps_after(to):
            if later.key == key:
                break
            state = self.steps[later.key].state
            if StepProgressEvent.REOPENED in STEP_PROGRESS_STATE_MACHINE.allowed_events(state):
                self.event(later.key, StepProgressEvent.REOPENED)

    def retries_fresh(self, key: str | None) -> bool:
        """Whether a turn for `key` now is the runner's one fresh retry of it (T-5)."""
        progress = self.steps.get(key) if key is not None else None
        return progress is not None and progress.retry_fresh

    def retry_fresh(self, key: str, *, talk: int | None) -> None:
        """`talk`: the request entry of a talk to request again, rebuilt (F105)."""
        if key in self.steps:
            self.steps[key] = replace(self.steps[key], retry_fresh=True, retry_talk=talk)

    def event(self, key: str, event: StepProgressEvent) -> None:
        progress = self.steps.get(key)
        if progress is None:
            raise DmwError(
                ErrorCode.THREAD_LOG_INVALID,
                f"The path names step key '{key}', which its Workflow lacks.",
            )
        self.steps[key] = StepProgress(
            state=apply_step(progress.state, event),
            automatic_eligible=False,
            cancelled=event is StepProgressEvent.TURN_CANCELLED,
        )
