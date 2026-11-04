"""Which Workflows a project offers (workflow-names design WN-5). Pure."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dmw.kernel.ids import ProjectId
    from dmw.kernel.refs import VersionRef


def workflow_name_key(name: str) -> str:
    return name


@dataclass(frozen=True, slots=True)
class ListedWorkflow:
    reference: VersionRef
    name: str
    library: ProjectId | None = None


def offered_workflows(listed: Iterable[ListedWorkflow]) -> frozenset[VersionRef]:
    return frozenset(workflow.reference for workflow in listed)
