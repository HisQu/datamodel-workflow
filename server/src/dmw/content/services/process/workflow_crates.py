"""One Workflow version as a draft Workflow RO-Crate (process-governance.md GW-11): what the
packager (`ontology_releases/workflow_crate.py`) is given, read as a run reads it.

At a content version, the Workflow's pinned closure is what a run of it reads: its flattened
steps and sub-workflows, every exact version their definitions pin (`run_closure`) and the
current version of each item their floating `item` selectors name (W-5), each where the
content version or a library it pins holds it (PG-5); then the data model it is checked
against, the ontology modules of its closure (`ClosureView.WHOLE`) and the shapes it sees.
Role selectors are not resolved yet. The process graph is the content version's, which
`ProcessGraphService` builds. Derived data: nothing is written.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.domain.project_items import ProcessItemVersion
from dmw.content.ontology_releases.workflow_crate import (
    CrateFile,
    CrateWorkflow,
    crate_path,
    workflow_crate,
)
from dmw.content.process.declarations.workflow_declarations import workflow_declarations
from dmw.content.process.definition_references import floating_items
from dmw.content.process.workflows import WorkflowContent
from dmw.content.project.item_edits import file_suffix_of
from dmw.content.project.item_kinds import ITEM_KIND_LAYOUTS, ProjectItemKind
from dmw.content.project.project_repository import item_version_from
from dmw.content.services.process.model_closure import ClosureView, model_closure, version_types
from dmw.content.services.process.process_listing import flat_step_declarations
from dmw.content.services.process.run_versions import (
    definition_reader,
    flatten_in,
    run_closure,
    workflow_roots,
)
from dmw.content.services.process.version_catalog import searched_modules
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import datetime

    from dmw.content.domain.project_items import ProjectItemVersion
    from dmw.content.services.context import ContentContext
    from dmw.content.services.process.version_catalog import SearchedModules
    from dmw.kernel.refs import CollectionVersionRef, VersionRef


def workflow_crate_at(
    context: ContentContext,
    version: CollectionVersionRef,
    workflow: VersionRef,
    committed_at: datetime,
    process_graph: Callable[[ProcessItemVersion | None], bytes],
) -> bytes:
    """The crate's zip, for a worker thread: `workflow` at `version`, made at `committed_at`,
    with the content version's `process_graph`, the exported version standing in for its
    item's where the project holds another. `RESOURCE_NOT_FOUND` for a reference that is
    no Workflow version there."""
    codec = context.item_files
    searched = searched_modules(context, version)
    main = item_version_from(searched.read_blob, workflow, codec)
    if not (isinstance(main, ProcessItemVersion) and isinstance(main.content, WorkflowContent)):
        raise DmwError(
            ErrorCode.RESOURCE_NOT_FOUND,
            "No Workflow version matches this reference.",
            details={"resource_kind": "workflow", "reference": str(workflow)},
        )
    flat = flatten_in(searched, workflow, codec)
    closure = run_closure(workflow_roots(flat), searched, codec, version_types(context, version))
    found = {reference: item for reference, item in closure.items() if item is not None}
    floating_ids = {
        ItemId.parse(text)
        for item in found.values()
        if isinstance(item, ProcessItemVersion)
        for text in floating_items(item.content)
    }
    for item_id in sorted(floating_ids, key=str):
        reference = searched.stored_item(ProjectItemKind, item_id)
        floating = (
            None if reference is None else item_version_from(searched.read_blob, reference, codec)
        )
        if reference is not None and floating is not None:
            found[reference] = floating
    files = [_file(searched, reference, item) for reference, item in found.items()]
    files += [
        _stored(module.reference, ProjectItemKind.ONTOLOGY_MODULE, module.content)
        for module in model_closure(context, version).view_modules(ClosureView.WHOLE)
    ]
    files += [
        _stored(item.reference, ProjectItemKind.SHAPES, item.content)
        for item in searched.items(ProjectItemKind.SHAPES)
    ]
    declarations = workflow_declarations(
        main.content,
        flat,
        flat_step_declarations(context, searched, flat),
        definition_reader(searched, codec),
    )
    crate = CrateWorkflow(
        file=_file(searched, workflow, main),
        content=main.content,
        declarations=declarations,
        content_version=version,
        committed_at=committed_at,
    )
    own = searched.own_item((ProjectItemKind.WORKFLOW,), workflow.item_id)
    graph = process_graph(main if own is not None and own != workflow else None)
    return workflow_crate(crate, files, graph)


def _file(searched: SearchedModules, reference: VersionRef, item: ProjectItemVersion) -> CrateFile:
    content = searched.read_blob(reference.version)
    if content is None:  # it was read from this blob just now
        raise DmwError(
            ErrorCode.STORED_CONTENT_INVALID,
            "An item version of the Workflow's closure could not be read again.",
            details={"reference": str(reference)},
        )
    suffix = file_suffix_of(item.content) if isinstance(item, ProcessItemVersion) else None
    return _stored(reference, item.kind, content, suffix)


def _stored(
    reference: VersionRef, kind: ProjectItemKind, content: bytes, suffix: str | None = None
) -> CrateFile:
    layout = ITEM_KIND_LAYOUTS[kind]
    path = crate_path(layout.directory.text, reference, suffix or layout.suffix)
    return CrateFile(path=path, reference=reference, kind=kind.value, content=content)
