"""A person connects GitHub, Cloud-imports a private repository and disconnects, over HTTP
against a real server and a fake GitHub (ADR-0035; content.md D-18). The tokens are
sealed at rest and appear in no record, file or response; each fetch is authorized again;
a disconnect stops it at once and withdraws the grant at GitHub."""

from __future__ import annotations

import base64
import os
from typing import TYPE_CHECKING, Final
from urllib.parse import parse_qs, urlsplit

import pygit2
import pytest

from dmw.accounts import SystemGroup
from dmw.kernel.ids import CollectionId
from tests.accounts.external_connections.support import (
    PRIVATE_REPOSITORY,
    PUBLIC_REPOSITORY,
    UNINSTALLED_REPOSITORY,
    fake_github,
    github_configuration,
)
from tests.api.project_groups import join_project_group, leave_project_group
from tests.content.fictional_corpora import REGISTER_SEGMENTATION
from tests.source_control.live_git import (
    commit_file,
    git,
    live_server,
    own_user_id,
    second_user,
)

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from joserfc.jwk import RSAKey

    from tests.accounts.external_connections.fake_github import FakeGitHub
    from tests.source_control.live_git import LiveServer

pytestmark = pytest.mark.mongo_integration

ORIGIN: Final = "https://dmw.example.invalid"
CONNECTIONS: Final = "/api/accounts/users/me/external-connections"
WORKFLOW: Final = "01a15e50-0000-7000-8000-000000000009@" + "a" * 40


@pytest.fixture
def fake(tmp_path: Path, app_key: RSAKey, github_template: Path) -> Iterator[FakeGitHub]:
    # User tokens that are always due, so every use of the connection refreshes it first.
    yield from fake_github(tmp_path, app_key, github_template, user_token_lifetime_seconds=30)


def _configuration(tmp_path: Path, fake: FakeGitHub, app_key: RSAKey) -> str:
    kek = tmp_path / "secrets" / "kek"
    kek.parent.mkdir(parents=True, exist_ok=True)
    kek.write_text(base64.b64encode(os.urandom(32)).decode(), encoding="utf-8")
    return f"""
[vault]
key_encryption_key_file = "{kek.as_posix()}"
[threads.connector_hub]
public_origin = "{ORIGIN}"
[content.hosting]
allow_local_mirrors = true
{github_configuration(fake, tmp_path / "secrets", app_key)}
"""


def _check(
    live: LiveServer, remote: str, headers: dict[str, str] | None = None
) -> dict[str, object]:
    checked = live.api.post(
        f"{CONNECTIONS}/repository-checks",
        headers=headers or live.administrator,
        json={"remote": remote},
    )
    assert checked.status_code == 200, checked.text
    return dict(checked.json())


def _connect(
    live: LiveServer, fake: FakeGitHub, return_to: str, headers: dict[str, str] | None = None
) -> str:
    headers = headers or live.administrator
    started = live.api.post(
        f"{CONNECTIONS}/github/authorization",
        headers=headers,
        json={"return_to": return_to},
    )
    assert started.status_code == 200, started.text
    url = started.json()["authorization_url"]
    assert url.startswith(f"{fake.web_url}/login/oauth/authorize?")
    query = parse_qs(urlsplit(url).query)
    assert query["redirect_uri"] == [f"{ORIGIN}/connections/github/callback"]
    code, state = fake.authorize(url)
    completed = live.api.post(
        f"{CONNECTIONS}/github/completion",
        headers=headers,
        json={"state": state, "code": code},
    )
    assert completed.status_code == 200, completed.text
    assert completed.json()["return_to"] == return_to
    replayed = live.api.post(
        f"{CONNECTIONS}/github/completion",
        headers=headers,
        json={"state": state, "code": code},
    )
    assert replayed.json()["code"] == "invalid_value"
    return state


def _corpus(live: LiveServer) -> str:
    created = live.api.post(
        f"/api/projects/{live.project_id}/corpora",
        headers=live.administrator,
        json={
            "name": "Fictional letters",
            "segmentation": REGISTER_SEGMENTATION.model_dump(mode="json"),
        },
    )
    assert created.status_code == 201, created.text
    return str(created.json()["corpus_id"])


def _stored_connection(live: LiveServer) -> str:
    collection = live.resources.database_connection.document_collection(
        "accounts_external_connections"
    )

    async def read() -> str:
        return repr(await collection.find_many({}, sort=(), limit=None))

    return live.run_on_server(read)


