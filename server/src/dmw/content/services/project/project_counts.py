"""How much of project content one project holds, as aggregate numbers only: the documents of
its corpora, its own process items and the items of other projects they pin, and its change
sets by what happened to them. Read-only: it reads records and repositories and writes
nothing. Used by `dmw-usage-counts` (dmw.usage_counts); no title, text or person leaves here.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.content.corpus.corpus_repository import document_references
from dmw.content.domain.change_sets import ChangeSetEvent, ChangeSetState
from dmw.content.domain.collections import CollectionKind
from dmw.content.persistence.mongo import MongoContentRecords
from dmw.content.process.definition_references import ReferencePurpose, possible_pins
from dmw.content.project.item_files import read_item_file
from dmw.content.project.project_repository import list_item_files
from dmw.content.versioning.blob_reads import required_blob
from dmw.content.versioning.pygit2_store import CommitterIdentity, Pygit2VersionStoreProvider
from dmw.content.versioning.repository_layout import branch_reference
from dmw.kernel.checks import CheckStatus
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import CollectionVersionRef, VersionRef

if TYPE_CHECKING:
    from dmw.content.domain.change_sets import ChangeSetRecord
    from dmw.content.domain.collections import CollectionRecord
    from dmw.content.persistence.ports import ContentRecords
    from dmw.content.versioning.ports import VersionStore, VersionStoreProvider
    from dmw.kernel.config import ContentSettings
    from dmw.kernel.ids import ProjectId
    from dmw.kernel.persistence.ports import DatabaseConnection

MAXIMUM_COUNTED_CHANGE_SETS: Final = 1_000_000
"""Per collection. A count that reaches it fails rather than undercounts."""


@dataclass(frozen=True, slots=True, kw_only=True)
class ChangeSetCounts:
    """Every change set of the project's collections, by DMW's change-set state machine
    (`CHANGE_SET_STATE_MACHINE`)."""

    opened: int
    """Every change set, whatever its state now."""
    merged: int
    """In state `merged` now (a merge is final)."""
    sent_back: int
    """With at least one `send_back` event in its history, whatever its state now."""
    scrapped: int
    """In state `scrapped` now (a reopened one is counted by its state now)."""
    open_now: int
    """In state `open` or `sent_back` now: neither merged nor scrapped."""
    with_failing_check: int
    """With at least one stored check run, on any of its heads, that has a result of status
    `fail` (`CheckRun.results`: the model's checks and the process graph's)."""


@dataclass(frozen=True, slots=True, kw_only=True)
class ProjectContentCounts:
    corpus_documents: int
    """Documents at the main head of each of the project's corpora not archived (D-3: one
    file per document under `documents/`)."""
    corpora: int
    own_process_items: int
    """Distinct items at the main head of the project's content repository, of every kind
    (process definitions, ontology modules, shapes, questions, examples)."""
    pinned_items_of_other_projects: int
    """Distinct items the project's own items pin (exact references a run executes,
    `ReferencePurpose.RUN`, lineage left out) that are not its own: the library items it
    reuses."""
    change_sets: ChangeSetCounts


@dataclass(frozen=True, slots=True)
class ProjectContentCounter:
    """Counts over the records and repositories it is given. It calls only reads: give it a
    read-only connection and repositories on a read-only file system, and it cannot write."""

    records: ContentRecords
    provider: VersionStoreProvider
    main_branch_name: str

    async def project_ids(self) -> frozenset[ProjectId]:
        """Every project that has a project-content collection."""
        return frozenset(
            collection.project_id
            for collection in await self.records.collections.list_of_kind(
                CollectionKind.PROJECT_CONTENT
            )
        )

    async def counts(self, project_id: ProjectId) -> ProjectContentCounts:
        """The project's counts. Git reads are synchronous and short; they run in line,
        since the caller is a one-off command, not the server."""
        return await _project_content_counts(
            self.records,
            self.provider,
            main_branch_name=self.main_branch_name,
            project_id=project_id,
        )


def build_project_content_counter(
    settings: ContentSettings, connection: DatabaseConnection
) -> ProjectContentCounter:
    """The counter over the configured repositories and `connection`. No I/O; no index is
    made and no repository is created (only `open` is ever called)."""
    provider = Pygit2VersionStoreProvider(
        root_directory=settings.repositories_root_directory,
        main_branch_name=settings.main_branch_name,
        committer=CommitterIdentity(name=settings.committer_name, email=settings.committer_email),
        synchronise_writes_to_disk=False,
    )
    return ProjectContentCounter(
        MongoContentRecords(connection), provider, settings.main_branch_name
    )


async def _project_content_counts(
    records: ContentRecords,
    provider: VersionStoreProvider,
    *,
    main_branch_name: str,
    project_id: ProjectId,
) -> ProjectContentCounts:
    collections = {
        kind: await records.collections.list_for_project(project_id, kind)
        for kind in CollectionKind
    }
    corpora = [c for c in collections[CollectionKind.CORPUS] if c.archived_at is None]
    documents = 0
    for corpus in corpora:
        version = _main_version(provider, corpus, main_branch_name)
        if version is not None:
            store, ref = version
            documents += sum(1 for _ in document_references(store, ref))
    own, pinned = 0, 0
    for content in collections[CollectionKind.PROJECT_CONTENT]:
        version = _main_version(provider, content, main_branch_name)
        if version is not None:
            own_ids, pinned_ids = _items_and_pins(*version)
            own += len(own_ids)
            pinned += len(pinned_ids - own_ids)
    change_sets = [
        record
        for kind_collections in collections.values()
        for collection in kind_collections
        for record in await _change_sets(records, collection)
    ]
    return ProjectContentCounts(
        corpus_documents=documents,
        corpora=len(corpora),
        own_process_items=own,
        pinned_items_of_other_projects=pinned,
        change_sets=await _change_set_counts(records, change_sets),
    )


def _main_version(
    provider: VersionStoreProvider, collection: CollectionRecord, main_branch_name: str
) -> tuple[VersionStore, CollectionVersionRef] | None:
    store = provider.open(collection.collection_id)
    head = store.read_reference(branch_reference(main_branch_name))
    if head is None:
        return None
    return store, CollectionVersionRef(collection_id=collection.collection_id, commit=head)


def _items_and_pins(
    store: VersionStore, version: CollectionVersionRef
) -> tuple[frozenset[str], frozenset[str]]:
    own: set[str] = set()
    pinned: set[str] = set()
    for item_file in list_item_files(store, version.commit):
        own.add(str(item_file.location.item_id))
        content = read_item_file(required_blob(store, item_file.file.blob)).content
        pinned.update(
            str(VersionRef.parse(reference).item_id)
            for _path, reference in possible_pins(content, purpose=ReferencePurpose.RUN)
        )
    return frozenset(own), frozenset(pinned)


async def _change_sets(
    records: ContentRecords, collection: CollectionRecord
) -> list[ChangeSetRecord]:
    found = await records.change_sets.list_for_collection(
        collection.collection_id,
        None,
        MAXIMUM_COUNTED_CHANGE_SETS,
        with_pending_proposals=True,
    )
    if len(found) >= MAXIMUM_COUNTED_CHANGE_SETS:
        raise DmwError(
            ErrorCode.CONTENT_LIMIT_EXCEEDED,
            "Too many change sets to count.",
            details={"limit": MAXIMUM_COUNTED_CHANGE_SETS},
        )
    return found


async def _change_set_counts(
    records: ContentRecords, change_sets: list[ChangeSetRecord]
) -> ChangeSetCounts:
    failing = 0
    for record in change_sets:
        runs = await records.check_runs.list_for_change_set(record.change_set_id)
        if any(r.status is CheckStatus.FAILED for run in runs for r in run.results):
            failing += 1
    return ChangeSetCounts(
        opened=len(change_sets),
        merged=sum(r.state is ChangeSetState.MERGED for r in change_sets),
        sent_back=sum(
            any(e.event is ChangeSetEvent.SEND_BACK for e in r.history) for r in change_sets
        ),
        scrapped=sum(r.state is ChangeSetState.SCRAPPED for r in change_sets),
        open_now=sum(
            r.state in {ChangeSetState.OPEN, ChangeSetState.SENT_BACK} for r in change_sets
        ),
        with_failing_check=failing,
    )
