"""The real application over a fresh test MongoDB with one fictional curator, for the
upgrade's end-to-end tests (marked `mongo_integration`)."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.seeding.in_process import running_application

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from fastapi.testclient import TestClient


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    with running_application(tmp_path) as test_client:
        yield test_client
