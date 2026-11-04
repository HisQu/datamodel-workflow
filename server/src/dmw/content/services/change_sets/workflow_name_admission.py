"""The merge admission of one current Workflow per name (workflow-names WN-1; Sol r1 S2; the
orchestrator, 4 Nov 08:53): a change set that adds or renames a Workflow under a name another
Workflow took on the target since their common base is refused, naming that Workflow. Its
proposer renames theirs or edits that one. Judged on the trees the merge combines, as
`names_merged_since` reads them; a name the tree held when the change set was proposed is none,
so a replay that keeps a recorded state's second Workflow under it merges (WN-3f)."""

from __future__ import annotations

from functools import cache
from typing import TYPE_CHECKING, final

from dmw.content.domain.collections import CollectionKind
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.project.named_versions import names_merged_since
from dmw.content.services.change_sets.change_set_heads import touched_items
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.process_listing import ListedModule, module_workflows
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import CollectionVersionRef

if TYPE_CHECKING:
    from dmw.content.domain.change_sets import ChangeSetRecord
    from dmw.content.process.workflow_offers import ListedWorkflow
    from dmw.content.project.named_versions import NameMergedSince
    from dmw.content.services.context import ContentContext
    from dmw.kernel.ids import CollectionId
    from dmw.kernel.refs import GitObjectId


@final
class WorkflowNameAdmission:
    __slots__ = ("_context",)

    def __init__(self, context: ContentContext) -> None:
        self._context = context

    async def require_mergeable(
        self, record: ChangeSetRecord, head: GitObjectId, target_head: GitObjectId | None
    ) -> None:
        """Refuses with `CHANGE_SET_MERGE_CONFLICT` a merge of `head` onto `target_head` that
        would leave two current Workflows under one name. A change set that touches no
        Workflow is never read further."""
        found = await self._context.records.collections.find(record.collection_id)
        if target_head is None or found is None or found.kind is not CollectionKind.PROJECT_CONTENT:
            return
        clashes = await in_worker_thread(
            lambda: self._clashes(record.collection_id, head, target_head, record.base_commit)
        )
        if not clashes:
            return
        holder = clashes[0].holder
        raise DmwError(
            ErrorCode.CHANGE_SET_MERGE_CONFLICT,
            f"A Workflow named “{holder.name}” was merged since this change set was proposed: "
            "rename yours, or edit that one.",
            details={
                "change_set_id": str(record.change_set_id),
                "rule": "workflow_name_held",
                "workflow": str(holder.reference),
                "written": str(clashes[0].written.reference),
            },
        )

    def _clashes(
        self,
        collection_id: CollectionId,
        head: GitObjectId,
        target_head: GitObjectId,
        opened_at: GitObjectId,
    ) -> tuple[NameMergedSince, ...]:
        store = self._context.open_store(collection_id)
        common = store.merge_base(target_head, head) or opened_at
        if not any(
            location.kind is ProjectItemKind.WORKFLOW
            for location in touched_items(store, common, head)
        ):
            return ()

        @cache
        def at(commit: GitObjectId) -> tuple[ListedWorkflow, ...]:
            module = ListedModule(CollectionVersionRef(collection_id, commit), None)
            return tuple(named for named, _ in module_workflows(self._context, (module,)))

        return names_merged_since(
            common=at(common), opened=at(opened_at), head=at(head), target=at(target_head)
        )
