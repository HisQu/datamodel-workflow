"""What blocks a merge, as the review page shows it (docs/components/reviews.md R-3)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, JsonValue

from dmw.api.maintained_rebuild_bodies import MaintainedRebuildBody
from dmw.api.routes.content.change_sets.change_set_bodies import CheckFindingBody
from dmw.api.routes.content.reviews.conflict_check_bodies import FindingItemBody
from dmw.content.public.reviews import BlockGroup, ReviewActionName, block_remedies

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.public.reviews import (
        ContradictingItem,
        FindingSplit,
        MergeBlocks,
        ShapeViolation,
        ShapeViolations,
    )
    from dmw.content.public.services import (
        MaintainedBlock,
        MaintainedBlocks,
        ViewBlock,
        ViewUpdate,
    )


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class ShapeViolationBody(_Body):
    check_id: str = Field(description="The shapes item's version reference.")
    check_title: str | None = Field(description="The shapes item's name.")
    finding: CheckFindingBody

    @classmethod
    def of(cls, violation: ShapeViolation) -> Self:
        return cls(
            check_id=violation.check_id,
            check_title=violation.check_title,
            finding=CheckFindingBody.of(violation.finding),
        )


class FindingSplitBody(_Body):
    """Findings of the head split by whether its base had them."""

    introduced: list[ShapeViolationBody] = Field(
        description="Findings the change brings, which its base does not have. New violations "
        "block the merge until the change set is revised (its model or its shapes)."
    )
    pre_existing: list[ShapeViolationBody] = Field(
        description="Findings the base already has: listed, never blocking."
    )
    upstream: list[ShapeViolationBody] = Field(
        description="Findings about terms an upstream owner brings in this change, through a "
        "pin it adds or moves: theirs, listed, never blocking."
    )
    unlisted_introduced: int = Field(
        description="New findings the engine's counts prove beyond the listed ones; new "
        "violations among them block the merge too."
    )
    uncompared_check_ids: list[str] = Field(
        description="Checks whose findings are not all listed, at the head or the base: they "
        "are not compared and block nothing; a failing check needs the acknowledgement."
    )

    @classmethod
    def of(cls, split: FindingSplit) -> Self:
        return cls(
            introduced=[ShapeViolationBody.of(finding) for finding in split.introduced],
            pre_existing=[ShapeViolationBody.of(finding) for finding in split.pre_existing],
            upstream=[ShapeViolationBody.of(finding) for finding in split.upstream],
            unlisted_introduced=split.unlisted_introduced,
            uncompared_check_ids=list(split.uncompared_check_ids),
        )


class ShapeViolationsBody(FindingSplitBody):
    """The violations, and beside them the warnings and infos, split the same way."""

    non_blocking: FindingSplitBody = Field(
        description="The warnings and infos, split the same way; they never block."
    )

    @classmethod
    def of_violations(cls, violations: ShapeViolations) -> Self:
        return cls(
            **dict(FindingSplitBody.of(violations)),
            non_blocking=FindingSplitBody.of(violations.non_blocking),
        )


class MaintainedBlockBody(_Body):
    """An item the change keeps up to date that the merge would land out of date (ADR-0044)."""

    role: str
    item_id: str
    name: str | None = Field(description="The item's name; null where the item is missing.")
    step: str = Field(description="The declared step version that builds the item.")
    state: Literal["stale", "unbuildable"]
    problem: str | None = Field(description="Why the item cannot be built, if it cannot.")
    fix: Literal["rebuild", "update_from_main", "change_declaration"]

    @classmethod
    def of(cls, block: MaintainedBlock) -> Self:
        return cls.model_validate(block.details())


class DocumentViewBlockBody(_Body):
    """A term the project's bound document view names that the merged data model would lack in
    the role the view uses it (document-view.md DV-3): the merge refuses it until the change
    fixes the view or keeps the term."""

    field: str = Field(description="The view's field that names the term.")
    term: str | None = Field(
        description="The term's IRI; null where the bound item is no document view at all."
    )
    role: Literal["class", "property"] | None = Field(
        description="What the view uses the term as; null with `term`."
    )
    message: str = Field(description="The merge's refusal of it, in English.")

    @classmethod
    def of(cls, block: ViewBlock) -> Self:
        return cls(
            field=block.problem.path,
            term=block.term,
            role=block.role,
            message=block.problem.message,
        )


class DocumentViewUpdateBody(_Body):
    """The update of the bound document view that clears its blocks in the same change set
    (#283): renamed terms under their new names, removed terms left out of their lists. The
    web app commits it as a `replace` edit of `item_id` based on `based_on`."""

    item_id: str
    based_on: str = Field(description="The view's version at the head: the edit's `based_on`.")
    content: JsonValue = Field(description="The view's new definition, as an edit carries it.")

    @classmethod
    def of(cls, update: ViewUpdate) -> Self:
        return cls(
            item_id=str(update.reference.item_id),
            based_on=str(update.reference.version),
            content=update.artifact.model_dump(mode="json", by_alias=True, exclude_none=True),
        )


class ContradictingItemBody(_Body):
    """An item the change set leaves as it is that states what a failing consistency check
    is about: an individual in contradiction with the head's data model."""

    item: FindingItemBody
    findings: list[CheckFindingBody] = Field(
        description="The failing consistency findings about what it states: what in it "
        "contradicts the head's data model."
    )
    retirable: bool = Field(
        description="The change set may remove it as it stands: a few-shot example, module, "
        "shapes graph or derivation rule that no upstream pin names."
    )

    @classmethod
    def of(cls, entry: ContradictingItem) -> Self:
        return cls(
            item=FindingItemBody.of(entry.item),
            findings=[CheckFindingBody.of(finding) for finding in entry.findings],
            retirable=entry.retirable,
        )


class MergeBlocksBody(_Body):
    """What no acknowledgement merges (R-3): send the change set back to be revised, or, for
    items it keeps up to date, wait for their rebuild or update it from `main`."""

    blocked: bool
    unchecked: bool = Field(
        description="No check run covers the head, so it cannot show it is consistent: run its "
        "checks first."
    )
    inconsistency_check_ids: list[str] = Field(
        description="Failing consistency checks of the model at the head."
    )
    contradicting_items: list[ContradictingItemBody] = Field(
        default_factory=list,
        description="With a failing consistency check, the items the change set leaves as they "
        "are that state what it is about, most contradictions first.",
    )
    shape_violations: ShapeViolationsBody
    maintained_items: list[MaintainedBlockBody] = Field(
        default_factory=list,
        description="Items kept up to date that the merge would land out of date (ADR-0044).",
    )
    maintained_cycle: list[str] = Field(
        default_factory=list, description="Kept-up-to-date items that are built from each other."
    )
    document_view: list[DocumentViewBlockBody] = Field(
        default_factory=list,
        description="Terms the bound document view names that the merge would leave the data "
        "model without (DV-3).",
    )
    document_view_update: DocumentViewUpdateBody | None = Field(
        default=None,
        description="The update of the document view that clears `document_view` in this "
        "change set; null where a person must revise the view.",
    )
    maintained_rebuild: MaintainedRebuildBody | None = Field(
        default=None,
        description="Module C's rebuild of those items at the reviewed head: its state, its "
        "Run and why it failed. null where no item waits for one.",
    )
    remedies: dict[BlockGroup, list[ReviewActionName]] = Field(
        default_factory=dict,
        description="For each group that blocks, the review actions that move it on; whether "
        "the caller may take one is its refusal in the review's `actions`. None merges past it.",
    )

    @classmethod
    def of(
        cls,
        blocks: MergeBlocks,
        maintained: MaintainedBlocks,
        rebuild: MaintainedRebuildBody | None = None,
        document_view: Sequence[ViewBlock] = (),
        view_update: ViewUpdate | None = None,
    ) -> Self:
        groups = {
            BlockGroup.UNCHECKED: blocks.unchecked,
            BlockGroup.INCONSISTENCY: bool(blocks.inconsistency_check_ids),
            BlockGroup.SHAPE_VIOLATIONS: blocks.shape_violations.blocks,
            BlockGroup.MAINTAINED_ITEMS: maintained.any,
            BlockGroup.DOCUMENT_VIEW: bool(document_view),
        }
        remedies = block_remedies(group for group, blocking in groups.items() if blocking)
        return cls(
            remedies={group: list(actions) for group, actions in remedies.items()},
            blocked=blocks.any or maintained.any or bool(document_view),
            unchecked=blocks.unchecked,
            inconsistency_check_ids=list(blocks.inconsistency_check_ids),
            contradicting_items=[
                ContradictingItemBody.of(entry) for entry in blocks.contradicting_items
            ],
            shape_violations=ShapeViolationsBody.of_violations(blocks.shape_violations),
            maintained_items=[MaintainedBlockBody.of(block) for block in maintained.items],
            maintained_cycle=[str(item) for item in maintained.cycle],
            maintained_rebuild=rebuild,
            document_view=[DocumentViewBlockBody.of(block) for block in document_view],
            document_view_update=(
                DocumentViewUpdateBody.of(view_update) if view_update is not None else None
            ),
        )
