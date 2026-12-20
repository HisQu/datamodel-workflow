"""Which batches are large (R10): module A's project rule `large_batch_pilot_above`, which A
alone records and the batch step applies. The composition root attaches A's rule once both
modules are built, as module D's `PublishingRules` is attached."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.kernel.errors import DmwError, ErrorCode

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
        """The project's rule. Unattached is a wiring fault, never "off": it would drop a limit
        a project switched on, so it fails closed."""
        if self._rule is None:
            raise DmwError(ErrorCode.INTERNAL_ERROR, "Batch runs have no large-batch rule.")
        return await self._rule.pilot_above(project_id)
