"""Change sets of a project's content: propose with item edits, commit more edits, show
with the triple-level diff and the checks of the head, and run the checks (D-11 to D-13).

State transitions themselves are `ChangeSetService`'s (D-5); this service adds what the
project content needs around them. Checks run after every commit that changes something,
and on resubmit, through the check contract; each run is stored for the head it checked,
and the conflict check (reviews.md R-5) follows each run on the same head.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, final

from dmw.content.domain.change_sets import ChangeSetState
from dmw.content.domain.collections import CollectionKind
from dmw.content.domain.project_items import ChangeSetDiff, ChangeSetView, NothingToChange
from dmw.content.project.item_diffs import diff_items
from dmw.content.services.change_sets.change_set_heads import (
    ComparedVersions,
    displayed_head_of,
    touched_items,
)
from dmw.content.services.change_sets.change_set_reads import (
    authors_until,
    diff_base,
    executable_skills_between,
)
from dmw.content.services.change_sets.check_runs import (
    ChangeScope,
    VersionChecks,
    check_model_version,
    run_checks_at,
)
from dmw.content.services.change_sets.edit_planning import PinAdmission, plan_project_edits
from dmw.content.services.change_sets.proposal_retries import (
    complete_proposal,
    ensure_proposal_branch,
    record_keyed_commit,
    reserve_proposal,
)
from dmw.content.services.change_sets.question_imports import propose_question_import
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.project_libraries import ProjectLibraryService
from dmw.content.versioning.ports import CommitDescription
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import CollectionVersionRef

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence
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
    from dmw.content.versioning.ports import VersionStore
    from dmw.kernel.ids import ChangeSetId, CollectionId, ProjectId, UserId
    from dmw.kernel.refs import GitObjectId

_EDITABLE_STATES: Final = frozenset({ChangeSetState.OPEN, ChangeSetState.SENT_BACK})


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

    async def propose(  # noqa: PLR0913 - one proposal, by keyword
        self,
        *,
        project_id: ProjectId,
        title: str,
        edits: Sequence[ItemEdit],
        actor: UserId,
        description: str = "",
        origin: ChangeSetOrigin | None = None,
        client_key: str | None = None,
        admit_pins: PinAdmission,
    ) -> ChangeSetView | NothingToChange:
        """Open a change set on the latest model version with `edits`, and check it.

        The edits are planned (so validated) before the change set opens, so invalid edits
        leave nothing behind, and edits that would store what the version holds open none:
        `NothingToChange`. If `main` moved in between, they are planned again on the
        change set's base. `admit_pins` is asked on each base they are planned on (JD-2)."""
        collection = await self._project_content.open_project_content(project_id, actor)
        if client_key is not None:
            if not 1 <= len(client_key) <= 200:
                raise DmwError(ErrorCode.INVALID_VALUE, "A client key needs 1 to 200 characters.")
            existing = await self._context.records.change_sets.find_by_client_key(
                collection.collection_id, actor, client_key
            )
            if existing is not None:
                await ensure_proposal_branch(self._context, existing)
                return await self._resume_proposal(existing, edits, actor, admit_pins)
        main_head = await self._project_content.latest_version(project_id)
        plan = await self._planned(collection.collection_id, main_head.commit, edits, admit_pins)
        if not plan.changes:
            return NothingToChange(version=main_head)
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
            return await self._resume_proposal(record, edits, actor, admit_pins)
        record = await self._change_sets.open_change_set(
            collection_id=collection.collection_id,
            title=title,
            actor=actor,
            description=description,
            origin=origin,
        )
        if record.base_commit != main_head.commit:
            plan = await self._planned(
                collection.collection_id, record.base_commit, edits, admit_pins
            )
        if await self._commit_plan(record, record.base_commit, plan, actor) is None:
            # `main` took the same change meanwhile: no change set stays open with nothing.
            await self._change_sets.scrap_change_set(
                record.change_set_id, actor=actor, reason="Nothing to change."
            )
            return NothingToChange(
                version=CollectionVersionRef(record.collection_id, record.base_commit)
            )
        await self.run_checks(record.change_set_id)
        return await self.change_set_view(record.change_set_id)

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
        admit_pins: PinAdmission,
    ) -> ChangeSetView:
        """`propose` for edits that always change something; `INVALID_VALUE` if not."""
        proposed = await self.propose(
            project_id=project_id,
            title=title,
            edits=edits,
            actor=actor,
            description=description,
            origin=origin,
            client_key=client_key,
            admit_pins=admit_pins,
        )
        if isinstance(proposed, NothingToChange):
            raise DmwError(ErrorCode.INVALID_VALUE, "These edits change nothing.")
        return proposed

    async def _resume_proposal(
        self,
        record: ChangeSetRecord,
        edits: Sequence[ItemEdit],
        actor: UserId,
        admit_pins: PinAdmission,
    ) -> ChangeSetView:
        view = await self.change_set_view(record.change_set_id)
        if view.record.proposal_ready:
            return view
        own_head: GitObjectId | None = None
        if record.state is ChangeSetState.OPEN and view.diff.head == record.base_commit:
            plan = await self._planned(record.collection_id, record.base_commit, edits, admit_pins)
            try:
                own_head = await self._commit_plan(record, record.base_commit, plan, actor)
                own_head = own_head or record.base_commit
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
        await complete_proposal(self._context, view.record, own_head=own_head, head=view.diff.head)
        return await self.change_set_view(record.change_set_id)

    async def commit_item_edits(  # noqa: PLR0913 - one commit, by keyword
        self,
        change_set_id: ChangeSetId,
        *,
        expected_head: GitObjectId,
        edits: Sequence[ItemEdit],
        actor: UserId,
        run_checks: bool = True,
        client_key: str | None = None,
        admit_pins: PinAdmission,
    ) -> ChangeSetView:
        """Commit `edits` on `expected_head` and check the new head. Edits that change
        nothing make no commit and no new check run. Without `run_checks` the caller runs
        them once it has recorded what the commit was for (a candidate resolution). The
        record keeps a `client_key` with the head this write left. `admit_pins` is asked
        about the pins the edits write anew on `expected_head` (JD-2)."""
        record, _ = await self.project_change_set(change_set_id)
        current_head = await self._change_sets.change_set_head(change_set_id)
        if current_head != expected_head:
            raise DmwError(
                ErrorCode.CONTENT_VERSION_CONFLICT,
                "The change set has a newer head, or takes no commits; read it again.",
                details={"change_set_id": str(change_set_id), "state": record.state.value},
            )
        plan = await self._planned(record.collection_id, expected_head, edits, admit_pins)
        head = await self._commit_plan(record, expected_head, plan, actor)
        await record_keyed_commit(self._context, record, client_key, head or expected_head)
        if head is not None and run_checks:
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
            base = diff_base(store, record, head, self._context.main_branch)
            return ChangeScope(
                project_id=collection.project_id,
                base=base,
                touched=touched_items(store, base, head),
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

    async def model_version_checks(self, version: CollectionVersionRef) -> VersionChecks:
        """The checks of a merged version outside any change set (FR-MODEL-4): the model's
        and its process graph's."""
        record = await self._context.collection(
            version.collection_id, CollectionKind.PROJECT_CONTENT
        )
        return await check_model_version(self._context, version, record.project_id)

    async def open_keyed_change_set(
        self, project_id: ProjectId, client_key: str
    ) -> ChangeSetId | None:
        """The open change set proposed in the project under `client_key`, whoever proposed
        it, such as the installation's offer of a newer DMW library (ADR-0037 D3)."""
        collection = await self._project_content.project_content(project_id)
        found = await self._context.records.change_sets.find_by_client_key_any_author(
            collection.collection_id, client_key
        )
        return (
            found.change_set_id
            if found is not None and found.state is ChangeSetState.OPEN
            else None
        )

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
            lambda: displayed_head_of(self._context.open_store(collection.collection_id), record)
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
            base = diff_base(store, record, head, self._context.main_branch)
            return base, touched_items(store, base, head)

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
        return await self._read_diff(
            change_set_id,
            lambda _, record, base, head: ComparedVersions(
                collection_id=record.collection_id, base=base, head=head
            ),
        )

    async def touched_items(self, change_set_id: ChangeSetId) -> tuple[ItemLocation, ...]:
        """The items the change set changes, for checking who may review it."""
        return await self._read_diff(
            change_set_id, lambda store, _, base, head: touched_items(store, base, head)
        )

    async def executable_skills(self, change_set_id: ChangeSetId) -> frozenset[ItemLocation]:
        """Skills with any non-Markdown bundle, at either side of the reviewed diff.

        Checking the base too covers removal of script files and deletion of a skill.
        """
        return await self._read_diff(
            change_set_id, lambda store, _, base, head: executable_skills_between(store, base, head)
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
    ) -> T:
        """`read(store, record, base, head)` over the diff the change set shows, in a worker
        thread."""
        record, collection = await self.project_change_set(change_set_id)

        def read_in_store() -> T:
            store = self._context.open_store(collection.collection_id)
            head = displayed_head_of(store, record)
            return read(
                store, record, diff_base(store, record, head, self._context.main_branch), head
            )

        return await in_worker_thread(read_in_store)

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
        self,
        collection_id: CollectionId,
        at_commit: GitObjectId,
        edits: Sequence[ItemEdit],
        admit_pins: PinAdmission,
    ) -> PlannedItemEdits:
        return await plan_project_edits(
            self._context, self._libraries, collection_id, at_commit, edits, admit_pins=admit_pins
        )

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
