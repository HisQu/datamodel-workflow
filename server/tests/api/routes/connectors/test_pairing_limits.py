"""Per-address device-flow limits, using fictional requests and a disposable database."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from tests.content.mongo_support import mongo_test_settings, release_test_database

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = pytest.mark.mongo_integration


def test_pairing_requests_share_address_backoff_and_ignore_forwarded_headers(
    tmp_path: Path,
) -> None:
    settings = mongo_test_settings(
        tmp_path,
        extra_configuration="""
        [accounts.login_throttling]
        free_failures_per_client_address = 1
    """,
    )
    app = create_app(settings)
    try:
        with TestClient(app, client=("192.0.2.1", 50000)) as client:
            for _ in range(2):
                response = client.post(
                    "/api/connectors/device-authorizations/poll",
                    json={"device_code": "fictional-unknown-device-code"},
                )
                assert response.status_code == 404, response.text
            # A different endpoint and a forged address cannot bypass the same counter.
            limited = client.post(
                "/api/connectors/device-authorizations",
                json={},
                headers={"X-Forwarded-For": "192.0.2.2"},
            )
            assert limited.status_code == 429, limited.text
            assert limited.json()["code"] == "rate_limited"
            assert limited.json()["details"]["retry_after_seconds"] > 0
            other = TestClient(app, client=("192.0.2.2", 50001))
            other.app_state.update(client.app_state)
            other.portal = client.portal
            try:
                response = other.post(
                    "/api/connectors/device-authorizations/poll",
                    json={"device_code": "fictional-unknown-device-code"},
                )
                assert response.status_code == 404, response.text
            finally:
                other.close()
    finally:
        release_test_database(settings)
