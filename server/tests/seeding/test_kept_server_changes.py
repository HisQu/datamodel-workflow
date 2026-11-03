"""Spec (F158 part 2c, the orchestrator, 3 Nov): a project load replaces an item whose content
differs from the seed's only when the project holds a version the seed itself shipped. An item
a person changed on the server since is kept as they left it, and the load names it; it is
never overwritten (D-7 loads into a live project with a history, `REPLACE_CHANGED`).
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest

from dmw.content.public.process import ArtifactContent
from dmw.content.public.project import read_item_file
from dmw.seeding import DmwApiClient, ExistingItemPolicy, read_process_seed, seed_processes
from dmw.seeding.loader_change_sets import merge_loader_change_set
from dmw.seeding.process_seed import SeedItem, SeedLayer
from tests.seed.seed_files import SEED_DIRECTORY
from tests.seeding.in_process import CURATOR_EMAIL, PASSWORD, TestClientTransport

if TYPE_CHECKING:
    from fastapi.testclient import TestClient

PROJECT = "Fictional kept edits"
NEXT_TERM = "urn:example:fictional-next-term"
LABEL = "http://www.w3.org/2000/01/rdf-schema#label"


def _changed(item: SeedItem, line: str) -> SeedItem:
    content = item.content + f"\n{line}\n".encode()
    return replace(item, file=read_item_file(content), content=content)


@pytest.mark.mongo_integration
def test_a_load_keeps_an_item_changed_on_the_server_and_replaces_an_untouched_one(
    client: TestClient,
) -> None:
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    seed = read_process_seed(SEED_DIRECTORY)
    first = seed_processes(api, seed, project_name=PROJECT, user=user)
    edited, untouched = [
        item
        for item in seed.items
        if isinstance(item.file.content, ArtifactContent) and item.path.suffix == ".md"
    ][:2]
    [canonical] = [item for item in seed.items if item.path.name == "petitions-core.ttl"]
    assert not canonical.stored_as_written, "the server stores its graph in canonical form"
    by_person = _changed(edited, "A curator's note, written on the server.")
    reference = api.item_reference(first.project_id, str(edited.file.item_id))
    assert reference is not None
    proposed = api.propose_change_set(
        first.project_id,
        "A curator's own edit",
        [
            {
                "operation": "replace",
                "item_id": str(edited.file.item_id),
                "content": by_person.file.content.model_dump(mode="json"),
                "based_on": reference.split("@", 1)[1],
            }
        ],
    )
    merge_loader_change_set(api, proposed.change_set.change_set_id, "The curator's edit.")
    next_release = (
        _changed(edited, "The seed's next version."),
        _changed(untouched, "The seed's next version."),
        _changed(canonical, f'<{NEXT_TERM}> <{LABEL}> "The seed\'s next version." .'),
    )
    later = replace(
        seed,
        layers=(SeedLayer("items", next_release, ExistingItemPolicy.REPLACE_CHANGED),),
        shipped=frozenset(item.blob for item in seed.items),
    )

    report = seed_processes(api, later, project_name=PROJECT, user=user)

    def stored(item: SeedItem) -> bytes:
        found = api.item_reference(first.project_id, str(item.file.item_id))
        assert found is not None
        return api.item_file(found)

    assert b"A curator's note, written on the server." in stored(edited)
    assert b"The seed's next version." not in stored(edited)
    assert b"The seed's next version." in stored(untouched)
    assert NEXT_TERM.encode() in stored(canonical), "the seed's own canonical version is replaced"
    [layer] = [layer for layer in report.layers if layer.name == "items"]
    assert layer.items_replaced == 2
    assert [str(edited.file.item_id) in kept for kept in layer.items_kept_changed] == [True]
