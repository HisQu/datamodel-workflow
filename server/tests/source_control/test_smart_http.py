"""DMW's Git host over real smart HTTP, with the real `git` as the client (M3-10).

SC-25 (authentication, no bypass of policy), SC-9 (limits), SC-6 (partial clone) and
SC-28 (events for pushes), on a source, a corpus and a workspace. Fictional data only.
"""

from __future__ import annotations

import os
from typing import TYPE_CHECKING

import httpx2
import pytest

from tests.content.corpus.test_corpus_lookup_routes import OUTSIDER_EMAIL
from tests.content.fictional_corpora import REGISTER_SEGMENTATION
from tests.source_control.live_git import (
    commit_file,
    git,
    live_server,
    new_local_repository,
    second_user,
)

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = pytest.mark.mongo_integration


def test_a_maintainer_pushes_main_and_anyone_with_a_token_clones_and_fetches(
    tmp_path: Path,
) -> None:
    with live_server(tmp_path / "server") as live:
        source = live.create_source()
        remote = live.remote(source, live.issue_token())
        work = new_local_repository(tmp_path / "work")
        first = commit_file(work, "entries.txt", b"Fabelbach 1: version A\n")

        pushed = git("push", remote, "HEAD:refs/heads/main", cwd=work)
        assert pushed.returncode == 0, pushed.output
        clone = tmp_path / "clone"
        cloned = git("clone", remote, str(clone), cwd=tmp_path)
        assert cloned.returncode == 0, cloned.output
        assert (clone / "entries.txt").read_bytes() == b"Fabelbach 1: version A\n"

        second = commit_file(work, "entries.txt", b"Fabelbach 1: version B\n")
        assert git("push", remote, "HEAD:refs/heads/main", cwd=work).returncode == 0
        assert git("pull", cwd=clone).returncode == 0
        assert git("rev-parse", "HEAD", cwd=clone).output.strip() == second

        events = live.api.get(f"/api/repositories/{source}/ref-events", headers=live.administrator)
        assert events.status_code == 200, events.text
        moves = [event for event in events.json() if event["ref"] == "refs/heads/main"]
        assert [(move["old"], move["new"], move["origin"]) for move in moves] == [
            (None, first, "push"),
            (first, second, "push"),
        ]


def test_a_wrong_token_gets_401_and_no_pack(tmp_path: Path) -> None:
    with live_server(tmp_path / "server") as live:
        source = live.create_source()
        url = f"http://127.0.0.1:{live.port}/git/{source}.git/info/refs?service=git-upload-pack"
        for auth in (None, ("dmw", "not-a-token"), ("dmw", live.issue_token() + "x")):
            response = httpx2.get(url, auth=auth)
            assert response.status_code == 401
            assert response.headers["www-authenticate"].startswith("Basic")
            assert response.content == b""
        cloned = git("clone", live.remote(source, "not-a-token"), str(tmp_path / "c"), cwd=tmp_path)
        assert cloned.returncode != 0
        assert not (tmp_path / "c" / ".git").exists()


def test_the_main_branch_of_a_corpus_is_refused_and_a_branch_becomes_a_proposal(
    tmp_path: Path,
) -> None:
    with live_server(tmp_path / "server") as live:
        created = live.api.post(
            f"/api/projects/{live.project_id}/corpora",
            json={"name": "Fictional register", "segmentation": REGISTER_SEGMENTATION.model_dump()},
            headers=live.administrator,
        )
        assert created.status_code == 201, created.text
        corpus = created.json()["corpus_id"]
        token = live.issue_token()
        remote = live.remote(corpus, token)
        work = new_local_repository(tmp_path / "work")
        commit_file(work, "x.txt", b"fictional\n")

        refused = git("push", "--force", remote, "HEAD:refs/heads/main", cwd=work)
        assert refused.returncode != 0
        assert "reviewed merge" in refused.output

        proposed = git("push", remote, "HEAD:refs/heads/fix-typos", cwd=work)
        assert proposed.returncode == 0, proposed.output
        listed = git("ls-remote", remote, cwd=work).output
        assert "refs/heads/proposals/" in listed
        assert "refs/heads/fix-typos" not in listed
        assert "refs/heads/main\n" in listed
        main_line = next(line for line in listed.splitlines() if line.endswith("refs/heads/main"))
        assert main_line.split()[0] != git("rev-parse", "HEAD", cwd=work).output.strip()


def test_a_reader_may_clone_but_not_push_and_a_removed_member_loses_access(
    tmp_path: Path,
) -> None:
    with live_server(tmp_path / "server") as live:
        source = live.create_source()
        work = new_local_repository(tmp_path / "work")
        commit_file(work, "a.txt", b"fictional\n")
        assert (
            git(
                "push", live.remote(source, live.issue_token()), "HEAD:refs/heads/main", cwd=work
            ).returncode
            == 0
        )
        reader = second_user(live)
        added = live.api.post(
            f"/api/projects/{live.project_id}/members",
            json={"email": OUTSIDER_EMAIL, "role": "reader"},
            headers=live.administrator,
        )
        assert added.status_code == 201, added.text
        reader_remote = live.remote(source, live.issue_token(reader))

        assert git("clone", reader_remote, str(tmp_path / "reader"), cwd=tmp_path).returncode == 0
        pushed = git("push", reader_remote, "HEAD:refs/heads/mine", cwd=work)
        assert pushed.returncode != 0

        removed = live.api.delete(
            f"/api/projects/{live.project_id}/members/{added.json()['user']['id']}",
            headers=live.administrator,
        )
        assert removed.status_code == 204, removed.text
        assert git("fetch", reader_remote, cwd=tmp_path / "reader").returncode != 0


def test_an_oversized_push_is_refused_and_leaves_no_ref(tmp_path: Path) -> None:
    with live_server(
        tmp_path / "server", "[content.hosting]\nmaximum_push_bytes = 30000\n"
    ) as live:
        source = live.create_source()
        remote = live.remote(source, live.issue_token())
        work = new_local_repository(tmp_path / "work")
        commit_file(work, "big.bin", os.urandom(150_000))

        pushed = git("push", remote, "HEAD:refs/heads/main", cwd=work)

        assert pushed.returncode != 0
        assert git("ls-remote", remote, cwd=work).output.strip() == ""


def test_a_partial_clone_filter_is_served(tmp_path: Path) -> None:
    with live_server(tmp_path / "server") as live:
        source = live.create_source()
        remote = live.remote(source, live.issue_token())
        work = new_local_repository(tmp_path / "work")
        commit_file(work, "a.txt", b"fictional\n")
        assert git("push", remote, "HEAD:refs/heads/main", cwd=work).returncode == 0

        partial = git(
            "clone",
            "--filter=blob:none",
            "--no-checkout",
            remote,
            str(tmp_path / "partial"),
            cwd=tmp_path,
        )

        assert partial.returncode == 0, partial.output
        missing = git("rev-list", "--objects", "--missing=print", "--all", cwd=tmp_path / "partial")
        assert any(line.startswith("?") for line in missing.output.splitlines())
