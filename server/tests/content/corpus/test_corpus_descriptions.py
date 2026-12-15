"""What a corpus version holds, in counts and kinds only (mcp-endpoint.md, `describe_corpus`):
how many documents, how many segments of each type, and which metadata keys they carry, so an
agent building a process schema knows what the schema will work on without reading a text.
Fictional register entries."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.public.corpus import CorpusImportRequest, ImportMode, describe_corpus_version
from dmw.kernel.ids import ProjectId, UserId
from tests.content.fictional_corpora import REGISTER_RECORDS, REGISTER_SEGMENTATION

if TYPE_CHECKING:
    from dmw.content import ContentModule

ACTOR = UserId.generate()


@pytest.mark.asyncio
async def test_a_corpus_version_is_described_by_its_counts_and_kinds(
    content_module: ContentModule,
) -> None:
    corpus = await content_module.corpora.create_corpus(
        project_id=ProjectId.generate(),
        name="Fictional register",
        segmentation=REGISTER_SEGMENTATION,
        actor=ACTOR,
    )
    imported = await content_module.corpora.import_documents(
        corpus_id=corpus.record.collection_id,
        request=CorpusImportRequest(
            records=REGISTER_RECORDS[:2], mode=ImportMode.REPLACE_ALL, segmentation=None
        ),
        expected_version=None,
        actor=ACTOR,
    )

    described = await describe_corpus_version(content_module.corpora, imported.version)

    assert described.version == imported.version
    assert (described.documents, described.described_documents) == (2, 2)
    assert dict(described.segment_types) == {"entry": 2, "head": 2, "subentry": 3}
    assert described.metadata_keys == ("volume",)
