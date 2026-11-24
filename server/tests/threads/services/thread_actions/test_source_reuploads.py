"""Uploading the same files again after their import did not arrive (issue #224): the answer
says how the import stands, and an import that never ran is asked for again; "nothing new"
only once the corpus holds them (content.md D-18, local uploads).

All files, documents, identities and database records are fictional.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.git_host import ConnectionState, UpdateRequestState
from dmw.content.versioning.ports import SourceFilePath
from dmw.kernel.ids import ThreadId
from dmw.kernel.json_forms import compact_json_text
from dmw.kernel.refs import CollectionVersionRef
from tests.threads.hub_support import connected
from tests.threads.services.thread_actions.test_source_updates import world
from tests.threads.source_update_support import (
    ENTRIES_A,
    FEATURES,
    converter_workflow,
    fail_conversion,
    remove_run,
)

if TYPE_CHECKING:
    from dmw.content.public.git_host import SourceConnection, SourceUpload
    from dmw.kernel.ids import CollectionId
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

__all__ = ["world"]

FILES: Final = ((SourceFilePath("rg_json/rg1.json"), compact_json_text(ENTRIES_A).encode()),)


async def _allowed(_source: object) -> None:
    return None


def _corpus(world: World) -> CollectionId:
    return CollectionVersionRef.parse(str(world.bindings.corpus_version)).collection_id


async def _upload(world: World, workflow: str | None = None) -> SourceUpload:
    return await world.content.source_imports.upload(
        corpus_id=_corpus(world),
        files=FILES,
        workflow=workflow,
        actor=world.host,
        authorize=_allowed,
    )


async def _connection(world: World, upload: SourceUpload) -> SourceConnection:
    connection = await world.content.source_connections.connection_for(
        upload.imported.source.collection_id, _corpus(world)
    )
    assert connection is not None
    return connection


async def test_the_same_files_after_a_failed_conversion_lead_to_its_run(world: World) -> None:
    """Reproduction: the converter fails on the host's PC; the same upload again is not
    "nothing new": its import's Run, whose failed step can be run again, still stands."""
    first = await _upload(world, await converter_workflow(world))
    assert first.commit is not None
    async with connected(world, features=FEATURES) as socket:
        failed_run = await fail_conversion(world, socket)
        await world.threads.source_updates.sweep()

        again = await _upload(world)

    assert (again.commit, again.import_state) == (None, ConnectionState.UPDATE_RUNNING)
    (request,) = (await _connection(world, again)).requests
    assert (request.new_commit, request.state) == (first.commit, UpdateRequestState.STARTED)
    assert request.thread == str(failed_run), "the Run that failed, not a second one"


async def test_the_same_files_after_their_run_was_removed_are_imported_again(
    world: World,
) -> None:
    """An import whose Run is gone never ran: the same upload asks for it again, and the next
    sweep starts a new Run for it."""
    first = await _upload(world, await converter_workflow(world))
    await world.threads.source_updates.sweep()
    (started,) = (await _connection(world, first)).requests
    assert started.thread is not None
    await remove_run(world, ThreadId.parse(started.thread))
    await world.restarted().source_updates.sweep()
    withdrawn = await _connection(world, first)
    assert (withdrawn.requests, withdrawn.available) == ((), first.commit)

    again = await _upload(world)

    assert (again.commit, again.import_state) == (None, ConnectionState.UPDATE_PENDING)
    (asked,) = (await _connection(world, again)).requests
    assert (asked.new_commit, asked.state) == (first.commit, UpdateRequestState.PENDING)
    await world.threads.source_updates.sweep()
    (restarted,) = (await _connection(world, again)).requests
    assert restarted.state is UpdateRequestState.STARTED
    assert restarted.thread not in {None, started.thread}


async def test_the_same_files_once_imported_have_nothing_new_to_import(world: World) -> None:
    first = await _upload(world, await converter_workflow(world))
    assert first.commit is not None
    connection = await _connection(world, first)
    await world.content.source_connections.imported(
        connection.source_id, connection.connection_id, first.commit
    )

    again = await _upload(world)

    assert (again.commit, again.import_state) == (None, ConnectionState.UP_TO_DATE)
    assert (await _connection(world, again)).requests == (), "nothing is asked for"
