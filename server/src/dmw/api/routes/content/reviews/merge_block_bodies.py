"""What blocks a merge, as the review page shows it (docs/components/reviews.md R-3)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Self

from pydantic import BaseModel, ConfigDict, Field

from dmw.api.routes.content.change_sets.change_set_bodies import CheckFindingBody

if TYPE_CHECKING:
    from dmw.content.public.reviews import MergeBlocks, ShapeViolation, ShapeViolations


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


class MergeBlocksBody(_Body):
    """What no acknowledgement merges (R-3): send the change set back to be revised."""

    blocked: bool
    inconsistency_check_ids: list[str] = Field(
        description="Failing consistency checks of the model at the head."
    )
    shape_violations: ShapeViolationsBody

    @classmethod
    def of(cls, blocks: MergeBlocks) -> Self:
        return cls(
            blocked=blocks.any,
            inconsistency_check_ids=list(blocks.inconsistency_check_ids),
            shape_violations=ShapeViolationsBody.of(blocks.shape_violations),
        )
