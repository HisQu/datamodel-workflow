"""Spec (F158 part 2c; content's `stored_item_bytes`, the orchestrator as module B's owner,
3 Nov): for an item file, `stored_item_bytes` gives the bytes the server stores when the file
is written through its edits: the same blob, for RDF items and examples in canonical form as
for definitions stored as written. Checked on the server's own path: every item a seed load
writes is stored at the Git blob of `stored_item_bytes` of its file.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.public.process import BINDINGS_SCHEMA, ArtifactContent
from dmw.content.public.project import stored_item_bytes
from dmw.kernel.refs import VersionRef
from dmw.seeding import DmwApiClient, read_process_seed, seed_processes
from dmw.seeding.process_seed import git_blob_id
from tests.seed.seed_files import SEED_DIRECTORY
from tests.seeding.in_process import CURATOR_EMAIL, PASSWORD, TestClientTransport

if TYPE_CHECKING:
    from fastapi.testclient import TestClient


@pytest.mark.mongo_integration
def test_each_seeded_item_is_stored_as_stored_item_bytes_gives_it(client: TestClient) -> None:
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    seed = read_process_seed(SEED_DIRECTORY)
    loaded = seed_processes(api, seed, project_name="Fictional stored bytes", user=user)
    # The bindings are stored with the project's library pins, which the loader writes.
    written = [
        item
        for item in seed.items
        if not (
            isinstance(item.file.content, ArtifactContent)
            and item.file.content.schema_name == BINDINGS_SCHEMA
        )
    ]
    assert any(not item.stored_as_written for item in written), "canonical kinds are covered"

    mismatched = {}
    for item in written:
        reference = api.item_reference(loaded.project_id, str(item.file.item_id))
        assert reference is not None, item.path
        stored = str(VersionRef.parse(reference).version)
        if stored != git_blob_id(stored_item_bytes(item.content)):
            mismatched[item.path.name] = stored

    assert mismatched == {}
