"""Installed Mongo capture keeps page replay ahead of another source read."""

import pytest
from datamodel_workflow.core.errors import InvalidRequest

from datamodel_workflow.corpus.imports.capture import capture_installed_mongo_page
from datamodel_workflow.corpus.imports.config import MongoConnection
from datamodel_workflow.corpus.imports.inputs import (
    ImportLimits,
    ImportRecipe,
    parse_import_bytes,
)
from datamodel_workflow.corpus.imports.readers import (
    MongoReadError,
    MongoReadResult,
    MongoSourceDescriptor,
)
from datamodel_workflow.runtime.corpus.imports.service import ImportService
from datamodel_workflow.projects.config import ProjectConfig
from datamodel_workflow.runtime.corpus.sources import installed_corpus_source

pytest_plugins = ("tests.support.mongo",)


def _connection() -> MongoConnection:
    return MongoConnection(
        source_id="archive",
        label="Archive",
        uri_env="CORPUS_SOURCE_ARCHIVE_URI",
        database="source",
        collection="records",
        recipe=ImportRecipe(
            version=1, format="json", id_field="id", text_fields=("text",)
        ),
        limits=ImportLimits(max_bytes=10000, max_records=2),
        max_time_ms=1000,
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_capture_reconciles_staged_page_before_read_and_rejects_config_change(
    disposable_mongo,
):
    corpus = installed_corpus_source(ProjectConfig(), disposable_mongo)
    imports = ImportService(corpus.repository, ImportLimits())
    await imports.ensure_indexes()
    connection = _connection()
    calls: list[str | None] = []

    async def read(selection: MongoConnection, after: str | None) -> MongoReadResult:
        calls.append(after)
        raw = b'[{"id":"a","text":"First"}]'
        parsed = parse_import_bytes(raw, selection.recipe, selection.limits)
        return MongoReadResult(
            raw,
            parsed.records,
            None,
            MongoSourceDescriptor("archive", "source", "records"),
        )

    async def capture(selection: MongoConnection):
        return await capture_installed_mongo_page(
            corpus,
            imports,
            selection,
            owner_id="owner",
            operation_id="page-one",
            after_id=None,
            reader=read,
        )

    first = await capture(connection)
    assert first is not None
    assert first["counts"]["added"] == 1
    assert await capture(connection) == first
    assert calls == [None]
    with pytest.raises(InvalidRequest) as failure:
        await capture(connection.model_copy(update={"max_time_ms": 2000}))
    assert failure.value.code == "corpus.import.request_reuse"
    assert calls == [None]
    assert await corpus.repository.current(corpus.scope, "a") is None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_capture_reports_empty_terminal_without_staging(disposable_mongo):
    corpus = installed_corpus_source(ProjectConfig(), disposable_mongo)
    imports = ImportService(corpus.repository, ImportLimits())
    await imports.ensure_indexes()
    descriptor = MongoSourceDescriptor("archive", "source", "records")

    async def empty(_selection: MongoConnection, _after: str | None) -> MongoReadResult:
        return MongoReadResult(b"[]", (), None, descriptor)

    assert (
        await capture_installed_mongo_page(
            corpus,
            imports,
            _connection(),
            owner_id="owner",
            operation_id="empty",
            after_id="a",
            reader=empty,
        )
        is None
    )
    assert await disposable_mongo.corpus_import_manifests.count_documents({}) == 0

    async def impossible(
        _selection: MongoConnection, _after: str | None
    ) -> MongoReadResult:
        return MongoReadResult(b"[]", (), "b", descriptor)

    with pytest.raises(MongoReadError) as failure:
        await capture_installed_mongo_page(
            corpus,
            imports,
            _connection(),
            owner_id="owner",
            operation_id="invalid",
            after_id="a",
            reader=impossible,
        )
    assert failure.value.kind == "invalid_source"
    assert await disposable_mongo.corpus_import_manifests.count_documents({}) == 0
