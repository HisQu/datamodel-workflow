"""A targeted seed (`seed.json` `replaces`): only the items of its folders it names, each by
the version it replaces, or `null` for an item it adds. It moves a few items of a larger seed,
such as a project's pinned ontology modules, on a server whose other items it must not touch.
Before it writes anything, the load checks that the project holds each at a version the seed
wrote or replaces (`shipped_versions.SeedVersions`, the one rule every load follows)."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Annotated

from pydantic import StringConstraints

from dmw.kernel.reference_texts import ItemIdText
from dmw.seeding.failures import SeedingFailedError

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

    from dmw.seeding.api_client import DmwApiClient
    from dmw.seeding.process_seed import ProcessSeed, SeedItem, SeedLayer
    from dmw.seeding.shipped_versions import SeedVersions

ItemBlob = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{40}$")]
"""The Git blob ID of an item's stored file: the version an item reference names."""
ReplacedVersions = dict[ItemIdText, ItemBlob | None]


def only_replaced(layer: SeedLayer, replaces: Mapping[str, str | None], seed: Path) -> SeedLayer:
    """The layer with only the items `replaces` names; `SeedingFailedError` if it names one
    the seed's folders lack."""
    items = tuple(item for item in layer.items if str(item.file.item_id) in replaces)
    missing = sorted(set(replaces) - {str(item.file.item_id) for item in items})
    if missing:
        message = f"The seed {seed} replaces items its folders lack: {', '.join(missing)}."
        raise SeedingFailedError(message)
    return replace(layer, items=items, replaces=replaces)


def require_replaced_versions(
    api: DmwApiClient, project_id: str, seed: ProcessSeed, own: SeedVersions
) -> None:
    """For a targeted seed, `SeedingFailedError` naming every item the project holds at a
    version that is not the seed's (`own`, which counts the versions it replaces), or at any
    version where it adds the item (`null`: none), read through the API before the load writes
    anything. A load run again finds the seed's own versions. Nothing for other seeds."""
    others = [
        other
        for layer in seed.layers
        if layer.replaces is not None
        for item in layer.items
        if (
            other := _other_version(
                api, layer, item, api.item_reference(project_id, _id(item)), own
            )
        )
    ]
    _refuse(others)


def require_replaced_version(
    api: DmwApiClient, layer: SeedLayer, item: SeedItem, reference: str | None, own: SeedVersions
) -> None:
    """The same, for the version `reference` the load's edit of `item` will be based on: an
    edit made after the first check is refused, never replaced."""
    _refuse([other] if (other := _other_version(api, layer, item, reference, own)) else [])


def _other_version(
    api: DmwApiClient,
    layer: SeedLayer,
    item: SeedItem,
    reference: str | None,
    own: SeedVersions,
) -> str | None:
    if layer.replaces is None:
        return None
    version = layer.replaces[_id(item)]
    if reference is None:  # only an item the seed adds may be missing
        return None if version is None else f"{item.path.name} is at no version"
    if version is not None and reference == f"{_id(item)}@{version}":
        return None
    return None if own.wrote(api, reference) else f"{item.path.name} is at {reference}"


def _id(item: SeedItem) -> str:
    return str(item.file.item_id)


def _refuse(others: list[str]) -> None:
    if others:
        message = "The project holds other versions than this seed replaces; nothing was loaded: "
        raise SeedingFailedError(message + "; ".join(others) + ".")
