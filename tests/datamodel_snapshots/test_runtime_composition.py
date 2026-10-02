"""Snapshot runtime uses named private deployment settings and one lazy pool."""

from unittest.mock import MagicMock, Mock

import pytest
from pydantic import SecretStr

from datamodel_workflow.runtime import snapshots
from datamodel_workflow.runtime.settings.deployment import DatabaseSettings


def test_snapshot_pool_uses_typed_database_and_closes_before_recreation(monkeypatch):
    snapshots.close_snapshot_source()
    configured = DatabaseSettings(
        name="snapshot_fixture", uri=SecretStr("mongodb://fixture")
    )
    loader = Mock(return_value=configured)
    first_client, next_client = MagicMock(), MagicMock()
    factory = Mock(side_effect=(first_client, next_client))
    monkeypatch.setattr(snapshots, "load_database_settings", loader)
    monkeypatch.setattr(snapshots, "MongoClient", factory)
    try:
        source = snapshots.get_snapshot_source()
        assert snapshots.get_snapshot_source() is source
        loader.assert_called_once_with()
        assert factory.call_args.args == (configured.uri.get_secret_value(),)
        first_client.__getitem__.assert_called_once_with("snapshot_fixture")
        first_client.close.assert_not_called()

        snapshots.close_snapshot_source()
        first_client.close.assert_called_once()
        assert snapshots.get_snapshot_source() is not source
        assert loader.call_count == factory.call_count == 2
        next_client.__getitem__.assert_called_once_with("snapshot_fixture")
    finally:
        snapshots.close_snapshot_source()
    next_client.close.assert_called_once()


def test_missing_snapshot_uri_fails_before_opening_client(monkeypatch):
    snapshots.close_snapshot_source()
    monkeypatch.setattr(snapshots, "load_database_settings", lambda: DatabaseSettings())
    client = Mock()
    monkeypatch.setattr(snapshots, "MongoClient", client)
    with pytest.raises(RuntimeError, match="MONGO_URI is required"):
        snapshots.get_snapshot_source()
    client.assert_not_called()
