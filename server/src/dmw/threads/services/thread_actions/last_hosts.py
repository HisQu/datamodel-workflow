"""Where each person last ran a Thread they host (F55), kept from the Thread log (BA12-02): the
automatic host (`AutomaticHosting`) prefers it, on the server for every browser alike.

A person's own step that leaves the Thread live on their connector with a route makes that
connector, route and permission profile their last host: going live, a hand-off to them, and
a settings change while it runs, such as the route a taker sets after the hand-off. A
connector that comes back on its own changes nothing.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.kernel.ids import ConnectorId, UserId
from dmw.threads.domain.entries import (
    EntryKind,
    HostingChange,
    HostingChangedPayload,
    HostingReason,
)
from dmw.threads.domain.lifecycles import ThreadState
from dmw.threads.persistence.last_hosts import LastHost

if TYPE_CHECKING:
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.events import ThreadEntryAppended
    from dmw.threads.services.dependencies import ServiceContext


def chooses_a_host(entry: ThreadEntry) -> bool:
    """Whether the entry is a person's step that may leave the Thread running on their PC."""
    match entry.kind:
        case EntryKind.SETTINGS_CHANGED | EntryKind.HOST_CHANGED:
            return True
        case EntryKind.HOSTING_CHANGED:
            payload = entry.payload
            return (
                isinstance(payload, HostingChangedPayload)
                and payload.change is HostingChange.WENT_LIVE
                and payload.reason is HostingReason.ATTACHED
            )
        case _:
            return False


@final
class LastHostRecorder:
    __slots__ = ("_context",)

    def __init__(self, context: ServiceContext) -> None:
        self._context = context

    async def on_entry_appended(self, event: ThreadEntryAppended) -> None:
        if event.imported_example:
            return
        storage = self._context.storage
        stored = await storage.entries.find(event.thread_id, event.number)
        if stored is None or not chooses_a_host(stored.entry()):
            return
        view = (await self._context.runner.load(event.thread_id)).view
        route = view.settings.route
        if view.state is not ThreadState.LIVE or view.attached_connector is None or route is None:
            return
        await storage.last_hosts.save(
            UserId.parse(view.host),
            LastHost(
                connector_id=ConnectorId.parse(view.attached_connector),
                route=route,
                permission_profile=view.settings.permission_profile,
            ),
            at=stored.at,
        )
