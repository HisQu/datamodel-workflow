"""Workflow outlines for the runner, read from module B and kept, because a Workflow
version never changes (workflows.md W-5). Sub-workflows are flattened at this point, so
the runner sees one sequence with keys `<outer>.<inner>` (processes.md P-13). Its pins
resolve at the Thread's bound content version, as its selectors do (PG-5), so an outline
is kept per Workflow and content version, with what module B plans its steps from."""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING, Final, final

from dmw.content.public.process import (
    AgentStepDefinition,
    BuiltinToolRef,
    DecideResultsResponse,
    HumanStepDefinition,
    ReviewOutputResponse,
    ToolStepDefinition,
    WiringFacts,
    WorkspaceFileResponse,
)
from dmw.kernel.ids import ProjectId
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.threads.domain.entries import (
    ForkOriginPayload,
    SettingsChangedPayload,
    ThreadStartedPayload,
)
from dmw.threads.domain.host_change_format import CarriesSettings
from dmw.threads.domain.path_types import OutlineStep, WorkflowOutline
from dmw.threads.domain.turn_entries import StepPlacement
from dmw.threads.domain.workflow_event_entries import WorkflowEventKind, WorkflowEventPayload
from dmw.threads.preparation.step_catalogue.batch_catalogue import SUB_RUN_TOOLS
from dmw.threads.preparation.step_catalogue.catalogue import BUILTIN_TOOL_PERMISSIONS
from dmw.threads.services.thread_log.guards import invalid_binding

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content import ContentModule
    from dmw.content.public.process import FlatStep, StepPlan, WorkflowPlanner
    from dmw.kernel.ids import CollectionId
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


def current_content_version(entries: Sequence[ThreadEntry]) -> str | None:
    """The content version the path is bound to now: set at start or fork, or by the
    host's last settings change."""
    version: str | None = None
    for entry in entries:
        payload = entry.payload
        if isinstance(payload, ThreadStartedPayload | ForkOriginPayload | SettingsChangedPayload):
            version = payload.bindings.content_version
        elif isinstance(payload, CarriesSettings) and payload.settings is not None:
            version = payload.settings.bindings.content_version
    return version


def _path_project(entries: Sequence[ThreadEntry]) -> ProjectId:
    """The project the path's first entry started it in."""
    payloads = (entry.payload for entry in entries)
    return next(
        ProjectId.parse(payload.project_id)
        for payload in payloads
        if isinstance(payload, ThreadStartedPayload)
    )


@dataclass(frozen=True, slots=True)
class PlannedOutline:
    """A Workflow version as a path follows it: the runner's outline, and what module B
    plans its steps from with what has run (`wiring_facts.person_inputs`)."""

    outline: WorkflowOutline
    planner: WorkflowPlanner


@final
class OutlineReader:
    __slots__ = ("_cache", "_content", "_own_content")

    def __init__(self, content: ContentModule) -> None:
        self._content = content
        self._cache: OrderedDict[tuple[str, str], PlannedOutline] = OrderedDict()
        self._own_content: set[tuple[ProjectId, CollectionId]] = set()
        """Each project with its content collection, once asked: one pair a project, for good."""

    async def path_planned(self, entries: Sequence[ThreadEntry]) -> PlannedOutline | None:
        """The Workflow the path follows, at the content version it is bound to, which is a
        version of the path's own project (`require_own_content`)."""
        workflow = current_workflow(entries)
        version = current_content_version(entries)
        if workflow is None or version is None:
            return None
        await self.require_own_content(_path_project(entries), version)
        return await self.planned(workflow, version)

    async def require_own_content(self, project_id: ProjectId, content_version: str) -> None:
        """Return if `content_version` is of this project's own content; every other gets one
        answer. Asked of a kept outline too: the cache serves every project."""
        collection_id = CollectionVersionRef.parse(content_version).collection_id
        if (project_id, collection_id) in self._own_content:
            return
        content = await self._content.project_content.project_content(project_id)
        if content.collection_id != collection_id:
            raise invalid_binding(field="content_version", rule="is not this project's content")
        self._own_content.add((project_id, collection_id))

    async def path_outline(self, entries: Sequence[ThreadEntry]) -> WorkflowOutline | None:
        """The outline of the Workflow the path follows (`path_planned`)."""
        planned = await self.path_planned(entries)
        return None if planned is None else planned.outline

    async def outline(self, workflow: str | None, content_version: str) -> WorkflowOutline | None:
        """The Workflow's outline, its pins resolved at `content_version`."""
        planned = await self.planned(workflow, content_version)
        return None if planned is None else planned.outline

    async def planned(self, workflow: str | None, content_version: str) -> PlannedOutline | None:
        """The Workflow's outline and planner, its pins resolved at `content_version`."""
        if workflow is None:
            return None
        key = (workflow, content_version)
        cached = self._cache.get(key)
        if cached is not None:
            self._cache.move_to_end(key)
            return cached
        reference = VersionRef.parse(workflow)
        version = CollectionVersionRef.parse(content_version)
        flat = await self._content.process_items.flatten_workflow(reference, version)
        planner = await self._content.process_contracts.workflow_planner(version, reference)
        by_key = {plan.key: plan for plan in planner.plans(WiringFacts())}
        planned = PlannedOutline(
            outline=WorkflowOutline(
                workflow=reference,
                steps=tuple(
                    _outline_step(step, by_key.get(step.key), flat.placement(step))
                    for step in flat.steps
                ),
                outcomes=flat.resolved_outcomes,
            ),
            planner=planner,
        )
        self._cache[key] = planned
        while len(self._cache) > CACHED_OUTLINES:
            self._cache.popitem(last=False)
        return planned


def _outline_step(
    step: FlatStep,
    plan: StepPlan | None = None,
    placement: tuple[VersionRef, str] | None = None,
) -> OutlineStep:
    """`plan`: module B's plan of the step before anything ran, which says what an agent
    step needs of its LLM; `placement`, where module B's flattening places it."""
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
            None
            if plan is None or plan.llm_requirements is None
            else plan.llm_requirements.requirements
        ),
        runs_on_server=isinstance(definition, ToolStepDefinition)
        and isinstance(definition.tool_reference, BuiltinToolRef),
        starts_sub_runs=isinstance(definition, ToolStepDefinition)
        and definition.tool_reference in SUB_RUN_TOOLS,
        asks_for_workspace_file=isinstance(definition, HumanStepDefinition)
        and isinstance(definition.response, WorkspaceFileResponse),
        reviews=(
            step.input_bindings.get(definition.response.input)
            if isinstance(definition, HumanStepDefinition)
            and isinstance(definition.response, ReviewOutputResponse)
            else None
        ),
        decides_results=isinstance(definition, HumanStepDefinition)
        and isinstance(definition.response, DecideResultsResponse),
        decides=(
            step.input_bindings.get(definition.response.input)
            if isinstance(definition, HumanStepDefinition)
            and isinstance(definition.response, DecideResultsResponse)
            else None
        ),
        placement=(
            None
            if placement is None
            else StepPlacement(workflow=str(placement[0]), key=placement[1])
        ),
        builtin_tool=(
            definition.tool_reference
            if isinstance(definition, ToolStepDefinition)
            and isinstance(definition.tool_reference, BuiltinToolRef)
            else None
        ),
        needs=(
            BUILTIN_TOOL_PERMISSIONS.get(definition.tool_reference)
            if isinstance(definition, ToolStepDefinition)
            and isinstance(definition.tool_reference, BuiltinToolRef)
            else None
        ),
    )
