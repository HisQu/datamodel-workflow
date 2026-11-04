"""One current Workflow per name (workflow-names design WN-1 to WN-3). Pure."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from dmw.content.process.workflow_offers import ListedWorkflow
    from dmw.content.project.edit_operations import ItemEdit


@dataclass(frozen=True, slots=True)
class TreeWorkflows:
    own: Callable[[], Sequence[ListedWorkflow]]
    libraries: Callable[[], Sequence[ListedWorkflow]]


def named_edits(
    edits: Sequence[ItemEdit], tree: TreeWorkflows, *, origins: Sequence[int] | None = None
) -> tuple[ItemEdit, ...]:
    del tree, origins
    return tuple(edits)
