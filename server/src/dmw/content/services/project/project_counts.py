"""How much of project content one project holds, as aggregate numbers only: the documents of
its corpora, its own items and the library items it uses, and its change sets by what happened
to them. Read-only: it reads records and repositories and writes nothing. Used by
`dmw-usage-counts` (dmw.usage_counts); no title, text or person leaves here.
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
from dmw.content.services.process.project_libraries import read_bindings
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
    from dmw.kernel.ids import ProjectId, UserId
    from dmw.kernel.persistence.ports import DatabaseConnection

MAXIMUM_COUNTED_CHANGE_SETS: Final = 1_000_000
"""Per collection. A count that reaches it fails rather than undercounts."""


@dataclass(frozen=True, slots=True, kw_only=True)
class ChangeSetCounts:
    """Every change set of the project's collections, by DMW's change-set state machine
    (`CHANGE_SET_STATE_MACHINE`), the installation's and the replayed ones included; the
    last two fields say how many of them those are."""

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
    """With at least one stored check run that has a result of status `fail`
    (`CheckRun.results`: the model's checks and the process graph's), on any version checked
    for it: its heads, and its base where a review asked for the base's checks, so a failure
    already on the base counts too."""
    opened_by_installation: int
    """Of `opened`, those the installation's own account opened: system changes such as the
    DMW library's updates and the move to a new process ontology, opened by no person."""
    replayed: int
    """Of `opened`, those loaded with a recorded review history (a seed replaying a project's
    past), not proposed on this server."""


@dataclass(frozen=True, slots=True, kw_only=True)
class ProjectContentCounts:
    corpus_documents: int
    """Documents at the main head of each of the project's corpora not archived (D-3: one
    file per document under `documents/`)."""
    corpora: int
    own_items: int
    """Distinct items at the main head of the project's content repository, of every kind:
    process definitions, ontology modules, shapes, competency questions, few-shot examples,
    and what the project's start wrote (its bindings and starter copies)."""
    own_process_definitions: int
    """Of `own_items`, the process definitions (`ProjectItemKind.is_process_definition`):
    prompts, label lists, steps, Workflows, tools, skills, artifacts, capability overrides."""
    library_items_used: int
    """Distinct items not the project's own that it uses: those its own items pin (exact
    references a run executes, `ReferencePurpose.RUN`, lineage left out), the library
    Workflows its bindings run, and the items bound to its roles."""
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

    async def counts(
        self, project_id: ProjectId, *, installation: UserId | None
    ) -> ProjectContentCounts:
        """The project's counts; `installation` is the installation's own account, if made.
        Git reads are synchronous and short; they run in line, since the caller is a one-off
        command, not the server."""
        collections = {
            kind: await self.records.collections.list_for_project(project_id, kind)
            for kind in CollectionKind
        }
        corpora = [c for c in collections[CollectionKind.CORPUS] if c.archived_at is None]
        documents = 0
        for corpus in corpora:
            version = self._main_version(corpus)
            if version is not None:
                documents += sum(1 for _ in document_references(*version))
        items = self._item_counts(collections[CollectionKind.PROJECT_CONTENT])
        change_sets = [
            record
            for kind_collections in collections.values()
            for collection in kind_collections
            for record in await self._change_sets(collection)
        ]
        return ProjectContentCounts(
            corpus_documents=documents,
            corpora=len(corpora),
            own_items=items.own,
            own_process_definitions=items.own_process_definitions,
            library_items_used=len(items.used_of_others),
            change_sets=await self._change_set_counts(change_sets, installation),
        )

    async def items_used(
        self, project_id: ProjectId, *, run: frozenset[str] = frozenset()
    ) -> frozenset[str]:
        """The IDs of the items not its own that the project uses: those `library_items_used`
        counts (what its own items pin, `ReferencePurpose.RUN`, lineage left out; the library
        Workflows its bindings run; the items bound to its roles), and of `run`, the IDs of
        Workflows its Runs were started from, those not its own."""
        contents = await self.records.collections.list_for_project(
            project_id, CollectionKind.PROJECT_CONTENT
        )
        return self._item_counts(contents).used_of_others_with(run)

    def _item_counts(self, contents: list[CollectionRecord]) -> _ItemCounts:
        items = _ItemCounts()
        for content in contents:
            version = self._main_version(content)
            if version is not None:
                items.add(*version)
        return items

    def _main_version(
        self, collection: CollectionRecord
    ) -> tuple[VersionStore, CollectionVersionRef] | None:
        store = self.provider.open(collection.collection_id)
        head = store.read_reference(branch_reference(self.main_branch_name))
        if head is None:
            return None
        return store, CollectionVersionRef(collection_id=collection.collection_id, commit=head)

    async def _change_sets(self, collection: CollectionRecord) -> list[ChangeSetRecord]:
        found = await self.records.change_sets.list_for_collection(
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
        self, change_sets: list[ChangeSetRecord], installation: UserId | None
    ) -> ChangeSetCounts:
        failing = 0
        for record in change_sets:
            runs = await self.records.check_runs.list_for_change_set(record.change_set_id)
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
            opened_by_installation=sum(r.opened_by == installation for r in change_sets),
            replayed=sum(r.imported_review_history is not None for r in change_sets),
        )


class _ItemCounts:
    """Own items and the items they use, over the project's content repositories."""

    def __init__(self) -> None:
        self._own: set[str] = set()
        self._own_process_definitions: set[str] = set()
        self._used: set[str] = set()

    def add(self, store: VersionStore, version: CollectionVersionRef) -> None:
        for item_file in list_item_files(store, version.commit):
            item_id = str(item_file.location.item_id)
            self._own.add(item_id)
            if item_file.location.kind.is_process_definition:
                self._own_process_definitions.add(item_id)
            content = read_item_file(required_blob(store, item_file.file.blob)).content
            self._used.update(
                str(VersionRef.parse(reference).item_id)
                for _path, reference in possible_pins(content, purpose=ReferencePurpose.RUN)
            )
        bindings = read_bindings(store, version.commit)
        if bindings is not None:
            self._used.update(bindings.bindings.workflows)
            self._used.update(bindings.bindings.roles.values())

    @property
    def own(self) -> int:
        return len(self._own)

    @property
    def own_process_definitions(self) -> int:
        return len(self._own_process_definitions)

    @property
    def used_of_others(self) -> frozenset[str]:
        return self.used_of_others_with(frozenset())

    def used_of_others_with(self, run: frozenset[str]) -> frozenset[str]:
        return frozenset((self._used | run) - self._own)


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
