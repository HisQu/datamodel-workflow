"""The transfer ceilings of SC-7 and SC-8 on a scaled fixture (M3-11, Q-123 selective checkout).

The connector's Git calls are replayed with the real `git` against a live server; the
server counts the bytes of every Git request (`GitRepositoryHost.transfers`). The fixture is
a source of 3,000 fictional entries (about 3 MiB) next to a one-note workspace. It is not
the proposed fixture F of 1 GiB; the figures show that opening costs do not grow with the
frozen source, which stays on the server. Numbers are printed for the docs.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.source_control.live_git import (
    commit_file,
    git,
    live_server,
    new_local_repository,
)

if TYPE_CHECKING:
    from pathlib import Path

    from tests.source_control.live_git import LiveServer

pytestmark = pytest.mark.mongo_integration

COLD_OPEN_CEILING = 512 * 1024
WARM_OPEN_CEILING = 256 * 1024
FIRST_MATERIALISATION_ALLOWANCE = 2 * 1024 * 1024
UPDATE_ALLOWANCE = 512 * 1024
ENTRIES = 3000


def _moved(live: LiveServer, repository: str, since: int) -> int:
    records = list(live.resources.content.hosting.transfers)[since:]
    return sum(
        record.received_bytes + record.sent_bytes
        for record in records
        if str(record.repository_id) == repository
    )


def _mark(live: LiveServer) -> int:
    return len(live.resources.content.hosting.transfers)


def test_opening_costs_do_not_grow_with_the_frozen_source(tmp_path: Path) -> None:  # noqa: PLR0915
    with live_server(tmp_path / "server") as live:
        # A source of 3,000 entries on the server, and a workspace with one note.
        source = live.create_source("Fictional register")
        admin = live.issue_token()
        upstream = new_local_repository(tmp_path / "upstream")
        for number in range(ENTRIES):
            directory = upstream / f"entries/{number % 30:02d}"
            directory.mkdir(parents=True, exist_ok=True)
            (directory / f"{number:04d}.txt").write_bytes(
                f"Fabelbach entry {number}: ".encode() + b"fictional regest text. " * 40
            )
        assert git("add", "-A", cwd=upstream).returncode == 0
        assert git("commit", "-q", "-m", "Entries", cwd=upstream).returncode == 0
        first = git("rev-parse", "HEAD", cwd=upstream).output.strip()
        pushed = git("push", live.remote(source, admin), "HEAD:refs/heads/main", cwd=upstream)
        assert pushed.returncode == 0, pushed.output
        workspace = live.api.put(
            f"/api/projects/{live.project_id}/workspace", headers=live.administrator
        ).json()["repository"]["repository_id"]
        user = live.api.get("/api/accounts/sessions/current", headers=live.administrator).json()[
            "user"
        ]["id"]
        branch = f"users/{user}/work"
        remote = live.remote(workspace, admin, user="connector")
        note_repository = new_local_repository(tmp_path / "note")
        commit_file(note_repository, "note.md", b"a note\n")
        assert git("push", remote, f"HEAD:refs/heads/{branch}", cwd=note_repository).returncode == 0

        # Cold open on a fresh PC: the workspace's branches; the source is only a pinned
        # commit in the descriptor, so nothing is fetched from it.
        before = _mark(live)
        pc = new_local_repository(tmp_path / "pc")
        git("remote", "add", "origin", remote, cwd=pc)
        for spec in (
            f"+refs/heads/{branch}:refs/remotes/origin/user",
            "+refs/heads/main:refs/remotes/origin/main",
        ):
            git("fetch", "-q", "origin", spec, cwd=pc)
        cold = _moved(live, workspace, before)
        cold_source = _moved(live, source, before)
        print(f"cold open: {cold} bytes workspace, {cold_source} bytes source")  # noqa: T201
        assert 0 < cold <= COLD_OPEN_CEILING
        assert cold_source == 0, "opening fetches no source bytes"

        # Warm reopen: nothing changed.
        before = _mark(live)
        for spec in (
            f"+refs/heads/{branch}:refs/remotes/origin/user",
            "+refs/heads/main:refs/remotes/origin/main",
        ):
            git("fetch", "-q", "origin", spec, cwd=pc)
        warm = _moved(live, workspace, before)
        print(f"warm reopen: {warm} bytes")  # noqa: T201
        assert warm <= WARM_OPEN_CEILING

        # The user selects one entry: first materialisation costs that entry plus metadata.
        selected = "entries/07/0007.txt"
        selected_bytes = (upstream / selected).stat().st_size
        checkout = new_local_repository(tmp_path / "mount")
        source_remote = live.remote(source, admin, user="connector")
        git("remote", "add", "origin", source_remote, cwd=checkout)
        git("config", "extensions.partialClone", "origin", cwd=checkout)
        git("config", "remote.origin.promisor", "true", cwd=checkout)
        git("config", "remote.origin.partialclonefilter", "tree:0", cwd=checkout)
        git("sparse-checkout", "set", "--no-cone", f"/{selected}", cwd=checkout)
        before = _mark(live)
        fetched = git("fetch", "-q", "--depth=1", "--filter=tree:0", "origin", first, cwd=checkout)
        assert fetched.returncode == 0, fetched.output
        assert git("checkout", "-q", "--detach", "-f", first, cwd=checkout).returncode == 0
        first_cost = _moved(live, source, before)
        print(f"first materialisation of {selected_bytes} selected bytes: {first_cost} bytes")  # noqa: T201
        assert (checkout / selected).exists()
        assert not (checkout / "entries/08/0008.txt").exists()
        assert first_cost <= selected_bytes + FIRST_MATERIALISATION_ALLOWANCE

        # The source changes one selected and one unselected entry: the update costs about
        # the changed selected entry.
        (upstream / selected).write_bytes(b"Fabelbach entry 7, revised. " + b"new text. " * 90)
        (upstream / "entries/08/0008.txt").write_bytes(b"unselected change\n")
        assert git("commit", "-aq", "-m", "Revise", cwd=upstream).returncode == 0
        second = git("rev-parse", "HEAD", cwd=upstream).output.strip()
        assert (
            git("push", live.remote(source, admin), "HEAD:refs/heads/main", cwd=upstream).returncode
            == 0
        )
        changed_bytes = (upstream / selected).stat().st_size
        before = _mark(live)
        assert (
            git(
                "fetch", "-q", "--depth=1", "--filter=tree:0", "origin", second, cwd=checkout
            ).returncode
            == 0
        )
        assert git("checkout", "-q", "--detach", "-f", second, cwd=checkout).returncode == 0
        update_cost = _moved(live, source, before)
        print(f"update with {changed_bytes} changed selected bytes: {update_cost} bytes")  # noqa: T201
        assert (checkout / selected).read_bytes().startswith(b"Fabelbach entry 7, revised.")
        assert update_cost <= changed_bytes + UPDATE_ALLOWANCE
