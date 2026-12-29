"""Spec: threads.md, As built: fork continuation and reruns, RF-04 (Sol review, 26 Oct). A
fork at an earlier entry inherits the bindings at that entry, not the Thread's latest; the
fork point read shows the web app exactly those, and a fork that names the corpus version
shown gets it. Also for an entry inherited from a corpus fork. Through the real services
over a disposable MongoDB; fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.public.corpus import CorpusImportRequest, ImportMode
from dmw.kernel.refs import CollectionVersionRef
from dmw.threads.domain.entries import ThreadStartedPayload
from tests.content.fictional_corpora import REGISTER_RECORDS
from tests.threads.services.thread_actions.test_fork_onto_new_versions import _completed

if TYPE_CHECKING:
    from dmw.threads import LoadedThread
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


@pytest.fixture
def world(processes_world: World) -> World:
    return processes_world


async def _newer_corpus(world: World, parent: LoadedThread) -> CollectionVersionRef:
    corpus = CollectionVersionRef.parse(str(parent.view.bindings.corpus_version))
    changed = REGISTER_RECORDS[0].model_copy(update={"text": "Ada Erfunden, a fictional nun."})
    imported = await world.content.corpora.import_documents(
        corpus_id=corpus.collection_id,
        request=CorpusImportRequest(records=(changed,), mode=ImportMode.UPSERT, segmentation=None),
        expected_version=None,
        actor=world.host,
    )
    return imported.version


async def test_a_fork_at_an_earlier_entry_inherits_the_bindings_there(world: World) -> None:
    """The review's reproduction: the dialog showed the latest corpus version and left it
    out of the request, so the fork silently bound the older one."""
    parent, *_ = await _completed(world)
    older = parent.view.bindings
    earlier = parent.view.last_number
    newer = await _newer_corpus(world, parent)
    moved = await world.content.corpora.open_document_in_version(newer, world.document.item_id)
    await world.threads.hosting.change_settings(
        parent.thread.thread_id,
        expected_last_entry=earlier,
        settings=parent.view.settings,
        bindings=older.model_copy(
            update={"corpus_version": str(newer), "subject": str(moved.reference)}
        ),
        actor=world.host,
    )

    point = await world.threads.starts.fork_point(parent.thread.thread_id, earlier)
    assert point.view.bindings == older, "the dialog's defaults are the bindings at the entry"

    inherited = await world.threads.starts.fork(
        parent.thread.thread_id,
        project_id=world.project_id,
        at_entry=earlier,
        title="As at this entry",
        bindings=None,
        workflow=None,
        continue_with_step=None,
        actor=world.host,
        client_key="inherited",
    )
    assert inherited.view.bindings.corpus_version == older.corpus_version
    chosen = await world.threads.starts.fork(
        parent.thread.thread_id,
        project_id=world.project_id,
        at_entry=earlier,
        title="On the version shown",
        bindings=None,
        workflow=None,
        continue_with_step=None,
        actor=world.host,
        client_key="chosen",
        corpus_version=newer,
    )
    assert chosen.view.bindings.corpus_version == str(newer)
    assert chosen.view.bindings.subject == str(moved.reference)


async def test_an_entry_before_a_corpus_fork_has_the_older_corpus(world: World) -> None:
    parent, *_ = await _completed(world)
    newer = await _newer_corpus(world, parent)
    fork = await world.threads.starts.fork(
        parent.thread.thread_id,
        project_id=world.project_id,
        at_entry=parent.view.last_number,
        title="On the newer corpus",
        bindings=None,
        workflow=None,
        continue_with_step=None,
        actor=world.host,
        client_key="corpus-fork",
        corpus_version=newer,
    )
    assert fork.view.bindings.corpus_version == str(newer)

    inherited = await world.threads.starts.fork_point(fork.thread.thread_id, 1)

    started = parent.path[0].payload
    assert isinstance(started, ThreadStartedPayload)
    assert inherited.view.bindings == started.bindings
