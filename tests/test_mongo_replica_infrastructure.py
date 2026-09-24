"""The shared local/CI Mongo service supports real transactions."""

import pytest

pytest_plugins = ("tests.wp5_fixtures",)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_disposable_mongo_is_primary_and_commits_transaction(disposable_wp5_db):
    client = disposable_wp5_db.client
    hello = await client.admin.command("hello")
    assert hello["setName"] == "dmw-local"
    assert hello["isWritablePrimary"]
    async with client.start_session() as session:
        await session.start_transaction()
        await disposable_wp5_db["transaction_check"].insert_one(
            {"_id": "committed"}, session=session,
        )
        await session.commit_transaction()
    assert await disposable_wp5_db["transaction_check"].count_documents({}) == 1
