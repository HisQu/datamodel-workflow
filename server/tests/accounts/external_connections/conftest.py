"""Fixtures of external connection tests: one fictional App key and one set of fake
repositories per session."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.accounts.external_connections.fake_github import new_app_key
from tests.accounts.external_connections.support import repository_template

if TYPE_CHECKING:
    from pathlib import Path

    from joserfc.jwk import RSAKey


@pytest.fixture(scope="session")
def app_key() -> RSAKey:
    return new_app_key()


@pytest.fixture(scope="session")
def github_template(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return repository_template(tmp_path_factory.mktemp("github-template") / "repositories")
