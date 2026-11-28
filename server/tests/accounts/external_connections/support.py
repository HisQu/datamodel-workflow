"""Shared set-up for external connection tests: a fictional GitHub App, its secret files,
and a fake GitHub to talk to. Every key, secret and account here is fictional."""

from __future__ import annotations

import shutil
from typing import TYPE_CHECKING, Final

from tests.accounts.external_connections.fake_github import (
    INSTALLATION_ID,
    SECOND_INSTALLATION_ID,
    FakeGitHub,
    running,
)
from tests.source_control.live_git import commit_file, git, new_local_repository

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from joserfc.jwk import RSAKey

APP_ID: Final = "424242"
CLIENT_ID: Final = "Iv1.fictional0000"
CLIENT_SECRET: Final = "fictional-client-secret-0000"  # noqa: S105 - fictional
PRIVATE_REPOSITORY: Final = "hisqu-fictional/letters"
OTHER_PRIVATE_REPOSITORY: Final = "hisqu-fictional/registers"
UNINSTALLED_REPOSITORY: Final = "hisqu-fictional/drafts"
PUBLIC_REPOSITORY: Final = "hisqu-fictional/open-letters"
SECOND_INSTALLATION_REPOSITORY: Final = "another-org-fictional/registers"
"""Private, in another organisation that installed DMW's App itself (#227)."""
FIRST_FILE: Final = b"Fabelbach, first fictional letter.\n"


_REPOSITORIES: Final = (
    (PRIVATE_REPOSITORY, True, True, INSTALLATION_ID),
    (OTHER_PRIVATE_REPOSITORY, True, True, INSTALLATION_ID),
    (UNINSTALLED_REPOSITORY, True, False, INSTALLATION_ID),
    (PUBLIC_REPOSITORY, False, False, INSTALLATION_ID),
    (SECOND_INSTALLATION_REPOSITORY, True, True, SECOND_INSTALLATION_ID),
)
"""Name, private, App installed, and by which installation."""


def repository_template(directory: Path) -> Path:
    """The fake's bare repositories, each with one commit on `main`; made once per session
    (Git runs slowly as a subprocess) and copied into each test's fake."""
    for name, _, _, _ in _REPOSITORIES:
        bare = directory / f"{name}.git"
        bare.parent.mkdir(parents=True, exist_ok=True)
        assert git("init", "--bare", "-b", "main", str(bare), cwd=directory).returncode == 0
        work = new_local_repository(directory.parent / "work" / name)
        commit_file(work, "letter.txt", FIRST_FILE)
        assert git("push", str(bare), "main", cwd=work).returncode == 0
    return directory


def fake_github(
    tmp_path: Path, app_key: RSAKey, template: Path, *, user_token_lifetime_seconds: int = 28_800
) -> Iterator[FakeGitHub]:
    """A running fake with four private repositories (three with the App installed, one of
    them by a second installation) and one public one, copied from `template`."""
    root = tmp_path / "fake-github"
    shutil.copytree(template, root)
    fake = FakeGitHub(
        root=root,
        app_id=APP_ID,
        client_id=CLIENT_ID,
        client_secret=CLIENT_SECRET,
        app_key=app_key,
        user_token_lifetime_seconds=user_token_lifetime_seconds,
    )
    for name, private, installed, installation in _REPOSITORIES:
        fake.add_repository(
            name, private=private, installed=installed, installation_id=installation
        )
    yield from running(fake)


def write_secret_files(directory: Path, app_key: RSAKey) -> tuple[Path, Path]:
    """The App's private key and client secret as an operator would place them."""
    directory.mkdir(parents=True, exist_ok=True)
    private_key = directory / "github-app.pem"
    private_key.write_bytes(app_key.as_pem(private=True))
    client_secret = directory / "github-client-secret"
    client_secret.write_text(CLIENT_SECRET + "\n", encoding="utf-8")
    return private_key, client_secret


def github_configuration(fake: FakeGitHub, secrets_directory: Path, app_key: RSAKey) -> str:
    """The local configuration that points DMW's GitHub App at the fake."""
    private_key, client_secret = write_secret_files(secrets_directory, app_key)
    return f"""
[accounts.external_connections.github]
app_id = "{APP_ID}"
client_id = "{CLIENT_ID}"
private_key_file = "{private_key.as_posix()}"
client_secret_file = "{client_secret.as_posix()}"
web_url = "{fake.web_url}"
api_url = "{fake.api_url}"
"""
