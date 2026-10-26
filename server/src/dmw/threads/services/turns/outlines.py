"""Workflow outlines for the runner, read from module B and kept, because a Workflow
version never changes (workflows.md W-5). Sub-workflows are flattened at this point, so
the runner sees one sequence with keys `<outer>.<inner>` (processes.md P-13)."""

from __future__ import annotations

from collections import OrderedDict
from types import MappingProxyType
from typing import TYPE_CHECKING, Final, final

from dmw.content.public.process import (
    AgentStepDefinition,
    BuiltinToolRef,
    HumanStepDefinition,
    ReviewOutputResponse,
    ToolStepDefinition,
    WorkspaceFileResponse,
)
from dmw.kernel.refs import VersionRef
from dmw.threads.domain.entries import (
    ForkOriginPayload,
    ThreadStartedPayload,
    WorkflowEventKind,
    WorkflowEventPayload,
)
from dmw.threads.domain.path_types import OutlineStep, WorkflowOutline

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content import ContentModule
    from dmw.content.public.process import FlatStep
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.domain.path_types import StepKind

CACHED_OUTLINES: Final = 64


def current_workflow(entries: Sequence[ThreadEntry]) -> str | None:
    """The Workflow the path follows now: set at start or fork, or attached later."""
    workflow: str | None = None
    for entry in entries:
        payload = entry.payload
        if isinstance(payload, ThreadStartedPayload | ForkOriginPayload) or (
            isinstance(payload, WorkflowEventPayload)
            and (payload.event is WorkflowEventKind.STARTED)
        ):
            workflow = payload.workflow
    return workflow


@final
class OutlineReader:
    __slots__ = ("_cache", "_content")

    def __init__(self, content: ContentModule) -> None:
        self._content = content
        self._cache: OrderedDict[str, WorkflowOutline] = OrderedDict()

    async def outline(self, workflow: str | None) -> WorkflowOutline | None:
        if workflow is None:
            return None
        cached = self._cache.get(workflow)
        if cached is not None:
            self._cache.move_to_end(workflow)
            return cached
        reference = VersionRef.parse(workflow)
        flat = await self._content.process_items.flatten_workflow(reference)
        outline = WorkflowOutline(
            workflow=reference, steps=tuple(_outline_step(step) for step in flat.steps)
        )
        self._cache[workflow] = outline
        while len(self._cache) > CACHED_OUTLINES:
            self._cache.popitem(last=False)
        return outline


def _outline_step(step: FlatStep) -> OutlineStep:
    definition = step.definition
    kind: StepKind
    match definition:
        case AgentStepDefinition():
            kind = "agent"
        case HumanStepDefinition():
            kind = "human"
        case ToolStepDefinition():
            kind = "tool"
    return OutlineStep(
        key=step.key,
        step=step.step,
        start=step.start,
        kind=kind,
        role=step.role,
        input_bindings=MappingProxyType(dict(step.input_bindings)),
        requirements=(
            tuple(definition.requirements) if isinstance(definition, AgentStepDefinition) else None
        ),
        runs_on_server=isinstance(definition, ToolStepDefinition)
        and isinstance(definition.tool_reference, BuiltinToolRef),
        asks_for_workspace_file=isinstance(definition, HumanStepDefinition)
        and isinstance(definition.response, WorkspaceFileResponse),
        reviews=(
            step.input_bindings.get(definition.response.input)
            if isinstance(definition, HumanStepDefinition)
            and isinstance(definition.response, ReviewOutputResponse)
            else None
        ),
    )
