"""Items a seed retired (`seed.json` `retired`): a library's next version no longer has them, its
earlier versions keep them. A load removes those the project still holds, in its first layer's
change set, and keeps one a person changed on the server since (F158 part 2c)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.seeding.api_client import DmwApiClient
    from dmw.seeding.process_seed import ProcessSeed
    from dmw.seeding.shipped_versions import SeedVersions


def retired_item_removals(
    api: DmwApiClient, project_id: str, seed: ProcessSeed, own: SeedVersions | None
) -> tuple[list[JsonValue], set[str], list[str]]:
    """The removals of the items the seed retired that the project still holds, their kinds,
    and those kept: a library's next version no longer has them; its earlier versions keep
    them. The loader's user must curate those kinds, which `items/` may no longer hold. With
    `own`, one a person changed on the server since is kept, never removed (F158 2c)."""
    edits: list[JsonValue] = []
    removed_kinds: set[str] = set()
    kept: list[str] = []
    for retired in seed.retired:
        reference = api.item_reference(project_id, retired.item_id)
        if reference is not None and own is not None and not own.wrote(api, reference):
            kept.append(f"{retired.kind.value} {retired.item_id}")
        elif reference is not None:
            edits.append(
                {
                    "operation": "remove",
                    "kind": retired.kind.value,
                    "item_id": retired.item_id,
                    "based_on": str(VersionRef.parse(reference).version),
                }
            )
            removed_kinds.add(retired.kind.value)
    return edits, removed_kinds, kept
