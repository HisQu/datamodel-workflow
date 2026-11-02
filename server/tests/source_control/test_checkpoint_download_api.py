"""Downloading a project's checkpoint over HTTP (requirements §11, F6; Johannes, 2 Nov:
"Anyone who reads a project downloads its whole Git as one bundle file, and can mirror it to
their own Git when needed"; ADR-0042, built provisionally, awaiting acceptance). A real
server with a disposable MongoDB, and the real `git` as the reader's own Git. Fictional data
only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.accounts import SystemGroup
from tests.api.project_groups import join_project_group
from tests.source_control.live_git import (
    commit_file,
    git,
    live_server,
    new_local_repository,
    own_user_id,
    second_user,
)

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = pytest.mark.mongo_integration


def test_a_reader_downloads_the_projects_git_and_mirrors_it_to_their_own(
    tmp_path: Path,
) -> None:
    # Spec: ADR-0042 D1, D4, D5: a reader (`read_repository`) downloads one bundle named
    # after the project; `git clone --mirror` holds a source's `main` under its kind and ID,
    # and `git push --mirror` copies everything to the reader's own Git. Before joining the
    # project, the same person gets no bytes.
    with live_server(tmp_path / "server") as live:
        source = live.create_source()
        work = new_local_repository(tmp_path / "work")
        pushed_main = commit_file(work, "entries.txt", b"Fabelbach 1: fictional entry\n")
        pushed = git(
            "push", live.remote(source, live.issue_token()), "HEAD:refs/heads/main", cwd=work
        )
        assert pushed.returncode == 0, pushed.output
        path = f"/api/projects/{live.project_id}/checkpoint"
        reader = second_user(live)

        refused = live.api.get(path, headers=reader)
        join_project_group(
            live.api,
            live.administrator,
            live.project_id,
            SystemGroup.READERS,
            own_user_id(live, reader),
        )
        downloaded = live.api.get(path, headers=reader)

        assert refused.status_code == 403, refused.text
        assert downloaded.status_code == 200, downloaded.text
        disposition = downloaded.headers["content-disposition"]
        assert disposition.startswith('attachment; filename="fictional-project-checkpoint-')
        assert disposition.endswith('.bundle"')
        bundle = tmp_path / "project.bundle"
        bundle.write_bytes(downloaded.content)

    cloned = git("clone", "--mirror", str(bundle), "checkpoint.git", cwd=tmp_path)
    assert cloned.returncode == 0, cloned.output
    checkpoint = tmp_path / "checkpoint.git"
    source_main = git("rev-parse", f"refs/heads/source/{source}/main", cwd=checkpoint)
    assert source_main.output.strip() == pushed_main
    mine = tmp_path / "mine.git"
    assert git("init", "--bare", str(mine), cwd=tmp_path).returncode == 0
    mirrored = git("push", "--mirror", str(mine), cwd=checkpoint)
    assert mirrored.returncode == 0, mirrored.output
    copied = git("rev-parse", f"refs/heads/source/{source}/main", cwd=mine)
    assert copied.output.strip() == pushed_main
    assert git("show", "dmw-checkpoint:checkpoint.json", cwd=mine).returncode == 0