def _head(live: LiveServer, source: str) -> str | None:
    hosting = live.resources.content.hosting

    async def read() -> str | None:
        head = (await hosting.references(CollectionId.parse(source))).get("refs/heads/main")
        return None if head is None else str(head)

    return live.run_on_server(read)


def _checks_once_connected(live: LiveServer, fake: FakeGitHub) -> dict[str, object]:
    """What a connected person is told for each kind of address; the private one's check."""
    ready = _check(live, fake.remote(PRIVATE_REPOSITORY))
    assert (ready["outcome"], ready["repository"]) == ("ready", PRIVATE_REPOSITORY)
    assert _check(live, fake.remote(PUBLIC_REPOSITORY))["outcome"] == "public"
    assert _check(live, fake.remote(UNINSTALLED_REPOSITORY))["outcome"] == "not_visible"
    assert _check(live, "https://example.invalid/team/letters.git")["outcome"] == "public"
    return ready


def _assert_no_token_left_its_place(
    tmp_path: Path, live: LiveServer, fake: FakeGitHub, source: str, seen: list[str]
) -> None:
    """No token in the source's host settings, the stored connection or anything the API
    answered; installation tokens went to the repository's Git address only."""
    assert fake.user_tokens is not None
    minted = fake.installation_tokens()
    assert minted
    host_state = (tmp_path / "repositories" / f"{source}.git" / "dmw-host.json").read_text(
        encoding="utf-8"
    )
    assert "credential_binding" in host_state
    stored = _stored_connection(live)
    for secret in (*fake.user_tokens, *minted):
        assert secret not in host_state
        assert secret not in stored
        assert all(secret not in text for text in seen)
    for token in minted:
        assert all(
            request.path.startswith((f"/{PRIVATE_REPOSITORY}.git/", "/api/installation/token"))
            for request in fake.requests_with(token)
        )


def _push_second_commit(tmp_path: Path, fake: FakeGitHub) -> str:
    work = tmp_path / "clone"
    bare = fake.root / f"{PRIVATE_REPOSITORY}.git"
    assert git("clone", str(bare), str(work), cwd=tmp_path).returncode == 0
    commit = commit_file(work, "second.txt", b"A second fictional letter.\n")
    assert git("push", "origin", "main", cwd=work).returncode == 0
    return commit


def _assert_refused_fetch_kept_nothing(
    tmp_path: Path, live: LiveServer, source: str, first_head: str, second: str
) -> None:
    """After a disconnect, a fetch is refused and nothing it might have brought is kept."""
    denied = live.api.post(f"/api/sources/{source}/mirror/fetch", headers=live.administrator)
    assert denied.status_code == 403, denied.text
    assert denied.json()["code"] == "permission_denied"
    assert _head(live, source) == first_head
    # Nothing the refused fetch might have brought is readable by its object ID.
    repository = tmp_path / "repositories" / f"{source}.git"
    assert second not in pygit2.Repository(str(repository))
    assert list(repository.glob("dmw-quarantine-*")) == []


