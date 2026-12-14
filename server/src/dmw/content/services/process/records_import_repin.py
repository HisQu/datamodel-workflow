"""Source connections move to the records import their project now offers (imports as Runs;
the orchestrator's question "Imports: yes to moving the old collections by a proven
migration?", answered by Johannes on 14 Dec 13:09: "Yes get it all done pls and ship today if
possible so maybe even felix can test it right awa").

Before this release the upload form offered "Update the corpus from document records" in its
first version, which states no purpose, so the file-kind rule reads it as an import of
documents and refuses a records upload there (`import_kind_mismatch`). Its next version imports
document records (purpose `import_document_records`). At every start, after the DMW library's
pin in each project (`dmw_library.keep_every_project_pinning`), each connection pinned to an
earlier version of a Workflow whose version its project offers now imports document records
moves to that version, if its source holds document records or nothing yet. One that holds
documents stays: the earlier version takes documents, as before. A project still waiting for
the library update offers no such version, so its connections move at a later start.

Only the connection's pin changes (`SourceConnectionService.repin`, conditional on the pin it
read): a Run started already runs the version it started with, which stays runnable (retired
items run, PG-6); a request no Run took yet starts on the new version. A second start finds
nothing to move. Counts only are logged, never names or contents.

Temporary: once live's log shows "Records imports: nothing to move" on a deploy, delete this
module and its call in `dmw_library.py`.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.content.git_host.import_kinds import upload_kind
from dmw.content.process.workflow_purposes import WorkflowPurpose
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.problem_causes import ImportFileKind
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.kernel.structured_logging import log_fields

if TYPE_CHECKING:
    from dmw.content.git_host.connection_records import SourceConnection
    from dmw.content.services.content_module import ContentModule
    from dmw.kernel.ids import ProjectId

_logger: Final = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class RecordsImportRepin:
    """What one start did, by count."""

    moved: int = 0
    kept_documents: int = 0
    """Pinned to an earlier version, but their source holds documents, which it takes."""
    unreadable: int = 0
    """Their pinned version or their source's head could not be read; tried again next start."""

    @property
    def nothing_to_move(self) -> bool:
        """Nothing moved and nothing waits to be read again; kept ones stay as they are."""
        return self.moved == 0 and self.unreadable == 0


async def repin_records_imports(content: ContentModule, basis: ProjectId) -> RecordsImportRepin:
    """Move every connection this start can (`basis`: the DMW project, which holds the
    library); the counts, also logged."""
    offered: dict[ProjectId, dict[str, VersionRef]] = {}
    moved = kept = unreadable = 0
    for connection in await content.source_connections.all_connections():
        try:
            pinned = VersionRef.parse(connection.workflow)
            if (await content.process_items.open_workflow(pinned)).purpose is (
                WorkflowPurpose.IMPORT_DOCUMENT_RECORDS
            ):
                continue
            project = (await content.hosting.describe(connection.source_id)).project_id
            if project not in offered:
                offered[project] = await _records_imports(content, project, basis)
            target = offered[project].get(str(pinned.item_id))
            if target is None:
                continue
            if await _holds_documents(content, connection):
                kept += 1
                continue
        except DmwError as error:
            if error.code not in _UNREADABLE:
                raise
            unreadable += 1
            continue
        if await content.source_connections.repin(
            connection.source_id, connection.connection_id, pinned=str(pinned), to=str(target)
        ):
            moved += 1
    report = RecordsImportRepin(moved=moved, kept_documents=kept, unreadable=unreadable)
    message = (
        "Records imports: nothing to move"
        if report.nothing_to_move
        else "Records imports: connections moved"
    )
    _logger.info(message, extra=log_fields(moved=moved, kept_documents=kept, unreadable=unreadable))
    return report


_UNREADABLE: Final = frozenset(
    {
        ErrorCode.RESOURCE_NOT_FOUND,
        ErrorCode.STORED_CONTENT_INVALID,
        ErrorCode.CONTENT_LIMIT_EXCEEDED,
    }
)


async def _records_imports(
    content: ContentModule, project: ProjectId, basis: ProjectId
) -> dict[str, VersionRef]:
    """The DMW library's records imports the project offers, by item."""
    version = await content.project_content.latest_version(project)
    listing = await content.process_contracts.list_workflows(version, text_filter=None)
    return {
        str(entry.reference.item_id): entry.reference
        for entry in listing.workflows
        if entry.library == basis and entry.purpose is WorkflowPurpose.IMPORT_DOCUMENT_RECORDS
    }


async def _holds_documents(content: ContentModule, connection: SourceConnection) -> bool:
    head = await content.hosting.branch_head(connection.source_id, connection.branch)
    if head is None:
        return False
    tree = await content.source_versions.tree(
        CollectionVersionRef(collection_id=connection.source_id, commit=head), ()
    )
    return upload_kind([file.path for file in tree.selected()]) is ImportFileKind.DOCUMENTS
