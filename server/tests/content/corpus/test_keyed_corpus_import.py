"""Spec: ADR-0026, option A. A tool turn's kept result is recorded again after a stop, so
the corpus import it proposes is keyed: repeating it resumes the change set it opened, also
when the stop came between opening the change set and committing the import, and when two
replays run at once. Fictional data only."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING
from unittest.mock import Mock

import pytest

from dmw.content.domain.change_sets import ChangeSetOrigin
from dmw.content.public.corpus import CorpusImportRecord, CorpusImportRequest, ImportMode
from dmw.content.services.change_sets import proposal_retries
from dmw.kernel.ids import ProjectId
from tests.content.corpus.test_corpus_segment_changes import ACTOR, PROVENANCE
from tests.content.fictional_corpora import REGISTER_RECORDS, REGISTER_SEGMENTATION

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from dmw.content import ContentModule
    from dmw.content.public.services import CorpusChangeSetView
    from tests.content.in_memory_records import InMemoryContentRecords

pytestmark = pytest.mark.asyncio

_KEY = "tool-turn:fictional-turn:documents"


async def keyed_corpus_import(
    content_module: ContentModule,
) -> Callable[[], Awaitable[CorpusChangeSetView | None]]:
    """The same keyed import into a new corpus that holds documents, each call."""
    corpus = await content_module.corpora.create_corpus(
        project_id=ProjectId.generate(),
        name="Invented register",
        segmentation=REGISTER_SEGMENTATION,
        actor=ACTOR,
    )
    corpus_id = corpus.record.collection_id
    await content_module.corpora.import_documents(
        corpus_id=corpus_id,
        request=CorpusImportRequest(
            records=REGISTER_RECORDS, mode=ImportMode.REPLACE_ALL, segmentation=None
        ),
        expected_version=None,
        actor=ACTOR,
    )

    async def propose() -> CorpusChangeSetView | None:
        return await content_module.corpus_change_sets.propose_import(
            corpus_id=corpus_id,
            request=CorpusImportRequest(
                records=(*REGISTER_RECORDS, CorpusImportRecord(key="new", text="Invented.")),
                mode=ImportMode.REPLACE_ALL,
                segmentation=None,
            ),
            title="Invented import",
            actor=ACTOR,
            origin=ChangeSetOrigin(()),
            provenance=PROVENANCE,
            client_key=_KEY,
        )

    return propose


async def test_a_repeated_keyed_import_resumes_its_change_set(
    content_module: ContentModule,
    content_records: InMemoryContentRecords,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    propose = await keyed_corpus_import(content_module)
    with monkeypatch.context() as patch:
        # The process stops after opening the change set, before the import's commit.
        patch.setattr(proposal_retries, "commit_on_branch", Mock(side_effect=OSError("stop")))
        with pytest.raises(OSError, match="stop"):
            await propose()

    resumed, again = await asyncio.gather(propose(), propose())  # two replays at once

    assert resumed is not None
    assert again is not None
    assert again.record.change_set_id == resumed.record.change_set_id
    assert resumed.head != resumed.record.base_commit, "the import is committed"
    corpus_id = resumed.record.collection_id
    opened = await content_records.change_sets.list_for_collection(corpus_id, None, 10)
    assert [record.change_set_id for record in opened] == [resumed.record.change_set_id]
