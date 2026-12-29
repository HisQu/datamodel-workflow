"""The MongoDB adapter of the persistence port: lifecycle, readiness and safe failures."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from pymongo.errors import PyMongoError

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import generate_uuid7
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from dmw.kernel.persistence.read_only import ReadOnlyDatabaseConnection
from tests.support import settings_with_local_configuration

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.kernel.config import DmwSettings
    from dmw.kernel.persistence.documents import Document


@pytest.mark.asyncio
async def test_unreachable_mongo_raises_dependency_unavailable_caused_by_driver_error(
    unreachable_mongo_settings: DmwSettings,
) -> None:
    async with open_mongo_database_connection(unreachable_mongo_settings.mongo) as connection:
        with pytest.raises(DmwError) as raised:
            await connection.verify_reachable()

    assert raised.value.code is ErrorCode.DEPENDENCY_UNAVAILABLE
    assert isinstance(raised.value.cause, PyMongoError)


@pytest.mark.asyncio
async def test_invalid_connection_url_is_a_configuration_error_without_credentials(
    tmp_path: Path,
) -> None:
    settings = settings_with_local_configuration(
        tmp_path,
        '[mongo]\nconnection_url = "mongodb://fictional-user:hunter2@db.invalid:99999"\n',
    )

    with pytest.raises(DmwError) as raised:
        async with open_mongo_database_connection(settings.mongo):
            pytest.fail("The connection must not open.")

    assert raised.value.code is ErrorCode.CONFIGURATION_INVALID
    assert raised.value.cause is None, "the driver message may quote the URL, so it is dropped"
    assert "hunter2" not in str(raised.value)
    assert "hunter2" not in str(raised.value.details)


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_reachable_mongo_verifies_and_closes(reachable_mongo_settings: DmwSettings) -> None:
    async with open_mongo_database_connection(reachable_mongo_settings.mongo) as connection:
        await connection.verify_reachable()


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_documents_are_counted_by_the_values_of_several_fields(
    reachable_mongo_settings: DmwSettings,
) -> None:
    """Spec: `DocumentCollection.count_by`, also through the read-only view: only documents that
    match, one number for each combination that occurs, an absent field as `None`."""
    async with open_mongo_database_connection(reachable_mongo_settings.mongo) as connection:
        name = f"kernel_count_by_{generate_uuid7()}"
        group, other = generate_uuid7(), generate_uuid7()
        collection = connection.document_collection(name)
        rows: list[Document] = [
            {"_id": 1, "of": group, "state": "a"},
            {"_id": 2, "of": group, "state": "a"},
            {"_id": 3, "of": other, "state": "b"},
            {"_id": 4, "of": other},
            {"_id": 5, "of": None, "state": "a"},
        ]
        try:
            await collection.insert_many(rows)
            view = ReadOnlyDatabaseConnection(connection).document_collection(name)
            query: Document = {"of": {"$in": [group, other]}}
            counted = await view.count_by(query, ("of", "state"))
        finally:
            await collection.delete_many({})
    assert counted == {(group, "a"): 2, (other, "b"): 1, (other, None): 1}
