"""A person's Git token ends with their credentials (PRV-179; L-2, ADR-0024): after a password
change, and after a disable then an enable, DMW's Git host answers it 401, as a token it never
issued, and `git clone` fails. A real server, its routes and a real Git client; fictional
people and passwords."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import httpx2
import pytest

from dmw.accounts import SystemGroup
from tests.api.project_groups import join_project_group
from tests.content.corpus.test_corpus_lookup_routes import PASSWORD
from tests.source_control.live_git import git, live_server, own_user_id, second_user

if TYPE_CHECKING:
    from pathlib import Path

    from tests.source_control.live_git import LiveServer

pytestmark = pytest.mark.mongo_integration

NEW_PASSWORD: Final = "a different fictional passphrase"  # noqa: S105 - fictional


def _refs(live: LiveServer, repository_id: str, token: str) -> int:
    """The status of the first request of a clone, with `token` as the password."""
    url = f"http://127.0.0.1:{live.port}/git/{repository_id}.git/info/refs?service=git-upload-pack"
    return httpx2.get(url, auth=("dmw", token)).status_code


def _clones(live: LiveServer, repository_id: str, token: str, into: Path) -> bool:
    cloned = git("clone", live.remote(repository_id, token), str(into), cwd=into.parent)
    return cloned.returncode == 0


def test_a_password_change_ends_the_persons_git_token(tmp_path: Path) -> None:
    with live_server(tmp_path / "server") as live:
        source = live.create_source()
        token = live.issue_token()
        assert _refs(live, source, token) == 200
        assert _clones(live, source, token, tmp_path / "before")

        changed = live.api.put(
            "/api/accounts/users/me/password",
            json={"current_password": PASSWORD, "new_password": NEW_PASSWORD},
            headers=live.administrator,
        )
        assert changed.status_code == 204, changed.text

        assert _refs(live, source, token) == 401
        assert not _clones(live, source, token, tmp_path / "after")


def test_a_disable_then_an_enable_leaves_the_persons_git_token_ended(tmp_path: Path) -> None:
    with live_server(tmp_path / "server") as live:
        source = live.create_source()
        reader = second_user(live)
        reader_id = own_user_id(live, reader)
        readers = (live.api, live.administrator, live.project_id, SystemGroup.READERS)
        join_project_group(*readers, reader_id)
        token = live.issue_token(reader)
        assert _refs(live, source, token) == 200

        for action in ("disable", "enable"):
            done = live.api.post(
                f"/api/accounts/users/{reader_id}/{action}", headers=live.administrator
            )
            assert done.status_code == 200, done.text

        assert _refs(live, source, token) == 401
        assert not _clones(live, source, token, tmp_path / "after")
