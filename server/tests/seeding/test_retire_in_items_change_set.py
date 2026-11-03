"""Spec (the orchestrator, 3 Nov 21:34, on the Workflows lead's witness): a load retires the
items its seed no longer ships in the same change set as its `items/` layer, so the layer's
checks see the head the load leaves. A retired top-level Workflow that still pins the earlier
version of a part `items/` changes would otherwise stay in the head those checks read, with no
step facts for that version, and the DMW library's own process shapes refuse the layer (PS-2:
"exports nothing and none of its steps proposes anything"), as the library's install did on
wt/library-sweep 789578785. On the library seed, whose shapes run those checks, loaded into a
fictional project.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.project import read_item_file
from dmw.seeding import DmwApiClient, read_process_seed, seed_processes
from dmw.seeding.process_seed import RetiredItem, SeedItem
from tests.seed.seed_files import item_file_codec
from tests.seeding.in_process import CURATOR_EMAIL, PASSWORD, TestClientTransport

if TYPE_CHECKING:
    from fastapi.testclient import TestClient

LIBRARY: Final = Path(__file__).resolve().parents[2] / "seed" / "library"
ROOT: Final = "improve-this-process.json"
"""A top-level Workflow nothing names, and the only one that pins `PART`."""
PART: Final = "propose-the-process-change.json"
PROJECT: Final = "Fictional library retirement"


def _changed(item: SeedItem) -> SeedItem:
    step = item.file.content
    definition = step.definition.model_copy(  # type: ignore[union-attr]
        update={"description": "Propose the change, in a fictional next version."}
    )
    content = item_file_codec().serialise(
        item.file.item_id, step.model_copy(update={"definition": definition})
    )
    return replace(item, file=read_item_file(content), content=content)


@pytest.mark.mongo_integration
def test_a_load_retires_a_root_in_the_change_set_that_changes_its_part(
    client: TestClient,
) -> None:
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    seed = read_process_seed(LIBRARY)
    first = seed_processes(api, seed, project_name=PROJECT, user=user)
    [root] = [item for item in seed.items if item.path.name == ROOT]
    [part] = [item for item in seed.items if item.path.name == PART]
    next_part = _changed(part)
    [layer] = seed.layers
    next_release = replace(
        seed,
        layers=(
            replace(
                layer,
                items=tuple(
                    next_part if item is part else item for item in layer.items if item is not root
                ),
            ),
        ),
        retired=(*seed.retired, RetiredItem(kind=root.kind, item_id=str(root.file.item_id))),
    )

    report = seed_processes(api, next_release, project_name=PROJECT, user=user)

    assert api.item_reference(first.project_id, str(root.file.item_id)) is None
    stored = api.item_reference(first.project_id, str(part.file.item_id))
    assert stored == f"{part.file.item_id}@{next_part.blob}"
    [items] = [layer for layer in report.layers if layer.name == "items"]
    assert len(items.merged_change_set_ids) == 1, "one change set: the part and the retirement"
