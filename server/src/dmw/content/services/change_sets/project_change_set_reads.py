"""What a change set of a project's content shows (D-11 to D-13): its view with the
triple-level diff and the checks of its head, the versions it compares, the items it touches,
its executable skills and its authors, and the project's change sets. Read only; proposing,
committing and checking are `ProjectChangeSetService`'s, which builds on this."""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING, Final

from dmw.content.domain.change_sets import ChangeSetState
from dmw.content.domain.collections import CollectionKind
from dmw.content.domain.project_items import ChangeSetDiff, ChangeSetView, ItemDiff
from dmw.content.project.item_diffs import diff_items
from dmw.content.project.item_kinds import item_paths
from dmw.content.reviews.rules import head_approvals, merge_decision
from dmw.content.services.change_sets.change_set_heads import (
    ComparedVersions,
    displayed_head_of,
    touched_items,
)
from dmw.content.services.change_sets.change_set_reads import (
    authors_until,
    change_classes_between,
    diff_base,
    held_collection,
    own_work_between,
)
from dmw.content.services.change_sets.dependent_moves import dependent_moves_at
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.version_catalog import library_blob_reader_at
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable

    from dmw.content.domain.change_sets import ChangeSetRecord
    from dmw.content.domain.collections import CollectionRecord
    from dmw.content.domain.project_items import CheckRun
    from dmw.content.project.item_kinds import ItemLocation
    from dmw.content.reviews.model import ReviewDecision
    from dmw.content.services.change_sets.change_sets import ChangeSetService
    from dmw.content.services.change_sets.dependent_moves import DependentMoves
    from dmw.content.services.context import ContentContext
    from dmw.content.services.project.project_content import ProjectContentService
    from dmw.content.versioning.ports import VersionStore
    from dmw.kernel.config import ChangeKind
    from dmw.kernel.ids import ChangeSetId, ItemId, ProjectId, UserId
    from dmw.kernel.refs import GitObjectId


_DECIDING_READ: Final = 100
"""Change sets of each deciding state read for `deciding_keyed`; a proposer keeps a handful."""


