"""The few-shot example index is read once per process and revision."""

import pytest

from datamodel_workflow.runtime.settings.application import ApplicationSettings
from datamodel_workflow.runtime import pipeline_examples


@pytest.mark.asyncio
async def test_example_index_loads_once_per_revision(monkeypatch, tmp_path):
    loads = []

    def load(path, revision):
        loads.append((path, revision))
        if revision == "missing":
            raise FileNotFoundError(path)
        return object()

    monkeypatch.setattr(pipeline_examples, "load_document_index", load)
    pipeline_examples._cached_index.cache_clear()
    path = tmp_path / "index.json"

    def settings(revision):
        config = ApplicationSettings()
        workflow = config.workflow.model_copy(
            update={"index_path": str(path), "index_revision": revision}
        )
        return config.model_copy(update={"workflow": workflow})

    try:
        first = await pipeline_examples._ranker(settings("r1"))
        assert await pipeline_examples._ranker(settings("r1")) is first
        assert loads == [(str(path), "r1")]
        assert await pipeline_examples._ranker(settings("r2")) is not first
        assert len(loads) == 2
        # A missing index is not cached, so it is picked up once it exists.
        assert await pipeline_examples._ranker(settings("missing")) is None
        assert await pipeline_examples._ranker(settings("missing")) is None
        assert len(loads) == 4
        unset = ApplicationSettings()
        assert await pipeline_examples._ranker(unset) is None
        assert len(loads) == 4
    finally:
        pipeline_examples._cached_index.cache_clear()