def test_a_private_repository_is_imported_through_a_connection_and_stops_with_it(
    tmp_path: Path, fake: FakeGitHub, app_key: RSAKey
) -> None:
    with live_server(tmp_path, _configuration(tmp_path, fake, app_key)) as live:
        responses: list[str] = []
        listed = live.api.get(CONNECTIONS, headers=live.administrator).json()
        assert [(item["provider"], item["off"], item["connection"]) for item in listed] == [
            ("github", None, None)
        ]
        remote = fake.remote(PRIVATE_REPOSITORY)
        assert _check(live, remote)["outcome"] == "connect"

        return_to = f"/projects/{live.project_id}/sources"
        state = _connect(live, fake, return_to)
        listed = live.api.get(CONNECTIONS, headers=live.administrator).json()
        assert listed[0]["connection"]["state"] == "active"
        assert listed[0]["connection"]["account_login"] == "fictional-octo"
        assert listed[0]["installation_url"].endswith("/apps/dmw-fictional/installations/new")
        responses.append(str(listed))

        ready = _checks_once_connected(live, fake)

        corpus = _corpus(live)
        imports = f"/api/projects/{live.project_id}/source-imports"
        body = {
            "remote": remote,
            "corpus_id": corpus,
            "workflow": WORKFLOW,
            "external_connection_id": ready["connection_id"],
        }
        # All or none (D-18): a repository the App is not installed on makes no source.
        refused = live.api.post(
            imports,
            headers=live.administrator,
            json={**body, "remote": fake.remote(UNINSTALLED_REPOSITORY)},
        )
        assert refused.status_code == 403, refused.text
        sources = f"/api/projects/{live.project_id}/sources"
        assert live.api.get(sources, headers=live.administrator).json() == []

        created = live.api.post(imports, headers=live.administrator, json=body)
        assert created.status_code == 201, created.text
        source = created.json()["source"]["repository_id"]
        listing = live.api.get(sources, headers=live.administrator).json()
        assert [(item["upstream_remote"], item["upstream_private"]) for item in listing] == [
            (remote, True)
        ]
        fetched = live.api.post(f"/api/sources/{source}/mirror/fetch", headers=live.administrator)
        assert fetched.status_code == 200, fetched.text
        assert fetched.json()["status"] == "fetched"
        first_head = _head(live, source)
        assert first_head is not None
        responses += [created.text, fetched.text, str(listing)]

        # Every use refreshed the person's token; no refresh token was ever refused.
        assert fake.refreshes >= 2
        assert fake.refused_refresh_tokens == []
        minted = fake.installation_tokens()
        _assert_no_token_left_its_place(tmp_path, live, fake, source, [state, *responses])

        # A new upstream commit, then a disconnect: the next fetch publishes nothing.
        second = _push_second_commit(tmp_path, fake)

        connection_id = ready["connection_id"]
        disconnected = live.api.delete(f"{CONNECTIONS}/{connection_id}", headers=live.administrator)
        assert disconnected.status_code == 200, disconnected.text
        assert disconnected.json()["remote_revocation"] == "revoked"
        assert fake.revoked_grants == 1
        assert set(fake.revoked_installation_tokens) == set(minted)

        _assert_refused_fetch_kept_nothing(tmp_path, live, source, first_head, second)
        assert _check(live, remote)["outcome"] == "connect"
        listed = live.api.get(CONNECTIONS, headers=live.administrator).json()
        assert listed[0]["connection"]["state"] == "revoked"


def test_a_member_who_may_no_longer_manage_curators_stops_their_source(
    tmp_path: Path, fake: FakeGitHub, app_key: RSAKey
) -> None:
    # SC-27: background access stops with the eligibility of the person who connected,
    # even when someone else, still eligible, asks for the fetch.
    with live_server(tmp_path, _configuration(tmp_path, fake, app_key)) as live:
        member = second_user(live)
        member_id = own_user_id(live, member)
        groups = (live.api, live.administrator, live.project_id)
        join_project_group(*groups, SystemGroup.PROJECT_ADMINISTRATORS, member_id)
        _connect(live, fake, "/", member)
        remote = fake.remote(PRIVATE_REPOSITORY)
        ready = _check(live, remote, member)
        assert ready["outcome"] == "ready"
        # The connection is the member's own: the administrator cannot use it.
        borrowed = live.api.post(
            f"/api/projects/{live.project_id}/source-imports",
            headers=live.administrator,
            json={
                "remote": remote,
                "corpus_id": _corpus(live),
                "workflow": WORKFLOW,
                "external_connection_id": ready["connection_id"],
            },
        )
        assert borrowed.status_code == 404, borrowed.text
        created = live.api.post(
            f"/api/projects/{live.project_id}/source-imports",
            headers=member,
            json={
                "remote": remote,
                "corpus_id": _corpus(live),
                "workflow": WORKFLOW,
                "external_connection_id": ready["connection_id"],
            },
        )
        assert created.status_code == 201, created.text
        source = created.json()["source"]["repository_id"]
        fetch = f"/api/sources/{source}/mirror/fetch"
        assert live.api.post(fetch, headers=live.administrator).status_code == 200

        # From the project's Administrators into its Readers: no longer manages curators.
        join_project_group(*groups, SystemGroup.READERS, member_id)
        leave_project_group(*groups, SystemGroup.PROJECT_ADMINISTRATORS, member_id)
        denied = live.api.post(fetch, headers=live.administrator)
        assert denied.status_code == 403, denied.text
        assert denied.json()["code"] == "permission_denied"


def test_without_the_app_s_settings_github_says_it_is_not_configured(tmp_path: Path) -> None:
    with live_server(tmp_path) as live:
        listed = live.api.get(CONNECTIONS, headers=live.administrator).json()
        assert [(item["provider"], item["off"]) for item in listed] == [
            ("github", "not_configured")
        ]
        checked = _check(live, "https://github.com/hisqu-fictional/letters.git")
        assert checked["outcome"] == "not_configured"
        started = live.api.post(
            f"{CONNECTIONS}/github/authorization",
            headers=live.administrator,
            json={"return_to": "/"},
        )
        assert started.status_code == 503, started.text
        assert started.json()["detail"] == "GitHub connection not configured."
