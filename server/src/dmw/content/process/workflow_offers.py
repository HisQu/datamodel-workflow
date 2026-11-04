"""Which Workflows a project offers (workflow-names design WN-5; Johannes, 3 Nov 23:48: "we
don'T show all the deprecated workflows but the correct new ones ntead"). Pure.

One Workflow per name, the name compared without regard to case and runs of spaces
(`workflow_name_key`, WN-1). The project's own come before its pinned libraries', and a
nearer library before a farther one, as a run resolves pins (PG-5). Of two in one module,
which a tree could hold before the rule, the one made last wins: item IDs are UUIDv7.

Every list asks this one policy: the Workflows page, the start menus, the pickers and the
start-from-entry chooser (`process_listing.py`), and search (`process_discovery.py`). A new
Workflow's save continues the Workflow it offers (`named_versions.py`).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dmw.kernel.ids import ProjectId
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


def offered_by_name(listed: Iterable[ListedWorkflow]) -> dict[str, ListedWorkflow]:
    """The Workflow offered under each name, by `workflow_name_key`. `listed` comes in the
    order a run resolves pins: the project's own first, then each pinned library, nearest
    first."""
    offered: dict[str, ListedWorkflow] = {}
    for workflow in listed:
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
