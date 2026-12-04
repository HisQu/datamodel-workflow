"""The MongoDB adapter of the persistence port: lifecycle, readiness and safe failures."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from pymongo.errors import PyMongoError

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from tests.support import settings_with_local_configuration

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.kernel.config import DmwSettings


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
