"""The item versions a run of a Workflow reads through reviewed definitions (PG-5, JD-2).

A run resolves the pins inside reviewed items where their blob is, in the content version
and the library versions it pins (`SearchedModules`). This collects what those pins name:
the Workflow, its sub-workflows and steps as flattening resolves them, and every exact
version their definitions pin, transitively. References a caller names pass the reference
scope instead (`ProjectLibraryService.may_reference`). Synchronous, for worker threads.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.domain.project_items import ProcessItemVersion
from dmw.content.project.project_repository import item_version_from
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content.process.flattening import FlatWorkflow
    from dmw.content.project.item_files import ItemFileCodec
    from dmw.content.services.process.project_libraries import SearchedModules

MAXIMUM_RUN_VERSIONS: Final = 10_000
"""Item versions one Workflow's pins name at most; a larger closure is a stored-content
problem, so the walk stops there."""


def run_versions(
    flat: FlatWorkflow, modules: SearchedModules, codec: ItemFileCodec
) -> frozenset[VersionRef]:
    """The flattened Workflow's own versions and every version their definitions pin, read
    as a run reads them through `modules`."""
    pending = [flat.workflow, *flat.sub_workflows.values(), *(step.step for step in flat.steps)]
    found: set[VersionRef] = set()
    while pending and len(found) < MAXIMUM_RUN_VERSIONS:
        reference = pending.pop()
        if reference in found:
            continue
        found.add(reference)
        item = item_version_from(modules.read_blob, reference, codec)
        if isinstance(item, ProcessItemVersion):
            pending.extend(_exact_pins(item.content.model_dump(mode="json")))
    return frozenset(found)


def _exact_pins(value: JsonValue) -> list[VersionRef]:
    """Every string of a definition that is an exact item version reference."""
    match value:
        case str():
            try:
                return [VersionRef.parse(value)]
            except DmwError:
                return []
        case list():
            return [pin for member in value for pin in _exact_pins(member)]
        case dict():
            return [pin for member in value.values() for pin in _exact_pins(member)]
        case _:
            return []
