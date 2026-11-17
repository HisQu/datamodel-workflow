"""Request and response bodies of a Thread's forks: the fork, its preview and its
fork point (threads.md T-10; D37)."""

from __future__ import annotations

from typing import Self

from pydantic import BaseModel, ConfigDict

from dmw.accounts import AccessAction, Action
from dmw.api.routes.threads.bodies import ClientKey, Title, VersionRefText
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.threads import (
    ForkPreview,
    ForkRequest,
    KeptInputChange,
    PermissionSource,
    SourcedRefusal,
    StepProgressState,
    ThreadBindings,
)


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class ForkRequestBody(_Body):
    """What a fork asks for; its preview takes the same (D37)."""

    at_entry: int
    bindings: ThreadBindings | None = None
    workflow: VersionRefText | None = None
    continue_with_step: str | None = None
    """The step to continue with; by default the first step the fork does not keep: one
    that changed, was not done or skipped at the fork point, or works on other material."""
    corpus_version: VersionRefText | None = None
    """Another version of the Thread's corpus, `<corpus id>@<commit>`: the subject and
    selection follow their documents into it (D6)."""

    def request(self) -> ForkRequest:
        return ForkRequest(
            at_entry=self.at_entry,
            bindings=self.bindings,
            workflow=VersionRef.parse(self.workflow) if self.workflow is not None else None,
            continue_with_step=self.continue_with_step,
            corpus_version=(
                CollectionVersionRef.parse(self.corpus_version)
                if self.corpus_version is not None
                else None
            ),
        )


class ForkBody(ForkRequestBody):
    title: Title
    client_request_id: ClientKey


class ForkPreviewStepBody(_Body):
    step_key: str
    step: str
    """The step version the fork's Workflow runs under this key, which names it."""
    state: StepProgressState
    """The progress the step starts with in the fork."""
    kept: bool
    """It keeps its result from the fork point (done or skipped there)."""


class ForkPreviewBody(_Body):
    """What a fork would keep and run, from the same plan as the fork; nothing is
    written (D37)."""

    at_entry: int
    workflow: str | None
    bindings: ThreadBindings
    continue_with_step: str | None
    """The step that runs from the fork point on; `None` when nothing is due."""
    steps: list[ForkPreviewStepBody]
    """The fork's Workflow steps in order; empty for a free Thread."""
    kept_input_changes: list[KeptInputChange]
    """Kept steps that read an item which has another version at the fork's content version."""
    decision: AccessAction
    """Whether the caller may make this fork, by the rule the fork route admits it by
    (`fork_refusal`): PROPOSE_CHANGE, then what this fork's own Workflow needs, with what would
    open the first lacked."""
    permission_source: PermissionSource | None = None
    """Whose need the refusal is: the right to open a fork, or a step of the fork's own process
    schema; None when the fork is allowed."""

    @classmethod
    def of(cls, preview: ForkPreview, refused: SourcedRefusal[AccessAction] | None) -> Self:
        plan, view = preview.plan, preview.view
        steps = plan.outline.steps if plan.outline is not None else ()
        return cls(
            at_entry=plan.at_entry,
            workflow=plan.workflow,
            bindings=plan.bindings,
            continue_with_step=next(
                (
                    step.key
                    for step in steps
                    if view.step_progress[step.key].state is StepProgressState.DUE
                ),
                None,
            ),
            steps=[
                ForkPreviewStepBody(
                    step_key=step.key,
                    step=str(step.step),
                    state=view.step_progress[step.key].state,
                    kept=view.step_progress[step.key].state
                    in {StepProgressState.DONE, StepProgressState.SKIPPED},
                )
                for step in steps
                if step.key in view.step_progress
            ],
            kept_input_changes=list(plan.kept_input_changes),
            decision=AccessAction(action=Action.PROPOSE_CHANGE)
            if refused is None
            else refused.refusal,
            permission_source=None if refused is None else refused.source,
        )


class ForkPointBody(_Body):
    """The Thread as it was at an entry: what a fork there inherits unless it names
    other versions (T-10, RF-04)."""

    at_entry: int
    bindings: ThreadBindings
    workflow: str | None
