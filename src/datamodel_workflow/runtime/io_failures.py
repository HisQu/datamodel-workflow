"""Which adapter failures mean a source, the store or a provider is unavailable.

Only runtime knows the HTTP, Mongo and GTA libraries; transport catches these groups.
"""

from __future__ import annotations

import requests
from gta.completion.errors import GTAProviderError
from pymongo.errors import PyMongoError

from datamodel_workflow.datamodel_snapshots.errors import SnapshotSourceError
from datamodel_workflow.github_errors import SourceReadError

SOURCE_FAILURES: tuple[type[BaseException], ...] = (
    requests.RequestException,
    SourceReadError,
    SnapshotSourceError,
)
STORAGE_FAILURES: tuple[type[BaseException], ...] = (PyMongoError, TimeoutError)
PROVIDER_FAILURES: tuple[type[BaseException], ...] = (GTAProviderError,)


def remote_status(error: BaseException) -> int | None:
    """The upstream HTTP status of a failed source read or write, when known."""
    if isinstance(error, requests.HTTPError) and error.response is not None:
        return error.response.status_code
    return None
