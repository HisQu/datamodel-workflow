"""Module B's few-shot dependents and proposed carry-forward revisions."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.content.domain.project_items import FewShotExampleVersion
from dmw.content.impact.model import Dependent, ImpactDecisionKind
from dmw.content.project.edit_operations import ReplaceItem
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import SegmentRef, VersionRef

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.impact.model import ImpactDecision
    from dmw.content.persistence.ports import ChangeSetRecords
    from dmw.content.services.change_sets.project_change_sets import ProjectChangeSetService
    from dmw.content.services.project.project_content import ProjectContentService
    from dmw.kernel.ids import ProjectId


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

    async def apply(self, decisions: Sequence[ImpactDecision]) -> None:
        """Propose one change set for carried examples; other decisions change no item."""
        edits: list[ReplaceItem] = []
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
            edits.append(
                ReplaceItem(
                    item_id=reference.item_id,
                    based_on=reference.version,
                    content=item.content.model_copy(update={"source": decision.new_anchor}),
                )
            )
        if edits and project_id is not None and actor is not None:
            key = f"impact:{decisions[0].change_set_id}:few-shot"
            project_collection = await self._project_content.project_content(project_id)
            existing = await self._records.find_by_client_key(
                project_collection.collection_id, None, key
            )
            if existing is not None and existing.opened_by != actor:
                raise DmwError(
                    ErrorCode.RESOURCE_ALREADY_EXISTS,
                    "Another curator already proposed these carried examples.",
                    details={"change_set_id": str(existing.change_set_id)},
                )
            proposal = await self._project_change_sets.propose_change_set(
                project_id=project_id,
                title="Carry forward few-shot examples after a corpus update",
                edits=edits,
                actor=actor,
                client_key=key,
            )
            # A retry may contain only decisions whose inserts did not finish.
            # Resume the same complete proposal; never record an example it lacks.
            proposed = {str(item.old): item.new for item in proposal.diff.items}
            for decision in decisions:
                if decision.decision is not ImpactDecisionKind.CARRY_FORWARD:
                    continue
                new = proposed.get(decision.identifier)
                proposed_item = None if new is None else await self._project_content.open_item(new)
                if (
                    not isinstance(proposed_item, FewShotExampleVersion)
                    or proposed_item.content.source != decision.new_anchor
                ):
                    raise DmwError(
                        ErrorCode.RESOURCE_ALREADY_EXISTS,
                        "The existing carry-forward proposal does not include this example.",
                    )


def _parse_source(source: str | None) -> SegmentRef | VersionRef | None:
    if source is None:
        return None
    try:
        return SegmentRef.parse(source) if "#" in source else VersionRef.parse(source)
    except DmwError:
        return None
