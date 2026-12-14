"""Source connections move to the import Workflow version their project offers now (imports as
Runs; the orchestrator's question "Imports: yes to moving the old collections by a proven
migration?", answered by Johannes on 14 Dec 13:09: "Yes get it all done pls and ship today if
possible so maybe even felix can test it right awa").

A connection pins the version of the import Workflow its uploads run. Before this release
the upload form offered the first version of "Update the corpus from document records", which
states no purpose, so the file-kind rule reads it as an import of documents and refuses a
records upload there (`import_kind_mismatch`); and both of the DMW library's import Workflows
ended at a proposal that a curator had to merge elsewhere, while the Run said its goal was
met. Their versions in this release merge in the Run. So at every start, after the DMW
library's pin in each project (`dmw_library.keep_every_project_pinning`), each connection
pinned to an earlier version of an import Workflow of the DMW library moves to the version its
project offers, if that version takes the kind of file the source holds (or it holds nothing
yet). One whose source holds the other kind stays, as its version takes that kind. A project
still waiting for the library update offers no newer version, so its connections move at a
later start.

Only the connection's pin changes (`SourceConnectionService.repin`, conditional on the pin it
read): a Run started already runs the version it started with, which stays runnable (retired
items run, PG-6); a request no Run took yet starts on the new version. A second start finds
nothing to move. Counts only are logged, never names or contents.

Temporary: once live's log shows "Import connections: nothing to move" on a deploy, delete this
module and its call in `dmw_library.py`.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.content.git_host.import_kinds import upload_kind, workflow_import_kind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.kernel.structured_logging import log_fields

if TYPE_CHECKING:
    from dmw.content.git_host.connection_records import SourceConnection
    from dmw.content.services.content_module import ContentModule
    from dmw.kernel.ids import ProjectId
    from dmw.kernel.problem_causes import ImportFileKind

_logger: Final = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class ImportConnectionsRepin:
    """What one start did, by count."""

    moved: int = 0
    kept_other_kind: int = 0
    """Pinned to an earlier version, but their source holds the kind of file the offered
    version does not take; their own version takes it."""
    unreadable: int = 0
    """Their source's head could not be read; tried again at the next start."""

    @property
    def nothing_to_move(self) -> bool:
        """Nothing moved and nothing waits to be read again; kept ones stay as they are."""
        return self.moved == 0 and self.unreadable == 0


@dataclass(frozen=True, slots=True)
class _Offered:
    reference: VersionRef
    kind: ImportFileKind


async def repin_import_connections(
    content: ContentModule, basis: ProjectId
) -> ImportConnectionsRepin:
    """Move every connection this start can (`basis`: the DMW project, which holds the
    library); the counts, also logged."""
    offered: dict[ProjectId, dict[str, _Offered]] = {}
    moved = kept = unreadable = 0
    for connection in await content.source_connections.all_connections():
        try:
            pinned = VersionRef.parse(connection.workflow)
            project = (await content.hosting.describe(connection.source_id)).project_id
            if project not in offered:
                offered[project] = await _library_imports(content, project, basis)
            target = offered[project].get(str(pinned.item_id))
            if target is None or target.reference == pinned:
                continue
            held = await _held_kind(content, connection)
            if held is not None and held is not target.kind:
                kept += 1
                continue
        except DmwError as error:
            if error.code not in _UNREADABLE:
                raise
            unreadable += 1
            continue
        if await content.source_connections.repin(
            connection.source_id,
            connection.connection_id,
            pinned=str(pinned),
            to=str(target.reference),
        ):
            moved += 1
    report = ImportConnectionsRepin(moved=moved, kept_other_kind=kept, unreadable=unreadable)
    message = (
        "Import connections: nothing to move"
        if report.nothing_to_move
        else "Import connections: moved"
    )
    _logger.info(
        message, extra=log_fields(moved=moved, kept_other_kind=kept, unreadable=unreadable)
    )
    return report


_UNREADABLE: Final = frozenset(
    {
        ErrorCode.RESOURCE_NOT_FOUND,
        ErrorCode.STORED_CONTENT_INVALID,
        ErrorCode.CONTENT_LIMIT_EXCEEDED,
    }
)


async def _library_imports(
    content: ContentModule, project: ProjectId, basis: ProjectId
) -> dict[str, _Offered]:
    """The DMW library's import Workflows the project offers, by item, with the kind each takes."""
    version = await content.project_content.latest_version(project)
    listing = await content.process_contracts.list_workflows(version, text_filter=None)
    return {
        str(entry.reference.item_id): _Offered(entry.reference, workflow_import_kind(entry.purpose))
        for entry in listing.workflows
        if entry.library == basis and entry.reads_source_version and not entry.abstract
    }


async def _held_kind(content: ContentModule, connection: SourceConnection) -> ImportFileKind | None:
    """The kind of file the connection's source holds; `None` while it holds nothing."""
    head = await content.hosting.branch_head(connection.source_id, connection.branch)
    if head is None:
        return None
    tree = await content.source_versions.tree(
        CollectionVersionRef(collection_id=connection.source_id, commit=head), ()
    )
    return upload_kind([file.path for file in tree.selected()])
