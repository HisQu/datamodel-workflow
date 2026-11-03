"""The port through which the built-in tool steps reach the batch owner (E4).

`builtin:run_plan_units@1` and the parts `builtin:assemble_vita_abox@1` and the acceptance
step take from a Run's sub-Runs belong to the batch owner (`threads/batches`), a layer above
the tool turns. They reach it only through `BatchSteps`, which the batch owner implements
(`batches/services/step_runs.py`) and the module's composition connects. `Deferred` is what
the step answers while its batch runs: the batch holds the turn's claim and records the
result itself.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, Protocol, final

from dmw.threads.extraction_planning.currency import stale_units

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.kernel.errors import DmwError
    from dmw.kernel.ids import BatchId, ThreadId
    from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
    from dmw.threads.domain.turn_entries import InstanceDataSet
    from dmw.threads.protocol.tool_turns import ToolValue
    from dmw.threads.services.tool_turns.builtin_claims import BuiltinTurnClaim


@final
class Deferred:
    """The batch holds the turn's claim now and records its result; record nothing."""


DEFERRED: Final = Deferred()


@dataclass(frozen=True, slots=True)
class UnitParts:
    """The units of one batch as they are now: each unit's final output, the earlier-part
    outputs frozen into its run, and the plan's dependencies."""

    current: Mapping[str, tuple[str, InstanceDataSet]]
    made_from: Mapping[str, tuple[str, ...]]
    depends_on: Mapping[str, tuple[str, ...]]

    def stale(self, named: Mapping[str, str]) -> frozenset[str]:
        """The units whose named output, or an earlier part it was made from, changed."""
        current = {unit: found[0] for unit, found in self.current.items()}
        return stale_units(self.depends_on, named, current, self.made_from)


class BatchSteps(Protocol):
    async def run(
        self, claim: BuiltinTurnClaim, request: ToolTurnRequestedPayload, /
    ) -> dict[str, ToolValue] | Deferred:
        """Run `run_plan_units`: start or find its batch, or its outputs once it is done."""
        ...

    async def settled(
        self, batch_id: BatchId, /
    ) -> tuple[BuiltinTurnClaim, dict[str, ToolValue] | DmwError] | None:
        """After a batch round: the step turn's result to record, once its batch is final."""
        ...

    async def advance(self, thread_id: ThreadId, /) -> None:
        """Let the Run go on once its step's result is recorded."""
        ...

    async def run_units(
        self, run_thread: ThreadId, plan_digest: str, unit_threads: set[ThreadId], /
    ) -> UnitParts:
        """The units of the batch a step of `run_thread` ran for the plan, as they are now;
        a part from another Run, plan or attempt is refused."""
        ...
