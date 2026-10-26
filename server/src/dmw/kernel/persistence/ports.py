"""Interfaces of the persistence port."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from dmw.kernel.persistence.documents import Document, DocumentCollection


class DatabaseConnection(Protocol):
    """An open connection to the app-record database.

    It is opened once at startup and closed once at shutdown by its adapter's lifecycle
    function. Opening does no I/O, so the server starts even while the database is down;
    `verify_reachable` tells whether it is reachable now.
    """

    async def verify_reachable(self) -> None:
        """Return if the database answers; otherwise raise a `DmwError` with code
        `DEPENDENCY_UNAVAILABLE`, caused by the driver's error."""
        ...

    def document_collection(self, name: str) -> DocumentCollection:
        """The collection `name`. No I/O; the collection is created on first write."""
        ...

    def stored_size(self, document: Document) -> int:
        """The bytes `document` takes as the database stores it, so a module can keep a
        record within a limit it sets. No I/O."""
        ...
