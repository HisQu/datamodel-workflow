"""Change sets of a project's content: propose with item edits, commit more edits, show
with the triple-level diff and the checks of the head, and run the checks (D-11 to D-13).

State transitions themselves are `ChangeSetService`'s (D-5); this service adds what the
project content needs around them. Checks run after every commit that changes something,
and on resubmit, through the check contract; each run is stored for the head it checked,
and the conflict check (reviews.md R-5) follows each run on the same head.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.content.domain.change_sets import ChangeSetState
from dmw.content.domain.collections import CollectionKind
from dmw.content.domain.project_items import ChangeSetDiff, ChangeSetView
from dmw.content.process.skills import parse_skill
from dmw.content.project.item_diffs import diff_items
from dmw.content.project.item_edits import ItemEditContext, plan_item_edits
from dmw.content.project.item_kinds import ProjectItemKind, item_location_of_path
from dmw.content.project.project_repository import ontology_module_files, required_blob
from dmw.content.services.change_sets.check_runs import ChangeScope, run_checks_at
from dmw.content.services.change_sets.proposal_retries import (
    complete_proposal,
    ensure_proposal_branch,
    reserve_proposal,
)
from dmw.content.services.change_sets.question_imports import propose_question_import
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.project_libraries import (
    ProjectLibraryService,
    module_after,
    read_bindings,
)
from dmw.content.versioning.ports import CommitDescription
from dmw.content.versioning.repository_layout import (
    ChangeSetArchiveOutcome,
    change_set_archive_reference,
    change_set_branch_reference,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId

if TYPE_CHECKING:
    from collections.abc import Sequence
    from datetime import date

    from dmw.content.conflicts.conflict_checker import ConflictChecker
    from dmw.content.conflicts.model import ConflictCheckRun
    from dmw.content.domain.change_sets import ChangeSetOrigin, ChangeSetRecord
    from dmw.content.domain.collections import CollectionRecord
    from dmw.content.domain.project_items import CheckRun
    from dmw.content.project.edit_operations import ItemEdit
    from dmw.content.project.item_edits import PlannedItemEdits
    from dmw.content.project.item_kinds import ItemLocation
    from dmw.content.services.change_sets.change_sets import ChangeSetService
    from dmw.content.services.context import ContentContext
    from dmw.content.services.project.project_content import ProjectContentService
    from dmw.content.services.reviews.candidate_matching import CandidateMatcher
    from dmw.content.versioning.ports import ReferenceName, VersionStore
    from dmw.kernel.ids import ChangeSetId, CollectionId, ProjectId, UserId
    from dmw.kernel.refs import GitObjectId

_EDITABLE_STATES: Final = frozenset({ChangeSetState.OPEN, ChangeSetState.SENT_BACK})
_MAXIMUM_AUTHOR_COMMITS: Final = 100_000
"""Commits walked to find a change set's authors; more is refused, never guessed."""


@dataclass(frozen=True, slots=True)
class ComparedVersions:
    """A change set's displayed head and the base its diff and checks compare it with."""

    collection_id: CollectionId
    base: GitObjectId
    head: GitObjectId


