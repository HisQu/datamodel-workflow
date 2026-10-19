"""Workflow outlines for the runner, read from module B and kept, because a Workflow
version never changes (workflows.md W-5)."""

from __future__ import annotations

from collections import OrderedDict
from types import MappingProxyType
from typing import TYPE_CHECKING, Final, final

from dmw.content import AgentStepDefinition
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
    from dmw.threads.domain.entries import ThreadEntry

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
        content = await self._content.process_items.open_workflow(reference)
        steps: list[OutlineStep] = []
        for workflow_step in content.steps:
            step_reference = VersionRef.parse(workflow_step.step)
            definition = (await self._content.process_items.open_step(step_reference)).definition
            agent_step = isinstance(definition, AgentStepDefinition)
            steps.append(
                OutlineStep(
                    key=workflow_step.key,
                    step=step_reference,
                    start=workflow_step.start,
                    kind="agent" if agent_step else "human",
                    input_bindings=MappingProxyType(
                        {
                            slot: (binding.from_step, binding.part)
                            for slot, binding in workflow_step.input_bindings.items()
                        }
                    ),
                    required_capabilities=(
                        definition.required_capabilities
                        if isinstance(definition, AgentStepDefinition)
                        else None
                    ),
                )
            )
        outline = WorkflowOutline(workflow=reference, steps=tuple(steps))
        self._cache[workflow] = outline
        while len(self._cache) > CACHED_OUTLINES:
            self._cache.popitem(last=False)
        return outline
