"""Seed adapters must return identities the managed corpus can persist."""

import pytest

from src.datamodel_workflow.projects.corpus_sources import SourceRecord, load_current_documents


@pytest.mark.asyncio
async def test_source_adapter_rejects_unpersistable_revision():
    class Source:
        async def read_current_many(self, document_ids):
            return {"entry": SourceRecord("entry", "r" * 201, ("text",))}

    with pytest.raises(ValueError, match="invalid source record"):
        await load_current_documents(
            Source(), ["entry"], project_id="project", corpus_id="corpus",
            max_characters=100,
        )


@pytest.mark.asyncio
async def test_source_selection_rejects_unpersistable_id_before_adapter_read():
    class Source:
        async def read_current_many(self, document_ids):
            pytest.fail("invalid selection must not reach the source adapter")

    with pytest.raises(ValueError, match="distinct source documents"):
        await load_current_documents(
            Source(), ["entry" * 41], project_id="project", corpus_id="corpus",
            max_characters=100,
        )
