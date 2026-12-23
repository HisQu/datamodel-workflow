"""Members move a hosted source's `main` themselves (ADR-0022; rule.dmw-product-defaults: inside
a project a member acts alone, and any approval step is an opt-in setting): by default a
contributor who curates nothing pushes it, fast-forward; a project whose corpus row of the merge
rules says "never" keeps it for its curators. Over real smart HTTP with the real `git`.
Fictional people and texts only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.accounts import SystemGroup
from tests.api.project_groups import join_project_group, set_merge_rows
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


def test_a_contributor_moves_a_sources_main_unless_the_corpus_row_keeps_it_for_curators(
    tmp_path: Path,
) -> None:
    with live_server(tmp_path / "server") as live:
        source = live.create_source()
        contributor = second_user(live)
        join_project_group(
            live.api,
            live.administrator,
            live.project_id,
            SystemGroup.CONTRIBUTORS,
            own_user_id(live, contributor),
        )
        remote = live.remote(source, live.issue_token(contributor))
        work = new_local_repository(tmp_path / "work")
        first = commit_file(work, "entries.txt", b"Fabelbach 1: version A\n")

        pushed = git("push", remote, "HEAD:refs/heads/main", cwd=work)
        assert pushed.returncode == 0, pushed.output
        listed = git("ls-remote", remote, "refs/heads/main", cwd=work).output
        assert listed.split()[0] == first

        set_merge_rows(live.api, live.administrator, live.project_id, "never", "corpus")
        commit_file(work, "entries.txt", b"Fabelbach 1: version B\n")
        refused = git("push", remote, "HEAD:refs/heads/main", cwd=work)
        assert refused.returncode != 0
        assert "Only a source's maintainers push to its main branch." in refused.output
        still = git("ls-remote", remote, "refs/heads/main", cwd=work).output
        assert still.split()[0] == first
