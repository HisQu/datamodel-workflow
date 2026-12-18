"""Change sets of a project's content: propose with item edits, commit more edits, and run
the checks (D-11 to D-13), around `ChangeSetService`'s transitions (D-5) and on
`ProjectChangeSetReads`. Checks run after every commit that changes something and on
resubmit; each run is stored for its head, and the conflict check (R-5) follows it."""

from __future__ import annotations

from dataclasses import replace
from functools import partial
from typing import TYPE_CHECKING, Final, final

from dmw.content.domain.change_sets import ChangeSetState
from dmw.content.domain.collections import CollectionKind
from dmw.content.domain.project_items import ChangeSetView, NothingToChange
from dmw.content.project.question_folds import fold_edits, fold_message, folded_questions_at
from dmw.content.services.change_sets import head_checks as checks
from dmw.content.services.change_sets.change_set_heads import touched_items
from dmw.content.services.change_sets.change_set_reads import diff_base
from dmw.content.services.change_sets.check_runs import (
    ChangeScope,
    VersionChecks,
    check_model_version,
    run_checks_at,
)
from dmw.content.services.change_sets.edit_planning import (
    ANY_ITEM_KIND,
    NO_LIBRARY_PINS,
    KindAdmission,
    PinAdmission,
    plan_project_edits,
)
from dmw.content.services.change_sets.main_updates import update_from_main_in_store
from dmw.content.services.change_sets.project_change_set_reads import ProjectChangeSetReads
from dmw.content.services.change_sets.proposal_retries import (
    FirstCommit,
    commit_initial,
    complete_proposal,
    ensure_proposal_branch,
    keyed_proposal,
    record_keyed_commit,
    reserve_proposal,
    scrap_unchanged,
)
from dmw.content.services.change_sets.question_imports import propose_question_import
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.project_libraries import ProjectLibraryService
from dmw.content.versioning.ports import CommitDescription
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import CollectionVersionRef

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Sequence
    from datetime import date

    from dmw.content.conflicts.conflict_checker import ConflictChecker
    from dmw.content.conflicts.model import ConflictCheckRun
    from dmw.content.domain.change_sets import ChangeSetOrigin, ChangeSetRecord
    from dmw.content.domain.collections import CollectionRecord
    from dmw.content.domain.project_items import CheckRun
    from dmw.content.project.competency_question_files import StoredCompetencyQuestion
    from dmw.content.project.edit_operations import ProjectEdit
    from dmw.content.project.item_edits import PlannedItemEdits
    from dmw.content.project.item_kinds import ItemLocation
    from dmw.content.project.question_folds import QuestionFold
    from dmw.content.services.change_sets.change_sets import ChangeSetService
    from dmw.content.services.context import ContentContext
    from dmw.content.services.project.project_content import ProjectContentService
    from dmw.content.services.reviews.candidate_matching import CandidateMatcher
    from dmw.kernel.ids import ChangeSetId, CollectionId, ItemId, ProjectId, UserId
    from dmw.kernel.refs import GitObjectId

_EDITABLE_STATES: Final = frozenset({ChangeSetState.OPEN, ChangeSetState.SENT_BACK})

type _Planning = Callable[
    [CollectionId, GitObjectId, Sequence[ProjectEdit]], Awaitable[PlannedItemEdits]
]
"""A proposal's edits planned on a base, with the proposal's admissions."""


