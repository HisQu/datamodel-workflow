"""When a batch's route may take its next call: the seam for a rate budget per provider
route (requests per minute and per day; audit §9.1, AUD-59 quotas).

The budget belongs to the route, not to the batch: one owner, the route's own
configuration on the starter's PC (connector.md CN-3), next to its key. A batch never
fails an item for the budget; it holds, and starts the next item when the budget allows,
the next day if need be. Until routes declare and report their budgets, every route is
unlimited here, and only GTA's reported `rate_limited` status and the backoff after a
refused call slow a batch down (scheduler `route_condition`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, final

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.kernel.ids import ConnectorId
    from dmw.threads.connector_hub.protocol.turns import TurnRoute


class RouteBudget(Protocol):
    async def next_call_at(
        self, connector_id: ConnectorId, route: TurnRoute, now: datetime
    ) -> datetime | None:
        """The earliest time the route may take another call; `None`: now."""
        ...


@final
class UnlimitedRouteBudget:
    """No route declares a budget yet: every call may start now."""

    async def next_call_at(
        self, connector_id: ConnectorId, route: TurnRoute, now: datetime
    ) -> datetime | None:
        del connector_id, route, now
        return None
