"""Where a fork goes on, and which steps it keeps (threads.md T-10, D6; engine audit E-02).

The fork service decides this once, at the fork, and records it in `fork_origin`; the fold
applies what is recorded. So the decision is frozen like the fork's Workflow version and
bindings (T-3), and a later change of this rule never moves an existing fork's progress.

By default a step is kept, in order from the first step, while:

1. it was done or skipped at the fork point;
2. its step version and input bindings are the same in both Workflow versions;
3. it does not read `@fork_point`, which is the fork's own;
4. the fork works on the same material as the fork point: the same corpus version, subject,
   selection, source version and context outputs. Only the content version may differ.

The first step that is not kept becomes due; when every step is kept, none does. A step the
caller names must be a step of the fork's Workflow, and every step before it must have been
done or skipped at the fork point; those are kept as they were, as the caller chose. With
the same Workflow, the same material and no step named, the fork keeps the progress at the
fork point as it is, a waiting human request included: there is no continuation.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from dmw.content.public.process import FORK_POINT_STEP
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.threads.domain.entries import RetainedStep
from dmw.threads.domain.lifecycles import StepProgressState

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.threads.domain.path_types import OutlineStep, PathView, WorkflowOutline
    from dmw.threads.domain.settings import ThreadBindings

type _Settled = Literal[StepProgressState.DONE, StepProgressState.SKIPPED]


@dataclass(frozen=True, slots=True)
class ForkContinuation:
    retained: tuple[RetainedStep, ...]
    """The steps the fork keeps, in Workflow order: a prefix of its steps."""
    continue_with: str | None
    """The step that becomes due; `None` when every step is kept."""


def plan_continuation(
    point: PathView,
    point_outline: WorkflowOutline | None,
    outline: WorkflowOutline | None,
    bindings: ThreadBindings,
    requested: str | None,
) -> ForkContinuation | None:
    """The continuation of a fork at `point` (folded with its Workflow, `point_outline`)
    onto `outline` and `bindings`; `None` when the fork keeps the progress as it is.
    `INVALID_VALUE` for a step the caller names that cannot be continued with."""
    if outline is None:
        if requested is not None:
            raise _invalid(requested, "names a step, but the fork follows no Workflow")
        return None
    same_material = _material(bindings) == _material(point.bindings)
    if requested is None and same_material and point.workflow == str(outline.workflow):
        return None
    settled = {
        key: state
        for key, progress in point.step_progress.items()
        if (state := _settled(progress.state)) is not None
    }
    keys = outline.keys
    if requested is None:
        kept = 0
        while (
            same_material
            and kept < len(keys)
            and _unchanged(outline.steps[kept], point_outline, settled)
        ):
            kept += 1
    elif requested not in keys:
        raise _invalid(requested, "is not a step of the fork's Workflow")
    else:
        kept = keys.index(requested)
        unsettled = [key for key in keys[:kept] if key not in settled]
        if unsettled:
            raise _invalid(
                requested,
                "has steps before it that were neither done nor skipped at the fork point: "
                + ", ".join(unsettled),
            )
    return ForkContinuation(
        retained=tuple(RetainedStep(step_key=key, state=settled[key]) for key in keys[:kept]),
        continue_with=keys[kept] if kept < len(keys) else None,
    )


def _unchanged(
    step: OutlineStep,
    point_outline: WorkflowOutline | None,
    settled: Mapping[str, _Settled],
) -> bool:
    before = point_outline.step(step.key) if point_outline is not None else None
    return (
        step.key in settled
        and before is not None
        and before.step == step.step
        and dict(before.input_bindings) == dict(step.input_bindings)
        and all(source != FORK_POINT_STEP for source, _ in step.input_bindings.values())
    )


def _settled(state: StepProgressState) -> _Settled | None:
    match state:
        case StepProgressState.DONE | StepProgressState.SKIPPED:
            return state
        case _:
            return None


def _material(bindings: ThreadBindings) -> tuple[object, ...]:
    """What the steps work on; the content version is the model they work with."""
    return (
        bindings.corpus_version,
        bindings.subject,
        bindings.selection,
        bindings.source_version,
        bindings.context_outputs,
    )


def _invalid(step_key: str, rule: str) -> DmwError:
    return DmwError(
        ErrorCode.INVALID_VALUE,
        f"The step '{step_key}' {rule}.",
        details={"field": "continue_with_step", "rule": rule},
    )