@final
class ProjectChangeSetService(ProjectChangeSetReads):
    __slots__ = ("_candidates", "_conflicts", "_libraries")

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
        super().__init__(context, change_sets=change_sets, project_content=project_content)
        self._candidates = candidates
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
        edits: Sequence[ProjectEdit],
        actor: UserId,
        description: str = "",
        origin: ChangeSetOrigin | None = None,
        client_key: str | None = None,
        key_shared: bool = False,
        admit_pins: PinAdmission,
        admit_kinds: KindAdmission = ANY_ITEM_KIND,
        exact_items: bool = False,
    ) -> ChangeSetView | NothingToChange:
        """Open a change set on the latest model version with `edits`, and check it.

        The edits are planned (so validated) before the change set opens, so invalid edits
        leave nothing behind, and edits that would store what the version holds open none:
        `NothingToChange`. If `main` moved in between, they are planned again on the
        change set's base. `admit_pins` and `admit_kinds` are asked on each base they are
        planned on (JD-2). `exact_items` keeps every item as declared, a new Workflow under
        a held name included (`plan_project_edits`); its caller admits it.
        `key_shared`: the key is module B's own, its first proposer's change set anyone's."""
        collection = await self._project_content.open_project_content(project_id, actor)
        planning = partial(
            self._planned, admit_pins=admit_pins, admit_kinds=admit_kinds, exact_items=exact_items
        )
        if client_key is not None:
            if not 1 <= len(client_key) <= 200:
                raise DmwError(ErrorCode.INVALID_VALUE, "A client key needs 1 to 200 characters.")
            existing = await keyed_proposal(
                self._context, collection.collection_id, actor, client_key, key_shared=key_shared
            )
            if existing is not None:
                await ensure_proposal_branch(self._context, existing)
                return await self._resume_proposal(existing, edits, existing.opened_by, planning)
        main_head = await self._project_content.latest_version(project_id)
        plan = await planning(collection.collection_id, main_head.commit, edits)
        if not plan.changes:
            return NothingToChange(version=main_head)
        if client_key is not None:
            record = await reserve_proposal(
                self._context,
                collection_id=collection.collection_id,
                base=main_head.commit,
                actor=actor,
                client_key=client_key,
                key_shared=key_shared,
                title=title,
                description=description,
                origin=origin,
            )
            return await self._resume_proposal(record, edits, record.opened_by, planning)
        record = await self._change_sets.open_change_set(
            collection_id=collection.collection_id,
            title=title,
            actor=actor,
            description=description,
            origin=origin,
        )
        if record.base_commit != main_head.commit:
            plan = await planning(collection.collection_id, record.base_commit, edits)
        if await self._commit_plan(record, record.base_commit, plan, actor) is None:
            if not await scrap_unchanged(self._change_sets, record, actor):
                return await self.change_set_view(record.change_set_id)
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
        edits: Sequence[ProjectEdit],
        actor: UserId,
        description: str = "",
        origin: ChangeSetOrigin | None = None,
        client_key: str | None = None,
        key_shared: bool = False,
        admit_pins: PinAdmission,
        admit_kinds: KindAdmission = ANY_ITEM_KIND,
        exact_items: bool = False,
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
            key_shared=key_shared,
            admit_pins=admit_pins,
            admit_kinds=admit_kinds,
            exact_items=exact_items,
        )
        if isinstance(proposed, NothingToChange):
            raise DmwError(ErrorCode.INVALID_VALUE, "These edits change nothing.")
        return proposed

    async def _resume_proposal(
        self,
        record: ChangeSetRecord,
        edits: Sequence[ProjectEdit],
        actor: UserId,
        planning: _Planning,
    ) -> ChangeSetView:
        view = await self.change_set_view(record.change_set_id)
        if view.record.proposal_ready:
            return view
        if record.state is ChangeSetState.OPEN and view.diff.head == record.base_commit:
            plan = await planning(record.collection_id, record.base_commit, edits)
            # Locations first: every committed item can be found by its bare reference (D-3).
            await self._context.records.item_locations.register(
                record.collection_id, plan.created_item_ids
            )
            description = CommitDescription(message=plan.message, author=actor)
            first = FirstCommit(plan.changes, description) if plan.changes else None
            await commit_initial(self._context, record, first)
            view = await self.change_set_view(record.change_set_id)
        if view.diff.head != record.base_commit and view.check_run is None:
            await self.run_checks(record.change_set_id)
            view = await self.change_set_view(record.change_set_id)
        await complete_proposal(self._context, view.record, head=view.diff.head)
        return await self.change_set_view(record.change_set_id)

    async def commit_item_edits(  # noqa: PLR0913 - one commit, by keyword
        self,
        change_set_id: ChangeSetId,
        *,
        expected_head: GitObjectId,
        edits: Sequence[ProjectEdit],
        actor: UserId,
        run_checks: bool = True,
        client_key: str | None = None,
        admit_pins: PinAdmission,
        admit_kinds: KindAdmission = ANY_ITEM_KIND,
        rebuilt: frozenset[ItemId] = frozenset(),
        message: str | None = None,
        exact_items: bool = False,
        revision: bool = True,
    ) -> ChangeSetView:
        """Commit `edits` on `expected_head` and check the new head. Edits that change
        nothing make no commit and no new check run. Without `run_checks` the caller runs
        them once it has recorded what the commit was for (a candidate resolution). The
        record keeps a `client_key` with the head this write left. `admit_pins` is asked
        about the pins the edits write anew on `expected_head` (JD-2), `admit_kinds` about
        the kinds they write. `rebuilt`: the maintained items the edits rebuild, given only
        by `MaintainedItemService.commit_rebuilt` (ADR-0044). `message` says what the commit
        is for; by default, what the edits do. `exact_items`: as `propose` takes it."""
        record, _ = await self.project_change_set(change_set_id)
        await self.require_head(record, expected_head)
        plan = await self._planned(
            record.collection_id,
            expected_head,
            edits,
            admit_pins=admit_pins,
            admit_kinds=admit_kinds,
            rebuilt=rebuilt,
            exact_items=exact_items,
        )
        plan = replace(plan, message=message or plan.message, revision=revision)
        head = await self._commit_plan(record, expected_head, plan, actor)
        await record_keyed_commit(self._context, record, client_key, head or expected_head, actor)
        if head is not None and run_checks:
            await self.run_checks(change_set_id)
        return await self.change_set_view(change_set_id)

    async def update_from_main(
        self, change_set_id: ChangeSetId, *, expected_head: GitObjectId, actor: UserId
    ) -> ChangeSetView:
        """Merge `main` into the change set's branch, item by item (`main_updates`, ADR-0044):
        what landed on `main` since joins the change set, which is then checked; its maintained
        items are rebuilt there. Nothing to take, no commit. `CONTENT_VERSION_CONFLICT` if the
        head moved."""
        record, _ = await self.project_change_set(change_set_id)
        record.require_takes_commits()
        update = partial(
            update_from_main_in_store,
            self._context.open_store(record.collection_id),
            change_set_id=change_set_id,
            expected_head=expected_head,
            main_branch=self._context.main_branch,
            actor=actor,
        )
        if await in_worker_thread(update) is not None:
            await self.run_checks(change_set_id)
        return await self.change_set_view(change_set_id)

    async def fold_questions(  # noqa: PLR0913 - one fold, by keyword
        self,
        change_set_id: ChangeSetId,
        *,
        fold: QuestionFold,
        reviewed_head: GitObjectId,
        actor: UserId,
        comment: str | None = None,
        client_key: str | None = None,
    ) -> ChangeSetView:
        """Fold competency questions at `reviewed_head` into one (D6 fold): one commit at a
        new head, checked again. Who may fold is the caller's to admit (ADR-0026-D6)."""
        record, collection = await self.project_change_set(change_set_id)
        await self.require_head(record, reviewed_head)

        def read() -> tuple[StoredCompetencyQuestion, tuple[StoredCompetencyQuestion, ...]]:
            store = self._context.open_store(collection.collection_id)
            return folded_questions_at(store, reviewed_head, fold)

        kept, folded = await in_worker_thread(read)
        return await self.commit_item_edits(
            change_set_id,
            expected_head=reviewed_head,
            edits=fold_edits(fold, kept, folded),
            actor=actor,
            client_key=client_key,
            admit_pins=NO_LIBRARY_PINS,
            message=fold_message(fold, comment),
        )

    async def require_head(self, record: ChangeSetRecord, expected_head: GitObjectId) -> None:
        """`CONTENT_VERSION_CONFLICT` unless `expected_head` is the change set's head and it
        takes commits."""
        if await self._change_sets.change_set_head(record.change_set_id) != expected_head:
            raise DmwError(
                ErrorCode.CONTENT_VERSION_CONFLICT,
                "The change set has a newer head, or takes no commits; read it again.",
                details={"change_set_id": str(record.change_set_id), "state": record.state.value},
            )

    async def describe(self, change_set_id: ChangeSetId, *, description: str) -> None:
        """Say anew what an open change set proposes, as its proposer; one no longer open for
        commits keeps what it said."""
        record, _ = await self.project_change_set(change_set_id)
        if record.description != description and record.open_for_commits:
            described = replace(record, description=description, revision=record.revision + 1)
            await self._context.records.change_sets.replace(described)

    async def resubmit_change_set(
        self, change_set_id: ChangeSetId, *, actor: UserId, reason: str
    ) -> ChangeSetView:
        await self.project_change_set(change_set_id)
        await self._change_sets.resubmit_change_set(change_set_id, actor=actor, reason=reason)
        await self.run_checks(change_set_id)
        return await self.change_set_view(change_set_id)

    async def run_checks(
        self, change_set_id: ChangeSetId, start: checks.CheckStart = checks.CheckStart.AFTER_WRITE
    ) -> CheckRun:
        """Check the data model, then the conflicts, at the change set's head (`head_checks`)."""
        record, collection = await self.project_change_set(change_set_id)
        head = await self.displayed_head(record, collection)
        again = start is checks.CheckStart.REQUESTED
        check = partial(self._check_at, record, collection, again=again)
        return await checks.check_head(self._context, record, head, check, start)

    async def _check_at(
        self,
        record: ChangeSetRecord,
        collection: CollectionRecord,
        head: GitObjectId,
        *,
        again: bool = False,
    ) -> CheckRun:
        def read_change() -> ChangeScope:
            store = self._context.open_store(collection.collection_id)
            base = diff_base(store, record, head, self._context.main_branch)
            return ChangeScope(collection.project_id, base, touched_items(store, base, head))

        run = await run_checks_at(
            self._context,
            change_set_id=record.change_set_id,
            collection_id=collection.collection_id,
            commit=head,
            change=await in_worker_thread(read_change),
            again=again,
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

    async def keyed_change_set(
        self, project_id: ProjectId, client_key: str
    ) -> ChangeSetRecord | None:
        """The change set proposed in the project under `client_key`, whoever proposed it, in
        any state, so its caller tells one that still takes commits from a closed one."""
        collection = await self._project_content.project_content(project_id)
        return await self._context.records.change_sets.find_by_client_key_any_author(
            collection.collection_id, client_key
        )

    async def run_conflict_check(self, change_set_id: ChangeSetId) -> ConflictCheckRun:
        """The conflict check on the change set's head, with its latest check run."""
        record, collection = await self.project_change_set(change_set_id)
        checks.require_open_for_checks(record)
        head = await self.displayed_head(record, collection)
        check_run = await self._context.records.check_runs.latest_for(change_set_id, head)
        return await self._run_conflict_check(record, collection, head, check_run)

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

    async def _planned(  # noqa: PLR0913 - one plan and its admissions
        self,
        collection_id: CollectionId,
        at_commit: GitObjectId,
        edits: Sequence[ProjectEdit],
        *,
        admit_pins: PinAdmission,
        admit_kinds: KindAdmission,
        rebuilt: frozenset[ItemId] = frozenset(),
        exact_items: bool = False,
    ) -> PlannedItemEdits:
        return await plan_project_edits(
            self._context,
            self._libraries,
            collection_id,
            at_commit,
            edits,
            admit_pins=admit_pins,
            admit_kinds=admit_kinds,
            rebuilt=rebuilt,
            exact_items=exact_items,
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
        return await self._change_sets.commit_to_change_set(
            record.change_set_id,
            expected_head=expected_head,
            changes=plan.changes,
            description=CommitDescription(message=plan.message, author=actor),
            created_items=plan.created_item_ids,
            revision=plan.revision,
        )
