"""What a host's hosting change writes, and when the Thread may go live on a PC (T-8)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.kernel.ids import ConnectorId
from dmw.threads.domain.entries import HostingChange, HostingChangedPayload, HostingReason
from dmw.threads.domain.lifecycles import THREAD_STATE_MACHINE, ThreadEvent, ThreadState
from dmw.threads.services.thread_log.guards import require_no_open_turn

if TYPE_CHECKING:
    from dmw.threads.domain.host_change_format import CarriedSettings
    from dmw.threads.domain.path_types import PathView


def hosting_change(
    change: HostingChange,
    reason: HostingReason,
    connector_id: ConnectorId | None = None,
    settings: CarriedSettings | None = None,
) -> HostingChangedPayload:
    """`settings`: the host's own, stored in the same entry (format 2)."""
    connector = str(connector_id) if connector_id is not None else None
    return HostingChangedPayload(
        kind="hosting_changed",
        change=change,
        connector_id=connector,
        reason=reason,
        format=1 if settings is None else 2,
        settings=settings,
    )


def live_on(view: PathView) -> ConnectorId | None:
    """The PC the Thread is live on, if it is live."""
    connector = view.attached_connector if view.state is ThreadState.LIVE else None
    return ConnectorId.parse(connector) if connector is not None else None


def require_attachable(view: PathView, leaves: ConnectorId | None) -> None:
    """The Thread may go live on another PC than `leaves`, the one it is live on: a move only
    while no turn is open, which would answer for a Thread no longer there."""
    THREAD_STATE_MACHINE.apply(view.state, ThreadEvent.ATTACH)
    if leaves is not None:
        require_no_open_turn(view)
