"""Spec (Sol r1 S1 on bf7a17749; the orchestrator's acceptance condition, 3 Nov 22:24): a load
that stopped after proposing its `items/` change set, with the seed's retirements in it, is
finished by the next load: it merges that change set and proposes no removal again, of an item
the merge already removed. Fictional data on the processes seed.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest

from dmw.seeding import DmwApiClient, read_process_seed, seed_processes
from dmw.seeding.failures import SeedingFailedError
from dmw.seeding.loader_change_sets import change_set_title, merge_loader_change_set
from dmw.seeding.process_seed import RetiredItem
from tests.seed.seed_files import SEED_DIRECTORY
from tests.seeding.in_process import CURATOR_EMAIL, PASSWORD, TestClientTransport
from tests.support import at

if TYPE_CHECKING:
    from fastapi.testclient import TestClient

    from dmw.seeding.api_client import DmwApiClient as Api

PROJECT = "Fictional resumed retirement"
RETIRED = "build-annotation-guideline.json"


@pytest.mark.mongo_integration
def test_a_load_resumed_after_its_proposal_removes_a_retired_item_once(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    seed = read_process_seed(SEED_DIRECTORY)
    first = seed_processes(api, seed, project_name=PROJECT, user=user)
    [retired] = [item for item in seed.items if item.path.name == RETIRED]
    [layer] = seed.layers
    next_release = replace(
        seed,
        layers=(replace(layer, items=tuple(i for i in layer.items if i is not retired)),),
        retired=(RetiredItem(kind=retired.kind, item_id=str(retired.file.item_id)),),
        # The release before this one, as a checkout's Git history gives it: a load removes
        # only a retired item whose version the seed wrote (F158 part 2c).
        shipped=tuple(item.content for item in seed.items),
    )
    layer_title = change_set_title(seed.name, "items")

    def stops_at_the_layer(loader: Api, change_set_id: str, reason: str) -> str:
        """The load stops once the items/ change set is proposed, before its merge."""
        read = loader.json("GET", f"/content/change-sets/{change_set_id}")
        if at(read, "change_set", "title") == layer_title:
            message = "The load stopped before its merge."
            raise SeedingFailedError(message)
        return merge_loader_change_set(loader, change_set_id, reason)

    with monkeypatch.context() as patched:
        patched.setattr("dmw.seeding.process_seeding.merge_loader_change_set", stops_at_the_layer)
        with pytest.raises(SeedingFailedError, match="stopped"):
            seed_processes(api, next_release, project_name=PROJECT, user=user)
    assert api.item_reference(first.project_id, str(retired.file.item_id)) is not None

    report = seed_processes(api, next_release, project_name=PROJECT, user=user)

    assert api.item_reference(first.project_id, str(retired.file.item_id)) is None
    [items] = [layer for layer in report.layers if layer.name == "items"]
    assert len(items.merged_change_set_ids) == 1, "the stopped load's proposal, merged"
    assert items.items_retired == 0, "nothing left to remove"
