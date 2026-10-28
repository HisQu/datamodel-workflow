"""Whether a seed layer replaces an item the project already has, and with what: the layer's
policy decides whether (`ExistingItemPolicy`); a bindings artifact keeps the project's
library pins, which the loader writes, never the seed file (process-governance.md PG-5).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.content.public.process import BINDINGS_SCHEMA, ArtifactContent, ProjectBindings
from dmw.content.public.project import read_item_file
from dmw.seeding.process_seed import ExistingItemPolicy

if TYPE_CHECKING:
    from dmw.seeding.api_client import DmwApiClient
    from dmw.seeding.process_seed import SeedItem


def written_reference(item: SeedItem) -> str:
    return f"{item.file.item_id}@{item.blob}"


def replaces(api: DmwApiClient, policy: ExistingItemPolicy, reference: str, item: SeedItem) -> bool:
    """Whether the layer replaces the project's version `reference` of the item."""
    if policy is ExistingItemPolicy.KEEP or reference == written_reference(item):
        return False
    if item.stored_as_written:
        return True
    return (
        policy is ExistingItemPolicy.REPLACE_CHANGED
        and read_item_file(api.item_file(reference)).content != item.file.content
    )


@dataclass(frozen=True, slots=True)
class KeptPins:
    stored: ArtifactContent
    wanted: ArtifactContent
    """The seed's bindings with the library pins `stored` holds."""


def bindings_keeping_pins(api: DmwApiClient, reference: str, item: SeedItem) -> KeptPins | None:
    """For the seed's bindings artifact, the project's and the seed's with the project's
    library pins: the loader writes the pins (`ProjectPins`, `pin_libraries`), never the
    seed file, and no project drops its pin of the DMW library (ADR-0037 D2). The seed's
    roles and Workflows replace the project's, such as the fewer roles a history replay
    bound. `None` for any other item."""
    seeded = item.file.content
    if not isinstance(seeded, ArtifactContent) or seeded.schema_name != BINDINGS_SCHEMA:
        return None
    stored = read_item_file(api.item_file(reference)).content
    if not isinstance(stored, ArtifactContent):
        return None
    keep = ProjectBindings.model_validate(stored.content).libraries
    pinned = ProjectBindings.model_validate(seeded.content).model_copy(update={"libraries": keep})
    return KeptPins(
        stored=stored,
        wanted=seeded.model_copy(update={"content": pinned.model_dump(mode="json")}),
    )
