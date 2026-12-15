"""Which Workflows a project offers (workflow-names design WN-5; Johannes, 3 Nov 23:48: "we
don'T show all the deprecated workflows but the correct new ones ntead"). Pure.

One Workflow per name, the name compared without regard to case and runs of spaces
(`workflow_name_key`, WN-1). The project's own come before its pinned libraries', and a
nearer library before a farther one, as a run resolves pins (PG-5). Of two in one module,
which a tree could hold before the rule, the one made last wins: item IDs are UUIDv7.
A library Workflow that one of the project's own active Workflows was derived from is not
offered either, whatever its name: the copy replaces it in this project (process-governance
PG-6a). The library's own state, other projects and work that pins it stay as they are.
Search's index carries no derivations, so search still finds it.

Every list asks this one policy: the Workflows page, the start menus, the pickers and the
start-from-entry chooser (`process_listing.py`), and search (`process_discovery.py`). A new
Workflow's save continues the Workflow it offers (`named_versions.py`).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from dmw.content.process.lifecycle import LifecycleState, lifecycle_of

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dmw.content.process.workflows import WorkflowContent
    from dmw.kernel.ids import ItemId, ProjectId
    from dmw.kernel.refs import VersionRef


def workflow_name_key(name: str) -> str:
    """A Workflow's name as names are compared: without regard to case and runs of spaces."""
    return " ".join(name.split()).casefold()


@dataclass(frozen=True, slots=True)
class ListedWorkflow:
    """A current Workflow where a project finds it."""

    reference: VersionRef
    name: str
    library: ProjectId | None = None
    """The pinned library it comes from; `None` for the project's own."""
    replaces: frozenset[ItemId] = field(default_factory=frozenset)
    """The Workflows it replaces where the project offers it (`listed_workflow`)."""


def listed_workflow(
    reference: VersionRef, workflow: WorkflowContent, library: ProjectId | None
) -> ListedWorkflow:
    """`workflow` where a project finds it. The project's own replaces there the Workflows it
    was derived from, while it is active (PG-6a); a library's replaces nothing."""
    replaces = library is None and lifecycle_of(workflow.lifecycle).state is LifecycleState.ACTIVE
    sources = frozenset(source.item_id for source in workflow.derived_from_workflows)
    return ListedWorkflow(reference, workflow.name, library, sources if replaces else frozenset())


def offered_by_name(listed: Iterable[ListedWorkflow]) -> dict[str, ListedWorkflow]:
    """The Workflow offered under each name, by `workflow_name_key`. `listed` comes in the
    order a run resolves pins: the project's own first, then each pinned library, nearest
    first. A library's Workflow an own one replaces is left out."""
    every = list(listed)
    replaced = {
        source for workflow in every if workflow.library is None for source in workflow.replaces
    }
    offered: dict[str, ListedWorkflow] = {}
    for workflow in every:
        if workflow.library is not None and workflow.reference.item_id in replaced:
            continue
        key = workflow_name_key(workflow.name)
        held = offered.get(key)
        if held is None or (
            held.library == workflow.library
            and held.reference.item_id.value < workflow.reference.item_id.value
        ):
            offered[key] = workflow
    return offered


def offered_workflows(listed: Iterable[ListedWorkflow]) -> frozenset[VersionRef]:
    """The versions offered of `listed`, as `offered_by_name` chooses them."""
    return frozenset(workflow.reference for workflow in offered_by_name(listed).values())
