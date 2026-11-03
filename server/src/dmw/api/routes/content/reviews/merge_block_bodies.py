"""What blocks a merge, as the review page shows it (docs/components/reviews.md R-3)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal, Self

from pydantic import BaseModel, ConfigDict, Field

from dmw.api.maintained_rebuild_bodies import MaintainedRebuildBody
from dmw.api.routes.content.change_sets.change_set_bodies import CheckFindingBody

if TYPE_CHECKING:
    from dmw.content.public.reviews import MergeBlocks, ShapeViolation, ShapeViolations
    from dmw.content.public.services import MaintainedBlock, MaintainedBlocks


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


class ShapeViolationsBody(_Body):
    introduced: list[ShapeViolationBody] = Field(
        description="Violations the change brings, which its base does not have: they block "
        "the merge until the change set is revised (its model or its shapes)."
    )
    pre_existing: list[ShapeViolationBody] = Field(
        description="Violations the base already has: listed, never blocking."
    )
    unlisted_introduced: int = Field(
        description="New violations the engine's counts prove beyond the listed ones: they "
        "block the merge too."
    )
    uncompared_check_ids: list[str] = Field(
        description="Checks whose violations are not all listed, at the head or the base: they "
        "are not compared and block nothing; their failing check needs the acknowledgement."
    )

    @classmethod
    def of(cls, violations: ShapeViolations) -> Self:
        return cls(
            introduced=[ShapeViolationBody.of(violation) for violation in violations.introduced],
            pre_existing=[
                ShapeViolationBody.of(violation) for violation in violations.pre_existing
            ],
            unlisted_introduced=violations.unlisted_introduced,
            uncompared_check_ids=list(violations.uncompared_check_ids),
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


class MergeBlocksBody(_Body):
    """What no acknowledgement merges (R-3): send the change set back to be revised, or, for
    items it keeps up to date, wait for their rebuild or update it from `main`."""

    blocked: bool
    inconsistency_check_ids: list[str] = Field(
        description="Failing consistency checks of the model at the head."
    )
    shape_violations: ShapeViolationsBody
    maintained_items: list[MaintainedBlockBody] = Field(
        default_factory=list,
        description="Items kept up to date that the merge would land out of date (ADR-0044).",
    )
    maintained_cycle: list[str] = Field(
        default_factory=list, description="Kept-up-to-date items that are built from each other."
    )
    maintained_rebuild: MaintainedRebuildBody | None = Field(
        default=None,
        description="Module C's rebuild of those items at the reviewed head: its state, its "
        "Run and why it failed. null where no item waits for one.",
    )

    @classmethod
    def of(
        cls,
        blocks: MergeBlocks,
        maintained: MaintainedBlocks,
        rebuild: MaintainedRebuildBody | None = None,
    ) -> Self:
        return cls(
            blocked=blocks.any or maintained.any,
            inconsistency_check_ids=list(blocks.inconsistency_check_ids),
            shape_violations=ShapeViolationsBody.of(blocks.shape_violations),
            maintained_items=[MaintainedBlockBody.of(block) for block in maintained.items],
            maintained_cycle=[str(item) for item in maintained.cycle],
            maintained_rebuild=rebuild,
        )
