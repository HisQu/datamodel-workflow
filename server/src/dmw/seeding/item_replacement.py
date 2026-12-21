"""Whether a seed layer replaces an item the project already has, and with what: the layer's
policy decides whether (`ExistingItemPolicy`); a bindings artifact keeps the project's
library pins, which the loader writes, never the seed file (process-governance.md PG-5), and
an upstream-modules artifact keeps its recorded draft hashes (`draft_pins.py`).
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache
from typing import TYPE_CHECKING

from dmw.content.public.process import BINDINGS_SCHEMA, ArtifactContent, ProjectBindings
from dmw.content.public.project import (
    FewShotExampleContent,
    OntologyModuleContent,
    OxigraphRdfSyntax,
    RdfItemCodec,
    RdfItemLimits,
    ShapesContent,
    read_item_file,
)
from dmw.content.public.reviews import UPSTREAM_MODULES_SCHEMA, UpstreamModules
from dmw.kernel.config import load_settings
from dmw.seeding.failures import SeedingFailedError
from dmw.seeding.loader_change_sets import made_by_loader
from dmw.seeding.process_seed import ExistingItemPolicy

if TYPE_CHECKING:
    from collections.abc import Callable

    from dmw.seeding.api_client import DmwApiClient
    from dmw.seeding.process_seed import ProcessSeed, SeedItem

_CONTENT_REPLACING_POLICIES = frozenset(
    {ExistingItemPolicy.REPLACE_CHANGED, ExistingItemPolicy.REPLACE_SEEDED}
)


def written_reference(item: SeedItem) -> str:
    return f"{item.file.item_id}@{item.blob}"


@dataclass(frozen=True, slots=True)
class KeptArtifact:
    stored: ArtifactContent
    wanted: ArtifactContent
    """The seed's artifact keeping the load-time fields `stored` holds."""


@dataclass(frozen=True, slots=True)
class ItemReplacement:
    content: ArtifactContent | None
    """Replacement content when load-time fields were kept from the project; `None` to write
    the seed item's own content."""
    stored_as_written: bool
    """Whether the written bytes must land verbatim as the seed file's blob."""


def replacement_for(
    api: DmwApiClient, policy: ExistingItemPolicy, reference: str, item: SeedItem
) -> ItemReplacement | None:
    """How the layer replaces the project's version `reference` of `item`, or `None` when
    the project already holds the item as this layer wants it (or the policy keeps it)."""
    if policy is ExistingItemPolicy.KEEP or reference == written_reference(item):
        return None
    if item.stored_as_written and not _has_kept_fields(item):
        return ItemReplacement(content=None, stored_as_written=True)
    stored_bytes = api.item_file(reference)
    kept = _kept_artifact(stored_bytes, item)
    if kept is not None:
        return (
            None
            if kept.wanted == kept.stored
            else ItemReplacement(content=kept.wanted, stored_as_written=False)
        )
    if policy not in _CONTENT_REPLACING_POLICIES or _same_canonical_content(stored_bytes, item):
        return None
    return ItemReplacement(content=None, stored_as_written=False)


def _has_kept_fields(item: SeedItem) -> bool:
    seeded = item.file.content
    return isinstance(seeded, ArtifactContent) and seeded.schema_name in {
        BINDINGS_SCHEMA,
        UPSTREAM_MODULES_SCHEMA,
    }


def _kept_artifact(stored_bytes: bytes, item: SeedItem) -> KeptArtifact | None:
    seeded = item.file.content
    if not isinstance(seeded, ArtifactContent):
        return None
    if seeded.schema_name == BINDINGS_SCHEMA:
        return _bindings_keeping_pins(stored_bytes, seeded)
    if seeded.schema_name == UPSTREAM_MODULES_SCHEMA:
        return _upstream_pins_keeping_hashes(stored_bytes, seeded)
    return None


