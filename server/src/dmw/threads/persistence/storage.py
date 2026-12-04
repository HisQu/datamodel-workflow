"""The collections of module C, and creating their indexes once."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, final

from dmw.threads.persistence.entries import EntryRepository
from dmw.threads.persistence.html_pages import HtmlPageRepository
from dmw.threads.persistence.imports import ImportRepository
from dmw.threads.persistence.last_hosts import LastHostRepository
from dmw.threads.persistence.maintained_rebuilds import MaintainedRebuildRepository
from dmw.threads.persistence.placements import PinOrderRepository, PlacementRepository
from dmw.threads.persistence.sessions_offers import (
    AgentSessionRepository,
    ConnectorReportRepository,
    HostOfferRepository,
)
from dmw.threads.persistence.threads import ThreadRepository
from dmw.threads.persistence.turns import TurnRepository

if TYPE_CHECKING:
    from dmw.kernel.persistence.ports import DatabaseConnection
    from dmw.threads.screening import SecretScreening


@final
class ThreadsStorage:
    __slots__ = (
        "_presentations_due",
        "_ready",
        "_ready_lock",
        "entries",
        "html_pages",
        "imports",
        "last_hosts",
        "maintained_rebuilds",
        "offers",
        "pin_orders",
        "placements",
        "reports",
        "sessions",
        "threads",
        "turns",
    )

    def __init__(self, connection: DatabaseConnection, screening: SecretScreening) -> None:
        self.entries = EntryRepository(connection, screening)
        self.threads = ThreadRepository(connection)
        self.turns = TurnRepository(connection)
        self.sessions = AgentSessionRepository(connection)
        self.offers = HostOfferRepository(connection)
        self.reports = ConnectorReportRepository(connection)
        self.imports = ImportRepository(connection)
        self.html_pages = HtmlPageRepository(connection)
        self.placements = PlacementRepository(connection)
        self.pin_orders = PinOrderRepository(connection)
        self.last_hosts = LastHostRepository(connection)
        self.maintained_rebuilds = MaintainedRebuildRepository(connection)
        # Retired with the automatic re-render (PC-2): records left from before are cleared.
        self._presentations_due = connection.document_collection("threads_presentations_due")
        self._ready = False
        self._ready_lock = asyncio.Lock()

    async def ensure_ready(self) -> None:
        """Create the indexes on first use; a no-op afterwards."""
        async with self._ready_lock:
            if self._ready:
                return
            await self.entries.ensure_indexes()
            await self.threads.ensure_indexes()
            await self.turns.ensure_indexes()
            await self.sessions.ensure_indexes()
            await self.offers.ensure_indexes()
            await self.reports.ensure_indexes()
            await self.imports.ensure_indexes()
            await self.html_pages.ensure_indexes()
            await self.placements.ensure_indexes()
            await self.pin_orders.ensure_indexes()
            await self.last_hosts.ensure_indexes()
            await self.maintained_rebuilds.ensure_indexes()
            await self._presentations_due.delete_many({})
            self._ready = True
