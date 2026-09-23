"""Compose snapshot I/O for retained consumers after runtime configuration loads.

The reusable resolver has no environment or connection bootstrap. This boundary
shares one bounded Mongo pool per process; API and workers use the same database.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from threading import Lock
from typing import Any

import requests
from pymongo import MongoClient

from .datamodel_snapshots.content_cache import MongoSnapshotCache
from .datamodel_snapshots.source import SnapshotSource

_lock = Lock()
_client: MongoClient[dict[str, Any]] | None = None
_source: SnapshotSource | None = None


def _github_request(url: str, headers: Mapping[str, str]) -> requests.Response:
    from .github_io import _get_github_read_headers

    return requests.get(
        url, headers={**_get_github_read_headers(), **headers},
        timeout=(5, 30), allow_redirects=False,
    )


def get_snapshot_source() -> SnapshotSource:
    """Construct lazily so importing application configuration performs no I/O."""
    global _client, _source
    with _lock:
        if _source is None:
            uri = os.environ.get("MONGO_URI")
            if not uri:
                raise RuntimeError("MONGO_URI is required for the shared snapshot cache.")
            _client = MongoClient(
                uri, serverSelectionTimeoutMS=5000, connectTimeoutMS=5000,
                socketTimeoutMS=30000, maxPoolSize=10, tz_aware=True,
            )
            database = _client[os.environ.get("MONGO_DB", "UserData")]
            cache = MongoSnapshotCache(
                refs=database["dmw_snapshot_refs"],
                blobs=database["dmw_snapshot_blobs"],
                manifests=database["dmw_snapshot_manifests"],
            )
            _source = SnapshotSource(cache, _github_request)
        return _source


def close_snapshot_source() -> None:
    global _client, _source
    with _lock:
        if _client is not None:
            _client.close()
        _client = None
        _source = None