class ProjectChangeSetReads:
    __slots__ = ("_change_sets", "_context", "_project_content")

    def __init__(
        self,
        context: ContentContext,
        *,
        change_sets: ChangeSetService,
        project_content: ProjectContentService,
    ) -> None:
        self._context = context
        self._change_sets = change_sets
        self._project_content = project_content

    async def displayed_head(
        self, record: ChangeSetRecord, collection: CollectionRecord
    ) -> GitObjectId:
        """The head the change set shows: its branch, or the archive ref it closed under."""
        return await in_worker_thread(
            lambda: displayed_head_of(self._context.open_store(collection.collection_id), record)
        )

    async def change_set_view(
        self,
        change_set_id: ChangeSetId,
        *,
        written: GitObjectId | None = None,
        asked_for: ProjectId | None = None,
    ) -> ChangeSetView:
        """The change set as it stands; `written` is the head the write it answers left;
        `asked_for`, as in `project_change_set`."""
        record, collection = await self.project_change_set(change_set_id, asked_for=asked_for)

        def compute_diff() -> ChangeSetDiff:
            store = self._context.open_store(collection.collection_id)
            head = displayed_head_of(store, record)
            base = diff_base(store, record, head, self._context.main_branch)

            return ChangeSetDiff(
                base=base,
                head=head,
                items=diff_items(
                    store,
                    base=base,
                    head=head,
                    codec=self._context.item_files.rdf,
                    maximum_listed_triples=self._context.maximum_listed_diff_triples,
                    read_library_blob_at=library_blob_reader_at(
                        self._context, collection.collection_id, store
                    ),
                ),
            )

        diff = await in_worker_thread(compute_diff)
        check_run = await self._context.records.check_runs.latest_for(change_set_id, diff.head)
        return ChangeSetView(
            record=record,
            project_id=collection.project_id,
            diff=diff,
            check_run=check_run,
            written_head=written,
        )

    async def list_change_sets(
        self,
        project_id: ProjectId,
        *,
        state: ChangeSetState | None,
        limit: int,
        with_pending_proposals: bool = False,
    ) -> list[ChangeSetRecord]:
        """The project's change sets, newest first; none before its content exists. A
        pending proposal is its retry's alone and is left out unless `with_pending_proposals`
        (`ChangeSetRecord.proposal_pending`)."""
        collection = await self._project_content.find_project_content(project_id)
        if collection is None:
            return []
        return await self._context.records.change_sets.list_for_collection(
            collection.collection_id,
            state,
            self._context.checked_page_size(limit),
            with_pending_proposals=with_pending_proposals,
        )

    async def deciding_keyed(self, project_id: ProjectId, key_prefix: str) -> list[ChangeSetRecord]:
        """The project's open or sent-back change sets proposed under a key that starts with
        `key_prefix`, newest first: what waits for review or revision from one proposer, such
        as an upstream import, for the page that starts it to lead to them."""
        found: list[ChangeSetRecord] = []
        for state in (ChangeSetState.OPEN, ChangeSetState.SENT_BACK):
            records = await self.list_change_sets(project_id, state=state, limit=_DECIDING_READ)
            found.extend(
                record
                for record in records
                if record.client_key is not None and record.client_key.startswith(key_prefix)
            )
        return sorted(found, key=lambda record: record.opened_at, reverse=True)

    async def open_keyed_change_set(
        self, project_id: ProjectId, client_key: str
    ) -> ChangeSetId | None:
        """The open change set proposed in the project under `client_key`, whoever proposed
        it, such as the installation's offer of a newer DMW library (ADR-0037 D3)."""
        found = await self.keyed_change_set(project_id, client_key)
        if found is None or found.state is not ChangeSetState.OPEN:
            return None
        return found.change_set_id

    async def keyed_change_set(
        self, project_id: ProjectId, client_key: str
    ) -> ChangeSetRecord | None:
        """The change set proposed in the project under `client_key`, whoever proposed it, in
        any state, so its caller tells one that still takes commits from a closed one."""
        collection = await self._project_content.project_content(project_id)
        return await self._context.records.change_sets.find_by_client_key_any_author(
            collection.collection_id, client_key
        )

    async def compared_versions(self, change_set_id: ChangeSetId) -> ComparedVersions:
        """The head the change set shows and the base it is compared with."""
        return await self._read_diff(
            change_set_id,
            lambda _, record, base, head: ComparedVersions(
                collection_id=record.collection_id, base=base, head=head
            ),
        )

    async def dependent_moves(self, change_set_id: ChangeSetId) -> DependentMoves:
        """The items of the change set's head that still pin an older version of what it
        changes, and the edits that move them (#282)."""
        compared = await self.compared_versions(change_set_id)
        return await in_worker_thread(partial(dependent_moves_at, self._context, compared))

    async def changes_between(
        self,
        change_set_id: ChangeSetId,
        *,
        since: GitObjectId,
        until: GitObjectId,
        asked_for: ProjectId | None = None,
    ) -> tuple[ItemDiff, ...]:
        """What the change set's commits from `since` to `until` changed, item by item, as
        its diff lists them: the edits a reviewer saved on the head they reviewed, which a
        talk sends to the agent that proposed it (E2); `asked_for`, as in `project_change_set`."""
        return await self._read_diff(
            change_set_id,
            lambda store, _record, _base, _head: diff_items(
                store,
                base=since,
                head=until,
                codec=self._context.item_files.rdf,
                maximum_listed_triples=self._context.maximum_listed_diff_triples,
            ),
            asked_for=asked_for,
        )

    async def touched_items(
        self, change_set_id: ChangeSetId, *, asked_for: ProjectId | None = None
    ) -> tuple[ItemLocation, ...]:
        """The items the change set changes, for checking who may review it; `asked_for`, as
        in `project_change_set`."""
        return await self._read_diff(
            change_set_id,
            lambda store, _, base, head: touched_items(store, base, head),
            asked_for=asked_for,
        )

    async def change_classes(self, change_set_id: ChangeSetId) -> dict[ItemLocation, ChangeKind]:
        """Each touched item's class of change (ADR-0028-D2), which decides whether its
        authors may merge it alone (D3). Both sides count: a removed script file or skill
        keeps the class it had."""
        codec = self._context.item_files
        return await self._read_diff(
            change_set_id,
            lambda store, _, base, head: change_classes_between(store, base, head, codec),
        )

    async def own_work(self, change_set_id: ChangeSetId) -> dict[ItemLocation, ChangeKind]:
        """The touched items an author may cover as their own work, each with its class of
        change, whose row decides whether the project's rules let them (ADR-0028 amendment of
        14 Dec): every touched item but one with a removed file."""
        codec = self._context.item_files
        return await self._read_diff(
            change_set_id,
            lambda store, _, base, head: own_work_between(store, base, head, codec),
        )

    async def authors(self, change_set_id: ChangeSetId) -> frozenset[UserId]:
        """Who opened the change set or committed to it: whoever wrote what it proposes
        (reviews.md R-2, four eyes; `authors_until`)."""
        return await self._read_diff(
            change_set_id,
            lambda store, record, base, head: authors_until(
                store, record, head, {base, record.base_commit}
            ),
        )

    async def _read_diff[T](
        self,
        change_set_id: ChangeSetId,
        read: Callable[[VersionStore, ChangeSetRecord, GitObjectId, GitObjectId], T],
        *,
        asked_for: ProjectId | None = None,
    ) -> T:
        """`read(store, record, base, head)` over the diff the change set shows, in a worker
        thread."""
        record, collection = await self.project_change_set(change_set_id, asked_for=asked_for)

        def read_in_store() -> T:
            store = self._context.open_store(collection.collection_id)
            head = displayed_head_of(store, record)
            return read(
                store, record, diff_base(store, record, head, self._context.main_branch), head
            )

        return await in_worker_thread(read_in_store)

    async def merged_head_check_run(self, record: ChangeSetRecord) -> CheckRun | None:
        """The latest check run of the head a merged change set merged; `None` before its
        merge or if that head was never checked. Reads no diff."""
        if record.merge is None:
            return None
        return await self._context.records.check_runs.latest_for(
            record.change_set_id, record.merge.change_set_head
        )

    async def merged_head_decisions(
        self, record: ChangeSetRecord
    ) -> tuple[ReviewDecision | None, tuple[ReviewDecision, ...]]:
        """The merge decision on the head a merged change set merged, and every curator's
        approval of that head made before it (`head_approvals`); `(None, ())` before its
        merge, and no approvals without a merge decision. Decisions a stop left in the record
        count as logged ones. Writes nothing."""
        if record.merge is None:
            return None, ()
        logged = await self._context.records.review_decisions.list_for(record.change_set_id)
        by_id = {d.decision_id: d for d in (*logged, *record.pending_decisions)}
        decisions = tuple(by_id.values())
        merge = merge_decision(decisions, record.merge.change_set_head)
        return merge, (() if merge is None else head_approvals(merge, decisions))

    async def versions_at_merged_head(
        self, record: ChangeSetRecord, items: Iterable[ItemLocation]
    ) -> dict[ItemId, VersionRef]:
        """The version of each of `items` at the head a merged change set merged, the one its
        review decisions covered; an item the head removed has none. Empty before its merge."""
        merge = record.merge
        if merge is None:
            return {}
        _, collection = await self.project_change_set(record.change_set_id)

        def read_in_store() -> dict[ItemId, VersionRef]:
            store = self._context.open_store(collection.collection_id)
            found = (
                (item.item_id, store.read_file(merge.change_set_head, path))
                for item in items
                for path in item_paths(item.kind, item.item_id)
            )
            return {
                item_id: VersionRef(item_id=item_id, version=stored.blob)
                for item_id, stored in found
                if stored is not None
            }

        return await in_worker_thread(read_in_store)

    async def project_change_set(
        self, change_set_id: ChangeSetId, *, asked_for: ProjectId | None = None
    ) -> tuple[ChangeSetRecord, CollectionRecord]:
        """The change set and its project content; `RESOURCE_NOT_FOUND` for a change set of
        another kind of collection, or of another project than `asked_for`."""
        record = await self._change_sets.change_set(change_set_id)
        found = await self._context.records.collections.find(record.collection_id)
        kind = CollectionKind.PROJECT_CONTENT
        return record, held_collection(found, change_set_id, kind, asked_for)
