"""Whether a Thread's attached connector also runs other participants' turns (FR-THREAD-4 as
amended by R2; built provisionally, awaiting acceptance).

A PC's connector runs only its owner's turns: no one's agent runs on another person's
subscription (Q-101). A server host runs anyone's, each charged to its causer (ADR-0023).
Server keys answer which connector is one; they are built after module C and connect here.
Until they do, no connector serves participants, so a participant's turn waits for their own.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, final

from dmw.kernel.ids import ConnectorId

if TYPE_CHECKING:
    from dmw.threads.domain.path_types import PathView


class ParticipantRoutes(Protocol):
    """Server keys, as the runner sees them."""

    async def serves_participants(self, connector_id: ConnectorId) -> bool:
        """Whether `connector_id` is a server host; a PC's connector is not one."""
        ...


@final
class RouteSharing:
    __slots__ = ("_routes",)

    def __init__(self) -> None:
        self._routes: ParticipantRoutes | None = None

    def connect(self, routes: ParticipantRoutes) -> None:
        self._routes = routes

    async def serves_participants(self, view: PathView) -> bool:
        attached = view.attached_connector
        if attached is None or self._routes is None:
            return False
        return await self._routes.serves_participants(ConnectorId.parse(attached))
