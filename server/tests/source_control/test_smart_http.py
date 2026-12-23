"""DMW's Git host over real smart HTTP, with the real `git` as the client (M3-10).

SC-25 (authentication, no bypass of policy), SC-9 (limits), SC-6 (partial clone) and
SC-28 (events for pushes), on a source, a corpus and a workspace; a push never ends as
"ok" without its refs published. Fictional data only.
"""

from __future__ import annotations

import os
import sys
from typing import TYPE_CHECKING

import httpx2
import pytest

from dmw.accounts import SystemGroup
from dmw.content.git_host import host as host_module
from dmw.content.git_host.host import GitRepositoryHost
from dmw.content.git_host.model import PushRule, PushVerdict
from dmw.content.git_host.push_policy import decide_push
from tests.api.project_groups import join_project_group, leave_project_group
from tests.content.fictional_corpora import REGISTER_SEGMENTATION
from tests.source_control.live_git import (
    commit_file,
    git,
    live_server,
    new_local_repository,
    own_user_id,
    second_user,
)
from tests.support import FREE_DISK_FLOOR_VARIABLE

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.content.domain.collections import CollectionKind
    from dmw.content.git_host.model import Pusher, RefUpdateRequest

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
        readers = (live.api, live.administrator, live.project_id, SystemGroup.READERS)
        join_project_group(*readers, own_user_id(live, reader))
        reader_remote = live.remote(source, live.issue_token(reader))

        assert git("clone", reader_remote, str(tmp_path / "reader"), cwd=tmp_path).returncode == 0
        pushed = git("push", reader_remote, "HEAD:refs/heads/mine", cwd=work)
        assert pushed.returncode != 0

        leave_project_group(*readers, own_user_id(live, reader))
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


def test_below_the_floor_a_push_is_refused_with_507_and_reading_goes_on(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Spec: accounts.md SU-1: below the data volume's floor a push is refused before Git
    # receives a byte; the person sees HTTP 507 and the repository can still be read.
    monkeypatch.setenv(FREE_DISK_FLOOR_VARIABLE, str(1 << 62))
    with live_server(tmp_path / "server") as live:
        source = live.create_source()
        remote = live.remote(source, live.issue_token())
        work = new_local_repository(tmp_path / "work")
        commit_file(work, "entries.txt", b"Fabelbach 1: version A\n")

        pushed = git("push", remote, "HEAD:refs/heads/main", cwd=work)

        assert pushed.returncode != 0
        assert "507" in pushed.output
        listed = git("ls-remote", remote, cwd=work)
        assert listed.returncode == 0, listed.output
        assert listed.output.strip() == ""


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


def test_a_push_publishes_only_the_refs_it_names(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with live_server(tmp_path / "server") as live:
        # A project's workspace comes with the project (F4, the silent workspace).
        workspace = live.api.get(
            f"/api/projects/{live.project_id}/workspace", headers=live.administrator
        ).json()["repository"]["repository_id"]
        user = live.api.get("/api/accounts/sessions/current", headers=live.administrator).json()[
            "user"
        ]["id"]
        remote = live.remote(workspace, live.issue_token())
        work = new_local_repository(tmp_path / "work")
        saved = commit_file(work, "notes.md", b"a note\n")
        assert git("push", remote, f"HEAD:refs/heads/users/{user}/work", cwd=work).returncode == 0
        # As when libgit2 silently lists no refs: the intake misses the accepted branches.
        monkeypatch.setattr(GitRepositoryHost, "reset_intake", GitRepositoryHost.clear_intake)

        device = commit_file(work, "notes.md", b"edited on another PC\n")
        pushed = git("push", remote, f"HEAD:refs/heads/users/{user}/dev/pc2", cwd=work)

        assert pushed.returncode == 0, pushed.output
        heads = git("ls-remote", "--heads", remote, cwd=work).output
        assert f"{saved}\trefs/heads/users/{user}/work" in heads
        assert f"{device}\trefs/heads/users/{user}/dev/pc2" in heads


def test_a_ref_the_host_refuses_after_git_received_it_is_reported_not_ok(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with live_server(tmp_path / "server") as live:
        source = live.create_source()
        remote = live.remote(source, live.issue_token())
        work = new_local_repository(tmp_path / "work")
        commit_file(work, "a.txt", b"fictional\n")

        def held_back(
            kind: CollectionKind, main: str, pusher: Pusher, request: RefUpdateRequest
        ) -> PushRule:
            if str(request.ref) == "refs/heads/held":
                return PushRule(PushVerdict.REFUSED, None, reason="Held back by the host.")
            return decide_push(kind, main, pusher, request)

        # The policy check before Git receives passes; the host's own check refuses.
        monkeypatch.setattr(host_module, "decide_push", held_back)
        pushed = git("push", remote, "HEAD:refs/heads/kept", "HEAD:refs/heads/held", cwd=work)

        assert pushed.returncode != 0
        assert "Held back by the host." in pushed.output
        heads = git("ls-remote", "--heads", remote, cwd=work).output
        assert "refs/heads/kept" in heads
        assert "refs/heads/held" not in heads


def test_a_branch_the_store_cannot_hold_is_refused_before_git_receives_it(
    tmp_path: Path,
) -> None:
    with live_server(tmp_path / "server") as live:
        source = live.create_source()
        remote = live.remote(source, live.issue_token())
        work = new_local_repository(tmp_path / "work")
        commit_file(work, "a.txt", b"fictional\n")
        # Past MAX_PATH under any repository root: libgit2 cannot read it on Windows.
        long_branch = "long/" + "/".join(["x" * 50] * 4)

        pushed = git(
            "push", remote, f"HEAD:refs/heads/{long_branch}", "HEAD:refs/heads/main", cwd=work
        )

        heads = git("ls-remote", "--heads", remote, cwd=work).output
        if sys.platform == "win32":
            assert pushed.returncode != 0
            assert "cannot store a branch under this name" in pushed.output
            assert heads == ""
        else:
            assert pushed.returncode == 0, pushed.output
            assert f"refs/heads/{long_branch}" in heads
