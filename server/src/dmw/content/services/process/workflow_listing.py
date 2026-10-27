"""The Workflows a project can run at a content version: its own and its libraries', each
marked with what a picker needs (PG-5, content.md D-18). Synchronous, for worker threads.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.content.process.definition_files import parse_definition
from dmw.content.process.steps import reads_source_version
from dmw.content.process.workflows import WorkflowContent
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.project.project_repository import list_item_files
from dmw.content.services.process.run_versions import flatten_in
from dmw.content.versioning.blob_reads import required_blob
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import CollectionVersionRef, VersionRef

if TYPE_CHECKING:
    from dmw.content.services.context import ContentContext
    from dmw.content.services.process.project_libraries import SearchedModules
    from dmw.kernel.ids import ProjectId


@dataclass(frozen=True, slots=True)
class WorkflowListingEntry:
    reference: VersionRef
    name: str
    description: str
    step_count: int
    library: ProjectId | None = None
    """The library project the Workflow comes from; `None` for the project's own (PG-5)."""
    reads_source_version: bool = False
    """A step reads the bound source version: the Workflow can update a corpus from a
    hosted source (content.md D-18)."""
    runs_in_project: bool = True
    """The project runs it: one of its own, or a library Workflow its bindings name
    (`workflows`, PG-5). Other library Workflows can run too; pickers offer these first."""


@dataclass(frozen=True, slots=True)
class WorkflowListing:
    """The Workflows of one model version, in creation order: a project's library."""

    version: CollectionVersionRef
    workflows: tuple[WorkflowListingEntry, ...]


def workflow_entries(  # noqa: PLR0913 - one module version and what its entries mark
    context: ContentContext,
    searched: SearchedModules,
    version: CollectionVersionRef,
    library: ProjectId | None,
    *,
    needle: str,
    named: frozenset[str],
) -> list[WorkflowListingEntry]:
    """The Workflows of one module version whose name or description holds `needle`;
    `named`, the library Workflows the project's bindings say it runs."""
    store = context.open_store(version.collection_id)
    entries: list[WorkflowListingEntry] = []
    for item_file in list_item_files(store, version.commit):
        if item_file.location.kind is not ProjectItemKind.WORKFLOW:
            continue
        workflow = parse_definition(required_blob(store, item_file.file.blob)).content
        if not isinstance(workflow, WorkflowContent):
            continue
        if needle and needle not in f"{workflow.name}\n{workflow.description}".casefold():
            continue
        reference = VersionRef(item_id=item_file.location.item_id, version=item_file.file.blob)
        entries.append(
            WorkflowListingEntry(
                reference=reference,
                name=workflow.name,
                description=workflow.description,
                step_count=len(workflow.steps),
                library=library,
                reads_source_version=_reads_source_version(context, searched, reference),
                runs_in_project=library is None or str(reference.item_id) in named,
            )
        )
    return entries


def _reads_source_version(
    context: ContentContext, searched: SearchedModules, reference: VersionRef
) -> bool:
    """Whether a step of the flattened Workflow, sub-workflows included, reads the bound
    source version; `False` for a Workflow whose pins do not resolve."""
    try:
        plan = flatten_in(searched, reference, context.item_files)
    except DmwError:
        return False
    return any(reads_source_version(step.definition) for step in plan.steps)
