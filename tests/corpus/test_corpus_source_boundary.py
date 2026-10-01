"""Seed adapters must return identities the managed corpus can persist."""

import pytest
from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest

from datamodel_workflow.projects.config import ProjectConfig
from datamodel_workflow.corpus.sources import SourceRecord, load_current_documents
from datamodel_workflow.runtime.corpus.sources import normalize_source_document_id


def test_only_installed_rg_adapter_normalizes_short_regest_ids():
    assert normalize_source_document_id(ProjectConfig(), " 1/82 ") == "10100082"
    assert (
        normalize_source_document_id(ProjectConfig(), "external/a_b") == "external/a_b"
    )
    assert (
        normalize_source_document_id(ProjectConfig(), " external/a_b ")
        == " external/a_b "
    )
    external = ProjectConfig(
        project_id="external", corpus_id="records", corpus_adapter="versioned"
    )
    assert normalize_source_document_id(external, "1/82") == "1/82"


@pytest.mark.asyncio
async def test_source_adapter_rejects_unpersistable_revision():
    class Source:
        async def read_current_many(self, document_ids):
            return {"entry": SourceRecord("entry", "r" * 201, ("text",))}

    with pytest.raises(IntegrityViolation) as failure:
        await load_current_documents(
            Source(),
            ["entry"],
            project_id="project",
            corpus_id="corpus",
            max_characters=100,
        )
    assert failure.value.code == "integrity_violation"


@pytest.mark.asyncio
async def test_source_selection_rejects_unpersistable_id_before_adapter_read():
    class Source:
        async def read_current_many(self, document_ids):
            pytest.fail("invalid selection must not reach the source adapter")

    with pytest.raises(InvalidRequest) as failure:
        await load_current_documents(
            Source(),
            ["entry" * 41],
            project_id="project",
            corpus_id="corpus",
            max_characters=100,
        )
    assert failure.value.code == "corpus.source.invalid_id"