@final
class ProjectChangeSetService:
    __slots__ = (
        "_candidates",
        "_change_sets",
        "_conflicts",
        "_context",
        "_libraries",
        "_project_content",
    )

    def __init__(  # noqa: PLR0913 - the services it composes, by keyword
        self,
        context: ContentContext,
        *,
        change_sets: ChangeSetService,
        project_content: ProjectContentService,
        conflicts: ConflictChecker,
        libraries: ProjectLibraryService | None = None,
        candidates: CandidateMatcher | None = None,
    ) -> None:
        self._context = context
        self._candidates = candidates
        self._change_sets = change_sets
        self._project_content = project_content
        self._conflicts = conflicts
        self._libraries = libraries or ProjectLibraryService(context)

    async def propose_question_import(
        self, *, project_id: ProjectId, actor: UserId, csv: str, export_date: date
    ) -> ChangeSetView | None:
        return await propose_question_import(
            self._context,
            self._project_content,
            self,
            project_id=project_id,
            actor=actor,
            csv=csv,
            export_date=export_date,
        )

    async def propose_change_set(  # noqa: PLR0913 - one proposal, by keyword
        self,
        *,
        project_id: ProjectId,
        title: str,
        edits: Sequence[ItemEdit],
        actor: UserId,
        description: str = "",
        origin: ChangeSetOrigin | None = None,
        client_key: str | None = None,
    ) -> ChangeSetView:
        """Open a change set on the latest model version with `edits`, and check it.

        The edits are planned (so validated) before the change set opens, so invalid edits
        leave nothing behind. If `main` moved in between, they are planned again on the
        change set's base."""
        collection = await self._project_content.open_project_content(project_id, actor)
        if client_key is not None:
            if not 1 <= len(client_key) <= 200:
                raise DmwError(ErrorCode.INVALID_VALUE, "A client key needs 1 to 200 characters.")
            existing = await self._context.records.change_sets.find_by_client_key(
                collection.collection_id, actor, client_key
            )
            if existing is not None:
                await ensure_proposal_branch(self._context, existing)
                return await self._resume_proposal(existing, edits, actor)
        main_head = await self._project_content.latest_version(project_id)
        plan = await self._planned(collection.collection_id, main_head.commit, edits)
        if client_key is not None:
            record = await reserve_proposal(
                self._context,
                collection_id=collection.collection_id,
                base=main_head.commit,
                actor=actor,
                client_key=client_key,
                title=title,
                description=description,
                origin=origin,
            )
            return await self._resume_proposal(record, edits, actor)
        record = await self._change_sets.open_change_set(
            collection_id=collection.collection_id,
            title=title,
            actor=actor,
            description=description,
            origin=origin,
        )
        if record.base_commit != main_head.commit:
            plan = await self._planned(collection.collection_id, record.base_commit, edits)
        if await self._commit_plan(record, record.base_commit, plan, actor) is not None:
            await self.run_checks(record.change_set_id)
        return await self.change_set_view(record.change_set_id)

    async def _resume_proposal(
        self, record: ChangeSetRecord, edits: Sequence[ItemEdit], actor: UserId
    ) -> ChangeSetView:
        view = await self.change_set_view(record.change_set_id)
        if view.record.proposal_ready:
            return view
        if record.state is ChangeSetState.OPEN and view.diff.head == record.base_commit:
            plan = await self._planned(record.collection_id, record.base_commit, edits)
            try:
                await self._commit_plan(record, record.base_commit, plan, actor)
            except DmwError as error:
                if error.code is not ErrorCode.CONTENT_VERSION_CONFLICT:
                    raise
                # A concurrent retry may have committed the same proposal first.
                head = await self._change_sets.change_set_head(record.change_set_id)
                if head is None or head == record.base_commit:
                    raise
            view = await self.change_set_view(record.change_set_id)
        if view.diff.head != record.base_commit and view.check_run is None:
            await self.run_checks(record.change_set_id)
            view = await self.change_set_view(record.change_set_id)
        await complete_proposal(self._context, view.record)
        return await self.change_set_view(record.change_set_id)

    async def commit_item_edits(
        self,
        change_set_id: ChangeSetId,
        *,
        expected_head: GitObjectId,
        edits: Sequence[ItemEdit],
        actor: UserId,
        run_checks: bool = True,
    ) -> ChangeSetView:
        """Commit `edits` on `expected_head` and check the new head. Edits that change
        nothing make no commit and no new check run. Without `run_checks` the caller runs
        them once it has recorded what the commit was for (a candidate resolution)."""
        record, _ = await self.project_change_set(change_set_id)
        current_head = await self._change_sets.change_set_head(change_set_id)
        if current_head != expected_head:
            raise DmwError(
                ErrorCode.CONTENT_VERSION_CONFLICT,
                "The change set has a newer head, or takes no commits; read it again.",
                details={"change_set_id": str(change_set_id), "state": record.state.value},
            )
        plan = await self._planned(record.collection_id, expected_head, edits)
        if await self._commit_plan(record, expected_head, plan, actor) is not None and run_checks:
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
        """Check the whole model at the change set's head and store the report for it;
        then run the conflict check on the same head."""
        record, collection = await self.project_change_set(change_set_id)
        head = await self.displayed_head(record, collection)

        def read_change() -> ChangeScope:
            store = self._context.open_store(collection.collection_id)
            base = self._diff_base(store, record, head)
            return ChangeScope(
                project_id=collection.project_id, base=base, touched=_touched(store, base, head)
            )

        run = await run_checks_at(
            self._context,
            change_set_id=change_set_id,
            collection_id=collection.collection_id,
            commit=head,
            change=await in_worker_thread(read_change),
        )
        await self._run_conflict_check(record, collection, head, run)
        return run

    async def run_conflict_check(self, change_set_id: ChangeSetId) -> ConflictCheckRun:
        """The conflict check on the change set's head, with its latest check run."""
        record, collection = await self.project_change_set(change_set_id)
        head = await self.displayed_head(record, collection)
        check_run = await self._context.records.check_runs.latest_for(change_set_id, head)
        return await self._run_conflict_check(record, collection, head, check_run)

    async def displayed_head(
        self, record: ChangeSetRecord, collection: CollectionRecord
    ) -> GitObjectId:
        """The head the change set shows: its branch, or the archive ref it closed under."""
        return await in_worker_thread(
            lambda: _displayed_head(self._context.open_store(collection.collection_id), record)
        )

    async def _run_conflict_check(
        self,
        record: ChangeSetRecord,
        collection: CollectionRecord,
        head: GitObjectId,
        check_run: CheckRun | None,
    ) -> ConflictCheckRun:
        def read_base_and_touched() -> tuple[GitObjectId, tuple[ItemLocation, ...]]:
            store = self._context.open_store(collection.collection_id)
            base = self._diff_base(store, record, head)
            return base, _touched(store, base, head)

        base, touched = await in_worker_thread(read_base_and_touched)
        run = await self._conflicts.check(
            change_set_id=record.change_set_id,
            collection_id=collection.collection_id,
            base=base,
            head=head,
            touched=touched,
            head_check_run=check_run,
        )
        if self._candidates is not None and record.state in _EDITABLE_STATES:
            await self._candidates.refresh(
                change_set_id=record.change_set_id,
                collection_id=collection.collection_id,
                base=base,
                head=head,
            )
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

    async def compared_versions(self, change_set_id: ChangeSetId) -> ComparedVersions:
        """The head the change set shows and the base it is compared with."""
        record, collection = await self.project_change_set(change_set_id)

        def read() -> ComparedVersions:
            store = self._context.open_store(collection.collection_id)
            head = _displayed_head(store, record)
            return ComparedVersions(
                collection_id=collection.collection_id,
                base=self._diff_base(store, record, head),
                head=head,
            )

        return await in_worker_thread(read)

    async def touched_items(self, change_set_id: ChangeSetId) -> tuple[ItemLocation, ...]:
        """The items the change set changes, for checking who may review it."""
        record, collection = await self.project_change_set(change_set_id)

        def read_touched() -> tuple[ItemLocation, ...]:
            store = self._context.open_store(collection.collection_id)
            head = _displayed_head(store, record)
            return _touched(store, self._diff_base(store, record, head), head)

        return await in_worker_thread(read_touched)

    async def executable_skills(self, change_set_id: ChangeSetId) -> frozenset[ItemLocation]:
        """Skills with any non-Markdown bundle, at either side of the reviewed diff.

        Checking the base too covers removal of script files and deletion of a skill.
        """
        record, collection = await self.project_change_set(change_set_id)

        def read_skills() -> frozenset[ItemLocation]:
            store = self._context.open_store(collection.collection_id)
            head = _displayed_head(store, record)
            base = self._diff_base(store, record, head)
            executable: set[ItemLocation] = set()
            for change in store.changed_files(base, head):
                item = item_location_of_path(change.path)
                if item is None or item.kind is not ProjectItemKind.SKILL:
                    continue
                for revision in (base, head):
                    stored = store.read_file(revision, change.path)
                    if stored is not None:
                        skill = parse_skill(required_blob(store, stored.blob)).content
                        if any(
                            not file.path.lower().endswith((".md", ".markdown"))
                            for file in skill.files
                        ):
                            executable.add(item)
            return frozenset(executable)

        return await in_worker_thread(read_skills)

    async def authors(self, change_set_id: ChangeSetId) -> frozenset[UserId]:
        """Who opened the change set or committed to it: whoever wrote what it proposes
        (reviews.md R-2, four eyes). A history too long to walk is refused, not guessed."""
        record, collection = await self.project_change_set(change_set_id)

        def read_authors() -> frozenset[UserId]:
            store = self._context.open_store(collection.collection_id)
            head = _displayed_head(store, record)
            stops = {self._diff_base(store, record, head), record.base_commit}
            authors = {record.opened_by}
            for commit in store.first_parent_history(head, _MAXIMUM_AUTHOR_COMMITS):
                if commit.commit in stops:
                    return frozenset(authors)
                if commit.author is not None:
                    authors.add(commit.author)
            raise DmwError(
                ErrorCode.CONTENT_LIMIT_EXCEEDED,
                "The change set has too many commits to tell who wrote it.",
                details={"change_set_id": str(change_set_id), "limit": _MAXIMUM_AUTHOR_COMMITS},
            )

        return await in_worker_thread(read_authors)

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
        """The edits as tree changes on `at_commit`; raises if any edit is invalid, or
        creates an item whose ID another project holds."""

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
                module=module_after(edits, read_bindings(store, at_commit)),
                ontology_modules=lambda: ontology_module_files(store, at_commit),
            )
            return plan_item_edits(edits, context)

        plan = await in_worker_thread(plan_edits)
        await self._refuse_ids_of_other_collections(collection_id, plan.created_item_ids)
        await self._libraries.require_valid_pins(collection_id, edits)
        return plan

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

    async def _refuse_ids_of_other_collections(
        self, collection_id: CollectionId, item_ids: Sequence[ItemId]
    ) -> None:
        """An item ID is unique on a server, so a bare reference finds its content (D-3).
        Creating an item whose ID another project's content holds would make references to
        that ID resolve in the wrong project, so it is refused."""
        for item_id in item_ids:
            owner = await self._context.records.item_locations.collection_of(item_id)
            if owner is not None and owner != collection_id:
                raise DmwError(
                    ErrorCode.RESOURCE_ALREADY_EXISTS,
                    f"The item ID {item_id} belongs to another project's content. Item IDs "
                    "are unique on a server; create the item with a new ID.",
                    details={"resource_kind": "item", "item_id": str(item_id)},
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


def _touched(store: VersionStore, base: GitObjectId, head: GitObjectId) -> tuple[ItemLocation, ...]:
    locations = (item_location_of_path(change.path) for change in store.changed_files(base, head))
    return tuple(location for location in locations if location is not None)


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
