"""Ports for the app records of project content: what lives in MongoDB, not in Git.

Git holds the versioned content itself. These records hold what is not content: which
collections exist and to which project they belong, where each item lives, and the
state of each change set.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.model.change_sets import ChangeSetRecord
    from dmw.content.model.collections import CollectionKind, CollectionRecord
    from dmw.kernel.ids import ChangeSetId, CollectionId, ItemId, ProjectId


class CollectionRecords(Protocol):
    async def insert(self, record: CollectionRecord) -> None:
        """Store a new record; `RESOURCE_ALREADY_EXISTS` if its ID is taken."""
        ...

    async def find(self, collection_id: CollectionId) -> CollectionRecord | None: ...

    async def list_for_project(
        self, project_id: ProjectId, kind: CollectionKind
    ) -> list[CollectionRecord]:
        """The project's collections of `kind`, oldest first."""
        ...


class ItemLocations(Protocol):
    """Which collection each item lives in, so a bare `VersionRef` resolves (D-3)."""

    async def register(self, collection_id: CollectionId, item_ids: Sequence[ItemId]) -> None:
        """Record that the items live in the collection. Idempotent."""
        ...

    async def collection_of(self, item_id: ItemId) -> CollectionId | None: ...


class ChangeSetRecords(Protocol):
    async def insert(self, record: ChangeSetRecord) -> None:
        """Store a new record; `RESOURCE_ALREADY_EXISTS` if its ID is taken."""
        ...

    async def find(self, change_set_id: ChangeSetId) -> ChangeSetRecord | None: ...

    async def replace(self, record: ChangeSetRecord) -> None:
        """Store `record` if the stored one has revision `record.revision - 1`; otherwise
        raise `CONTENT_VERSION_CONFLICT` and change nothing."""
        ...


class ContentRecords(Protocol):
    """All record stores of project content, and their one-time setup."""

    @property
    def collections(self) -> CollectionRecords: ...

    @property
    def item_locations(self) -> ItemLocations: ...

    @property
    def change_sets(self) -> ChangeSetRecords: ...

    async def ensure_ready(self) -> None:
        """Prepare storage (indexes) once; cheap after the first call."""
        ...
