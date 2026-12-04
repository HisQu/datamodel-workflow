"""Module B's few-shot dependents and proposed carry-forward revisions."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.content.domain.change_sets import STATES_THAT_TAKE_COMMITS
from dmw.content.domain.project_items import FewShotExampleVersion
from dmw.content.impact.model import Dependent, ImpactDecisionKind
from dmw.content.project.edit_operations import ReplaceItem
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.services.change_sets.edit_planning import NO_LIBRARY_PINS
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import SegmentRef, VersionRef

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.domain.project_items import ChangeSetView
    from dmw.content.impact.model import ImpactDecision, ImpactReport
    from dmw.content.persistence.ports import ChangeSetRecords
    from dmw.content.services.change_sets.project_change_sets import ProjectChangeSetService
    from dmw.content.services.project.project_content import ProjectContentService
    from dmw.kernel.ids import ChangeSetId, ProjectId, UserId


def _document_of(anchor: SegmentRef | VersionRef) -> VersionRef:
    return anchor.document if isinstance(anchor, SegmentRef) else anchor


@final
class FewShotDependents:
    """Few-shot examples whose `source` names a segment or a document (reviews.md R-6):
    module B's dependents. The example's input text is the quote."""

    __slots__ = ("_project_change_sets", "_project_content", "_records")

    def __init__(
        self,
        project_content: ProjectContentService,
        project_change_sets: ProjectChangeSetService,
        records: ChangeSetRecords,
    ) -> None:
        self._project_content = project_content
        self._project_change_sets = project_change_sets
        self._records = records

    async def dependents_of(
        self, project_id: ProjectId, documents: frozenset[VersionRef]
    ) -> list[Dependent]:
        if await self._project_content.find_project_content(project_id) is None:
            return []
        version = await self._project_content.latest_version(project_id)
        found: list[Dependent] = []
        async for reference in self._project_content.iter_item_references(
            version, ProjectItemKind.FEW_SHOT_EXAMPLE
        ):
            item = await self._project_content.open_item(reference)
            if not isinstance(item, FewShotExampleVersion):
                continue
            anchor = _parse_source(item.content.source)
            if anchor is None or _document_of(anchor) not in documents:
                continue
            found.append(
                Dependent(
                    "content", "few_shot_example", str(reference), anchor, item.content.input_text
                )
            )
        return found

    async def apply(
        self,
        decisions: Sequence[ImpactDecision],
        report: ImpactReport,  # noqa: ARG002 - examples need no other findings
    ) -> None:
        """Propose carried examples in one change set; other decisions change no item."""
        carried: list[tuple[ImpactDecision, ReplaceItem]] = []
        project_id = None
        actor = None
        for decision in decisions:
            if decision.decision is not ImpactDecisionKind.CARRY_FORWARD:
                continue
            reference = VersionRef.parse(decision.identifier)
            item = await self._project_content.open_item(reference)
            if not isinstance(item, FewShotExampleVersion) or decision.new_anchor is None:
                raise DmwError(
                    ErrorCode.INVALID_VALUE, "Carry-forward needs an example and anchor."
                )
            collection = (
                await self._project_content.collection_of_item(reference.item_id)
            ).project_id
            if project_id is not None and project_id != collection:
                raise DmwError(ErrorCode.INVALID_VALUE, "Examples must belong to one project.")
            project_id = collection
            actor = decision.decided_by
            carried.append(
                (
                    decision,
                    ReplaceItem(
                        item_id=reference.item_id,
                        based_on=reference.version,
                        content=item.content.model_copy(update={"source": decision.new_anchor}),
                    ),
                )
            )
        if not carried or project_id is None or actor is None:
            return
        proposal = await self._carry_proposal(
            project_id, decisions[0].change_set_id, [edit for _, edit in carried], actor
        )
        # A retry or a later decision commits only what the proposal lacks.
        missing = [
            edit for decision, edit in carried if not await self._carries(proposal, decision)
        ]
        if missing:
            await self._project_change_sets.commit_item_edits(
                proposal.record.change_set_id,
                expected_head=proposal.diff.head,
                edits=missing,
                actor=actor,
                admit_pins=NO_LIBRARY_PINS,
            )

    async def _carry_proposal(
        self,
        project_id: ProjectId,
        change_set_id: ChangeSetId,
        edits: Sequence[ReplaceItem],
        actor: UserId,
    ) -> ChangeSetView:
        """The open proposal of this corpus update's carried examples, opened with `edits`
        if there is none. A merged or scrapped one takes no commits: the next is keyed
        after it."""
        collection_id = (await self._project_content.project_content(project_id)).collection_id
        key = f"impact:{change_set_id}:few-shot"
        existing = await self._records.find_by_client_key_any_author(collection_id, key)
        while existing is not None and existing.state not in STATES_THAT_TAKE_COMMITS:
            key = f"impact:{change_set_id}:few-shot:after:{existing.change_set_id}"
            existing = await self._records.find_by_client_key_any_author(collection_id, key)
        # The opener's key resumes an existing proposal, even an interrupted first commit;
        # the caller then commits its own edits under its own name.
        return await self._project_change_sets.propose_change_set(
            project_id=project_id,
            title="Carry forward few-shot examples after a corpus update",
            edits=edits if existing is None else (),
            actor=actor if existing is None else existing.opened_by,
            client_key=key,
            admit_pins=NO_LIBRARY_PINS,
        )

    async def _carries(self, proposal: ChangeSetView, decision: ImpactDecision) -> bool:
        new = next(
            (item.new for item in proposal.diff.items if str(item.old) == decision.identifier),
            None,
        )
        proposed = None if new is None else await self._project_content.open_item(new)
        return (
            isinstance(proposed, FewShotExampleVersion)
            and proposed.content.source == decision.new_anchor
        )


def _parse_source(source: str | None) -> SegmentRef | VersionRef | None:
    if source is None:
        return None
    try:
        return SegmentRef.parse(source) if "#" in source else VersionRef.parse(source)
    except DmwError:
        return None
