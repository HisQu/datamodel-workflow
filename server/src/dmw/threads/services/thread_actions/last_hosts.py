"""Where each person last ran a Thread they host (F55), kept from the Thread log (BA12-02): the
automatic host (`AutomaticHosting`) prefers it, on the server for every browser alike.

A person's own step that leaves the Thread live on their connector makes that connector their
last PC, and, with a route that connector offers, that connector, route and permission profile
their last LLM: going live, a hand-off to them, and a settings change while it runs, such as the
route a taker sets after the hand-off. A run without an LLM, or on a PC without the Thread's
route kept as its setting, leaves the last LLM as it was (Sol R3 S3, narrow S10). A
connector that comes back on its own changes nothing. All of it is read at that entry's own
place in the log, not from the Thread as it is when the entry is noticed: a later detach or
hand-off neither drops nor rewrites the choice (BA14-02).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.kernel.ids import ConnectorId, UserId
from dmw.kernel.refs import ThreadEntryRef
from dmw.threads.capabilities.resolution import route_unavailability
from dmw.threads.domain.entries import (
    EntryKind,
    HostingChange,
    HostingChangedPayload,
    HostingReason,
)
from dmw.threads.domain.lifecycles import ThreadState
from dmw.threads.domain.path_view import fold_path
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
        thread = await storage.threads.find(event.thread_id)
        if thread is None:
            return
        until_entry = await self._context.log.read_path(thread, limit=event.number)
        view = fold_path(
            until_entry,
            await self._context.outlines.path_outline(until_entry),
            first_own_number=thread.first_own_number,
        )
        if view.state is not ThreadState.LIVE or view.attached_connector is None:
            return
        host = UserId.parse(view.host)
        connector_id = ConnectorId.parse(view.attached_connector)
        entry = ThreadEntryRef(thread_id=event.thread_id, entry_number=event.number)
        await storage.last_hosts.save_pc(host, connector_id, at=stored.at, entry=entry)
        route = view.settings.route
        # Whether the PC runs the route is the capability owner's answer, from its report.
        report = await storage.reports.find(connector_id)
        if (
            route is None
            or report is None
            or route_unavailability(route, report.capability_report(), view.settings.agent_setup)
            is not None
        ):
            return
        await storage.last_hosts.save(
            host,
            LastHost(
                connector_id=connector_id,
                route=route,
                permission_profile=view.settings.permission_profile,
            ),
            at=stored.at,
            entry=entry,
        )
