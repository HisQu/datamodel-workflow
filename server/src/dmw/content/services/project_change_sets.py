"""Change sets of a project's content: propose with item edits, commit more edits, show
with the triple-level diff and the checks of the head, and run the checks (D-11 to D-13).

State transitions themselves are `ChangeSetService`'s (D-5); this service adds what the
project content needs around them. Checks run after every commit that changes something,
and on resubmit, through the check contract; each run is stored for the head it checked.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.content.model.change_sets import ChangeSetState
from dmw.content.model.collections import CollectionKind
from dmw.content.model.project_items import ChangeSetDiff, ChangeSetView, CheckRun, CheckRunId
from dmw.content.project.check_requests import check_request_for
from dmw.content.project.item_diffs import diff_items
from dmw.content.project.item_edits import ItemEditContext, plan_item_edits
from dmw.content.project.item_kinds import item_location_of_path
from dmw.content.services.context import in_worker_thread
from dmw.content.versioning.ports import CommitDescription
from dmw.content.versioning.repository_layout import (
    ChangeSetArchiveOutcome,
    change_set_archive_reference,
    change_set_branch_reference,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import CollectionVersionRef

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.model.change_sets import ChangeSetRecord
    from dmw.content.model.collections import CollectionRecord
    from dmw.content.project.edit_operations import ItemEdit
    from dmw.content.project.item_edits import PlannedItemEdits
    from dmw.content.project.item_kinds import ItemLocation
    from dmw.content.services.change_sets import ChangeSetService
    from dmw.content.services.context import ContentContext
    from dmw.content.services.project_content import ProjectContentService
    from dmw.content.versioning.ports import ReferenceName, VersionStore
    from dmw.kernel.checks import CheckRequest
    from dmw.kernel.ids import ChangeSetId, CollectionId, ProjectId, UserId
    from dmw.kernel.refs import GitObjectId


@final
class ProjectChangeSetService:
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

    async def propose_change_set(
        self, *, project_id: ProjectId, title: str, edits: Sequence[ItemEdit], actor: UserId
    ) -> ChangeSetView:
        """Open a change set on the latest model version with `edits`, and check it.

        The edits are planned (so validated) before the change set opens, so invalid edits
        leave nothing behind. If `main` moved in between, they are planned again on the
        change set's base."""
        collection = await self._project_content.open_project_content(project_id, actor)
        main_head = await self._project_content.latest_version(project_id)
        plan = await self._planned(collection.collection_id, main_head.commit, edits)
        record = await self._change_sets.open_change_set(
            collection_id=collection.collection_id, title=title, actor=actor
        )
        if record.base_commit != main_head.commit:
            plan = await self._planned(collection.collection_id, record.base_commit, edits)
        if await self._commit_plan(record, record.base_commit, plan, actor) is not None:
            await self.run_checks(record.change_set_id)
        return await self.change_set_view(record.change_set_id)

    async def commit_item_edits(
        self,
        change_set_id: ChangeSetId,
        *,
        expected_head: GitObjectId,
        edits: Sequence[ItemEdit],
        actor: UserId,
    ) -> ChangeSetView:
        """Commit `edits` on `expected_head` and check the new head. Edits that change
        nothing make no commit and no new check run."""
        record, _ = await self.project_change_set(change_set_id)
        current_head = await self._change_sets.change_set_head(change_set_id)
        if current_head != expected_head:
            raise DmwError(
                ErrorCode.CONTENT_VERSION_CONFLICT,
                "The change set has a newer head, or takes no commits; read it again.",
                details={"change_set_id": str(change_set_id), "state": record.state.value},
            )
        plan = await self._planned(record.collection_id, expected_head, edits)
        if await self._commit_plan(record, expected_head, plan, actor) is not None:
            await self.run_checks(change_set_id)
        return await self.change_set_view(change_set_id)

    async def resubmit_change_set(
        self, change_set_id: ChangeSetId, *, actor: UserId, reason: str
    ) -> ChangeSetView:
        await self.project_change_set(change_set_id)
        await self._change_sets.resubmit_change_set(change_set_id, actor=actor, reason=reason)
        await self.run_checks(change_set_id)
        return await self.change_set_view(change_set_id)

    async def run_checks(self, change_set_id: ChangeSetId) -> CheckRun:
        """Check the whole model at the change set's head and store the report for it."""
        record, collection = await self.project_change_set(change_set_id)

        def build_request() -> tuple[GitObjectId, CheckRequest]:
            store = self._context.open_store(collection.collection_id)
            head = _displayed_head(store, record)
            return head, check_request_for(store, head)

        head, request = await in_worker_thread(build_request)
        report = await self._context.check_engine.run_checks(request)
        run = CheckRun(
            check_run_id=CheckRunId.generate(),
            change_set_id=change_set_id,
            version=CollectionVersionRef(collection_id=collection.collection_id, commit=head),
            ran_at=self._context.now(),
            report=report,
        )
        await self._context.records.check_runs.insert(run)
        return run

    async def change_set_view(self, change_set_id: ChangeSetId) -> ChangeSetView:
        record, collection = await self.project_change_set(change_set_id)

        def compute_diff() -> ChangeSetDiff:
            store = self._context.open_store(collection.collection_id)
            head = _displayed_head(store, record)
            base = self._diff_base(store, record, head)
            return ChangeSetDiff(
                base=base,
                head=head,
                items=diff_items(
                    store,
                    base=base,
                    head=head,
                    codec=self._context.item_files.rdf,
                    maximum_listed_triples=self._context.maximum_listed_diff_triples,
                ),
            )

        diff = await in_worker_thread(compute_diff)
        check_run = await self._context.records.check_runs.latest_for(change_set_id, diff.head)
        return ChangeSetView(
            record=record, project_id=collection.project_id, diff=diff, check_run=check_run
        )

    async def list_change_sets(
        self, project_id: ProjectId, *, state: ChangeSetState | None, limit: int
    ) -> list[ChangeSetRecord]:
        """The project's change sets, newest first; none before its content exists."""
        collection = await self._project_content.find_project_content(project_id)
        if collection is None:
            return []
        return await self._context.records.change_sets.list_for_collection(
            collection.collection_id, state, self._context.checked_page_size(limit)
        )

    async def touched_items(self, change_set_id: ChangeSetId) -> tuple[ItemLocation, ...]:
        """The items the change set changes, for checking who may review it."""
        record, collection = await self.project_change_set(change_set_id)

        def read_touched() -> tuple[ItemLocation, ...]:
            store = self._context.open_store(collection.collection_id)
            head = _displayed_head(store, record)
            changes = store.changed_files(self._diff_base(store, record, head), head)
            locations = (item_location_of_path(change.path) for change in changes)
            return tuple(location for location in locations if location is not None)

        return await in_worker_thread(read_touched)

    async def project_change_set(
        self, change_set_id: ChangeSetId
    ) -> tuple[ChangeSetRecord, CollectionRecord]:
        """The change set and its project content; `RESOURCE_NOT_FOUND` for a change set of
        another kind of collection."""
        record = await self._change_sets.change_set(change_set_id)
        collection = await self._context.records.collections.find(record.collection_id)
        if collection is None or collection.kind is not CollectionKind.PROJECT_CONTENT:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "No change set of a project's content has this ID.",
                details={"resource_kind": "change_set", "change_set_id": str(change_set_id)},
            )
        return record, collection

    async def _planned(
        self, collection_id: CollectionId, at_commit: GitObjectId, edits: Sequence[ItemEdit]
    ) -> PlannedItemEdits:
        """The edits as tree changes on `at_commit`; raises if any edit is invalid."""

        def plan_edits() -> PlannedItemEdits:
            store = self._context.open_store(collection_id)
            context = ItemEditContext(
                stored_file_at=lambda path: store.read_file(at_commit, path),
                read_blob=store.read_blob,
                blob_id_of=store.blob_id_of,
                codec=self._context.item_files,
                catalogue=self._context.step_catalogue,
                new_item_id=ItemId.generate,
                maximum_edits_per_commit=self._context.maximum_edits_per_commit,
            )
            return plan_item_edits(edits, context)

        return await in_worker_thread(plan_edits)

    async def _commit_plan(
        self,
        record: ChangeSetRecord,
        expected_head: GitObjectId,
        plan: PlannedItemEdits,
        actor: UserId,
    ) -> GitObjectId | None:
        """The new head, or `None` if the plan changes nothing."""
        if not plan.changes:
            return None
        # Locations first: every committed item can be found by its bare reference (D-3).
        await self._context.records.item_locations.register(
            record.collection_id, plan.created_item_ids
        )
        return await self._change_sets.commit_to_change_set(
            record.change_set_id,
            expected_head=expected_head,
            changes=plan.changes,
            description=CommitDescription(message=plan.message, author=actor),
        )

    def _diff_base(
        self, store: VersionStore, record: ChangeSetRecord, head: GitObjectId
    ) -> GitObjectId:
        """The merge base with the target: with `main` while unmerged, with the merge
        commit's first parent once merged."""
        if record.merge is not None:
            merge_commit = store.commit_summary(record.merge.merge_commit)
            target = merge_commit.parents[0] if merge_commit is not None else record.base_commit
        else:
            target = store.read_reference(self._context.main_branch) or record.base_commit
        return store.merge_base(target, head) or record.base_commit


def _displayed_head(store: VersionStore, record: ChangeSetRecord) -> GitObjectId:
    """The head a change set shows: its branch, or the archive ref it was closed under."""
    branch = change_set_branch_reference(record.change_set_id)
    merged = change_set_archive_reference(record.change_set_id, ChangeSetArchiveOutcome.MERGED)
    scrapped = change_set_archive_reference(record.change_set_id, ChangeSetArchiveOutcome.SCRAPPED)
    candidates: tuple[ReferenceName, ...] = {
        ChangeSetState.MERGED: (merged, branch),
        ChangeSetState.SCRAPPED: (scrapped, branch, merged),
    }.get(record.state, (branch, merged, scrapped))
    for reference in candidates:
        head = store.read_reference(reference)
        if head is not None:
            return head
    raise DmwError(
        ErrorCode.STORED_CONTENT_INVALID,
        "The change set has neither a branch nor an archive ref.",
        details={"change_set_id": str(record.change_set_id)},
    )
