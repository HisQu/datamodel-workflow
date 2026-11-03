"""A targeted seed (`seed.json` `replaces`): only the items of its folders it names, each by
the exact version the project must hold before it, or `null` for an item it adds. It moves a
few items of a larger seed, such as a project's pinned ontology modules, on a server whose
other items it must not touch; the load checks the versions before it writes anything."""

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
    from dmw.seeding.process_seed import ProcessSeed, SeedLayer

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
    return replace(layer, items=items)


def require_replaced_versions(api: DmwApiClient, project_id: str, seed: ProcessSeed) -> None:
    """For a targeted seed, `SeedingFailedError` naming every item the project holds at a
    version other than the one the seed replaces (`null`: none) or the seed's own (a load run
    again), read through the API before the load writes anything. Nothing for other seeds."""
    if seed.replaces is None:
        return
    items = {str(item.file.item_id): item for item in seed.items}
    others = []
    for item_id, version in sorted(seed.replaces.items()):
        reference = api.item_reference(project_id, item_id)
        replaced = None if version is None else f"{item_id}@{version}"
        if reference not in {replaced, f"{item_id}@{items[item_id].blob}"}:
            others.append(f"{items[item_id].path.name} is at {reference or 'no version'}")
    if others:
        message = "The project holds other versions than this seed replaces; nothing was loaded: "
        raise SeedingFailedError(message + "; ".join(others) + ".")
