"""An import reads a private repository through the importing person's own GitHub connection,
lent for that one read with a binding's checks and nothing stored (open work E3).
Over a real server, module A's real leases and a fake
GitHub; all data is fictional."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.accounts.persistence.external_connections import EXTERNAL_BINDINGS_COLLECTION_NAME
from dmw.api.content_ports import AccountsUpstreamCredentials
from dmw.content.git_host.upstream_reads import UpstreamReads
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, UserId
from tests.accounts.external_connections.support import (
    FIRST_FILE,
    PRIVATE_REPOSITORY,
    PUBLIC_REPOSITORY,
    SECOND_INSTALLATION_REPOSITORY,
    UNINSTALLED_REPOSITORY,
    fake_github,
)
from tests.accounts.external_connections.test_private_cloud_import import (
    _configuration,
    _connect,
)
from tests.source_control.git_harness import TEST_FETCH_LIMITS
from tests.source_control.live_git import live_server, own_user_id, second_user
from tests.support import ROOMY_DATA_VOLUME

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from joserfc.jwk import RSAKey

    from dmw.content.git_host.upstream_reads import UpstreamFiles
    from tests.accounts.external_connections.fake_github import FakeGitHub
    from tests.source_control.live_git import LiveServer

pytestmark = pytest.mark.mongo_integration

PATHS: Final = ("letter.txt",)


def _not_granted(repository: str) -> tuple[ErrorCode, dict[str, str]]:
    """The one denial of an import from a repository no one granted (#227)."""
    return ErrorCode.PERMISSION_DENIED, {
        "provider": "github",
        "name": repository,
        "reason": "repository_not_granted",
    }


@pytest.fixture
def fake(tmp_path: Path, app_key: RSAKey, github_template: Path) -> Iterator[FakeGitHub]:
    yield from fake_github(tmp_path, app_key, github_template)


async def _as_read(files: UpstreamFiles) -> UpstreamFiles:
    return files


def _read(live: LiveServer, tmp_path: Path, person: str, remote: str) -> UpstreamFiles:
    async def read() -> UpstreamFiles:
        reads = UpstreamReads(
            volume=ROOMY_DATA_VOLUME,
            repositories_root=tmp_path / "reads",
            limits=TEST_FETCH_LIMITS,
            credentials=AccountsUpstreamCredentials(live.resources.accounts),
            maximum_file_bytes=4096,
            allow_local=True,
        )
        return await reads.read(
            project_id=ProjectId.parse(live.project_id),
            person=UserId.parse(person),
            remote=remote,
            ref="main",
            paths=PATHS,
            keep=_as_read,
        )

    return live.run_on_server(read)


def _bindings(live: LiveServer) -> list[object]:
    collection = live.resources.database_connection.document_collection(
        EXTERNAL_BINDINGS_COLLECTION_NAME
    )

    async def read() -> list[object]:
        return list(await collection.find_many({}, sort=(), limit=None))

    return live.run_on_server(read)


def _refusal(live: LiveServer, tmp_path: Path, person: str, remote: str) -> DmwError:
    with pytest.raises(DmwError) as refused:
        _read(live, tmp_path, person, remote)
    return refused.value


def test_a_private_repository_is_read_through_the_importers_own_connection(
    tmp_path: Path, fake: FakeGitHub, app_key: RSAKey
) -> None:
    with live_server(tmp_path, _configuration(tmp_path, fake, app_key)) as live:
        private, public = fake.remote(PRIVATE_REPOSITORY), fake.remote(PUBLIC_REPOSITORY)
        administrator = own_user_id(live, live.administrator)

        unconnected = _refusal(live, tmp_path, administrator, private)
        assert (unconnected.code, unconnected.details) == _not_granted(PRIVATE_REPOSITORY)

        _connect(live, fake, f"/projects/{live.project_id}/sources")
        read = _read(live, tmp_path, administrator, private)
        assert dict(read.files) == {"letter.txt": FIRST_FILE}
        assert _read(live, tmp_path, administrator, public).files, "a public one, without"
        elsewhere = fake.remote(SECOND_INSTALLATION_REPOSITORY)
        assert _read(live, tmp_path, administrator, elsewhere).files, "another installation's"
        uninstalled = _refusal(live, tmp_path, administrator, fake.remote(UNINSTALLED_REPOSITORY))
        assert (uninstalled.code, uninstalled.details) == _not_granted(UNINSTALLED_REPOSITORY)

        outsider_headers = second_user(live)
        _connect(live, fake, "/", headers=outsider_headers)
        outsider = _refusal(live, tmp_path, own_user_id(live, outsider_headers), private)
        assert (outsider.code, outsider.details.get("rule")) == (
            ErrorCode.PERMISSION_DENIED,
            "owner_not_eligible",
        ), "a person who may not manage the project's curators lends no connection"

        assert _bindings(live) == [], "the lent connection stores no binding"
        assert fake.installation_tokens(), "the read used an installation token"
        for token in fake.installation_tokens():
            assert all(
                request.path.startswith(
                    (
                        f"/{PRIVATE_REPOSITORY}.git/",
                        f"/{SECOND_INSTALLATION_REPOSITORY}.git/",
                        "/api/installation/token",
                    )
                )
                for request in fake.requests_with(token)
            ), "only to the repository's Git address"
        assert list((tmp_path / "reads" / ".upstream-reads").iterdir()) == []
