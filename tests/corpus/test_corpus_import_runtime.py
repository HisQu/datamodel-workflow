"""Installed source secrets rotate at the client boundary without entering config."""

from unittest.mock import AsyncMock, MagicMock, Mock

import pytest

from datamodel_workflow.runtime import corpus_imports
from datamodel_workflow.corpus.imports.config import MongoConnection
from datamodel_workflow.corpus.imports.inputs import ImportLimits, ImportRecipe
from datamodel_workflow.corpus.imports.readers import (
    MongoReadError,
    MongoReadResult,
    MongoSourceDescriptor,
)


@pytest.mark.asyncio
async def test_named_source_uri_is_required_and_rotates_per_read(monkeypatch):
    connection = MongoConnection(
        source_id="archive",
        label="Archive",
        uri_env="CORPUS_SOURCE_ARCHIVE_URI",
        database="source",
        collection="records",
        max_time_ms=1000,
        recipe=ImportRecipe(
            version=1, format="json", id_field="id", text_fields=("text",)
        ),
        limits=ImportLimits(max_bytes=10000, max_records=2),
    )
    client = MagicMock()
    client.__aenter__ = AsyncMock(return_value=client)
    client.__aexit__ = AsyncMock(return_value=None)
    factory = Mock(return_value=client)
    result = MongoReadResult(
        b"[]", (), None, MongoSourceDescriptor("archive", "source", "records")
    )
    page = AsyncMock(return_value=result)
    monkeypatch.setattr(corpus_imports, "AsyncMongoClient", factory)
    monkeypatch.setattr(corpus_imports, "read_mongo_page", page)
    monkeypatch.delenv(connection.uri_env, raising=False)
    with pytest.raises(MongoReadError) as missing:
        await corpus_imports.read_installed_mongo(connection, None)
    assert missing.value.kind == "unavailable"
    factory.assert_not_called()
    for uri in (
        "mongodb://synthetic-first.invalid",
        "mongodb://synthetic-rotated.invalid",
    ):
        monkeypatch.setenv(connection.uri_env, uri)
        assert (
            await corpus_imports.read_installed_mongo(connection, "record-1") is result
        )
        assert factory.call_args.args == (uri,)
        assert page.call_args.kwargs == {"after_id": "record-1"}
        assert uri not in connection.model_dump_json()
    assert factory.call_count == 2
