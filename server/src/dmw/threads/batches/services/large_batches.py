"""Which batches are large (R10): module A's project rule `large_batch_pilot_above`, which A
alone records and the batch step applies. The composition root attaches A's rule once both
modules are built, as module D's `PublishingRules` is attached."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

if TYPE_CHECKING:
    from dmw.kernel.ids import ProjectId
    from dmw.threads.ports import LargeBatchRule


@final
class LargeBatches:
    __slots__ = ("_rule",)

    def __init__(self) -> None:
        self._rule: LargeBatchRule | None = None

    def attach(self, rule: LargeBatchRule) -> None:
        self._rule = rule

    async def pilot_above(self, project_id: ProjectId) -> int | None:
        """The project's rule; off where no rule is attached, as the rule's own default."""
        return None if self._rule is None else await self._rule.pilot_above(project_id)
