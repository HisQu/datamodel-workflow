"""A Workflow as a run reads it through reviewed definitions (PG-5, JD-2).

A run resolves the pins inside reviewed items where their blob is, in the content version
and the library versions it pins (`SearchedModules`). `flatten_in` gives the Workflow's
steps as one sequence, resolved there. `run_versions` collects what those pins name: the
Workflow, its sub-workflows and steps as flattening resolves them, and every exact
version their definitions pin in structured fields for a run (`structured_references`,
`ReferencePurpose.RUN`: not where an item comes from), transitively, each only if it
resolves there. References a caller names pass the reference scope instead
(`ProjectLibraryService.may_reference`). Synchronous, for worker threads.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.domain.project_items import ProcessItemVersion
from dmw.content.process.definition_references import (
    ReferencePurpose,
    floating_items,
    structured_references,
)
from dmw.content.process.flattening import flatten_workflow
from dmw.content.project.project_repository import item_version_from
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from dmw.content.process.datatypes.type_model import TypeModel
    from dmw.content.process.definition_files import ProcessContent
    from dmw.content.process.flattening import DefinitionReader, FlatWorkflow
    from dmw.content.project.item_files import ItemFileCodec
    from dmw.content.services.process.project_libraries import SearchedModules

MAXIMUM_RUN_VERSIONS: Final = 10_000
"""Item versions one Workflow's pins name at most; a larger closure is a stored-content
problem, so the walk stops there."""


def definition_reader(modules: SearchedModules, codec: ItemFileCodec) -> DefinitionReader:
    """Reads a pinned definition where a run finds it, in `modules`."""

    def read(pinned: VersionRef) -> ProcessContent | None:
        # A library that cannot be searched fails the run with its own cause.
        item_version = item_version_from(modules.read_blob, pinned, codec)
        return item_version.content if isinstance(item_version, ProcessItemVersion) else None

    return read


def flatten_in(
    modules: SearchedModules, reference: VersionRef, codec: ItemFileCodec
) -> FlatWorkflow:
    """The Workflow's steps as one sequence, its pins found in `modules`."""
    return flatten_workflow(
        reference,
        definition_reader(modules, codec),
        maximum_depth=codec.definition_limits.maximum_workflow_depth,
    )


def run_versions(
    flat: FlatWorkflow, modules: SearchedModules, codec: ItemFileCodec, types: TypeModel
) -> frozenset[VersionRef]:
    """The flattened Workflow's own versions and every version their definitions pin, read
    as a run reads them through `modules`; `types` are the data types a declared default is
    read against."""
    found = {flat.workflow, *flat.sub_workflows.values(), *(step.step for step in flat.steps)}
    pending = list(found)
    while pending and len(found) < MAXIMUM_RUN_VERSIONS:
        item = item_version_from(modules.read_blob, pending.pop(), codec)
        if not isinstance(item, ProcessItemVersion):
            continue
        for _path, text in structured_references(
            item.content, {}, purpose=ReferencePurpose.RUN, types=types
        ):
            pinned = VersionRef.parse(text)
            if (
                pinned not in found
                and item_version_from(modules.read_blob, pinned, codec) is not None
            ):
                found.add(pinned)
                pending.append(pinned)
    return frozenset(found)


def run_reads(
    flat: FlatWorkflow, modules: SearchedModules, codec: ItemFileCodec, types: TypeModel
) -> frozenset[ItemId]:
    """Every item a run of the flattened Workflow reads: the items of its pinned versions,
    and the items their floating `item` selectors name, which resolve at the run's content
    version (W-5)."""
    reads: set[ItemId] = set()
    for pinned in run_versions(flat, modules, codec, types):
        reads.add(pinned.item_id)
        item = item_version_from(modules.read_blob, pinned, codec)
        if isinstance(item, ProcessItemVersion):
            reads.update(ItemId.parse(text) for text in floating_items(item.content))
    return frozenset(reads)