def _bindings_keeping_pins(stored_bytes: bytes, seeded: ArtifactContent) -> KeptArtifact | None:
    stored = read_item_file(stored_bytes).content
    if not isinstance(stored, ArtifactContent):
        return None
    stored_bindings = ProjectBindings.model_validate(stored.content)
    pinned = ProjectBindings.model_validate(seeded.content).model_copy(
        update={"libraries": stored_bindings.libraries}
    )
    return KeptArtifact(
        stored=stored.model_copy(update={"content": stored_bindings.model_dump(mode="json")}),
        wanted=seeded.model_copy(update={"content": pinned.model_dump(mode="json")}),
    )


def _upstream_pins_keeping_hashes(
    stored_bytes: bytes, seeded: ArtifactContent
) -> KeptArtifact | None:
    """Keep each draft's recorded `item_sha256` where the seed's pin leaves it unset;
    `draft_pins.py` updates those hashes after the layer's drafts land."""
    stored = read_item_file(stored_bytes).content
    if not isinstance(stored, ArtifactContent):
        return None
    stored_pins = UpstreamModules.model_validate(stored.content)
    seeded_pins = UpstreamModules.model_validate(seeded.content)
    hashes = {
        pin.module: pin.item_sha256 for pin in stored_pins.modules if pin.item_sha256 is not None
    }
    modules = tuple(
        pin.model_copy(update={"item_sha256": hashes[pin.module]})
        if pin.item_sha256 is None and pin.module in hashes
        else pin
        for pin in seeded_pins.modules
    )
    kept = seeded_pins.model_copy(update={"modules": modules})
    return KeptArtifact(
        stored=stored.model_copy(
            update={"content": stored_pins.model_dump(mode="json", exclude_none=True)}
        ),
        wanted=seeded.model_copy(
            update={"content": kept.model_dump(mode="json", exclude_none=True)}
        ),
    )


def _same_canonical_content(stored_bytes: bytes, item: SeedItem) -> bool:
    seeded = item.file.content
    if isinstance(seeded, OntologyModuleContent | ShapesContent):
        return _rdf_codec().serialise(item.file.item_id, seeded).content == stored_bytes
    stored = read_item_file(stored_bytes).content
    if isinstance(seeded, FewShotExampleContent):
        canonical = seeded.model_copy(
            update={"output_turtle": _rdf_codec().canonical_turtle(seeded.output_turtle)}
        )
        return stored == canonical
    return stored == seeded


@cache
def _rdf_codec() -> RdfItemCodec:
    settings = load_settings(local_configuration_file=None).content
    return RdfItemCodec(
        syntax=OxigraphRdfSyntax(),
        limits=RdfItemLimits(
            maximum_item_bytes=settings.maximum_item_bytes,
            maximum_item_triples=settings.maximum_item_triples,
        ),
    )


def require_seeded_versions(api: DmwApiClient, project_id: str, seed: ProcessSeed) -> None:
    """For a `--replace-seeded` load, `SeedingFailedError` naming every differing item whose
    current version was not made by a seed load, checked before any write."""
    checked = [
        layer for layer in seed.layers if layer.existing_items is ExistingItemPolicy.REPLACE_SEEDED
    ]
    if not checked:
        return
    by_loader = made_by_loader(api, project_id)
    edited = [
        f"{item.path.name} is at {reference}"
        for layer in checked
        for item in layer.items
        if (reference := api.item_reference(project_id, str(item.file.item_id))) is not None
        and replacement_for(api, layer.existing_items, reference, item) is not None
        and not by_loader(str(item.file.item_id), reference)
    ]
    _refuse_edited(edited)


def require_seeded_version(
    item: SeedItem, reference: str, by_loader: Callable[[str, str], bool] | None
) -> None:
    """The same, when planning a replace edit for `item`: a human edit merged after the
    pre-write check is refused, never replaced."""
    if by_loader is not None and not by_loader(str(item.file.item_id), reference):
        _refuse_edited([f"{item.path.name} is at {reference}"])


def _refuse_edited(edited: list[str]) -> None:
    if edited:
        message = (
            "The project holds items edited outside a seed load; nothing was loaded: "
            + "; ".join(edited)
            + "."
        )
        raise SeedingFailedError(message)
