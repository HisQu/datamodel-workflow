"""A scratch repository's borrowed objects (`git_host/scratch_repositories.py`). Fictional
paths only."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.git_host.scratch_repositories import borrow_objects

if TYPE_CHECKING:
    from pathlib import Path


def test_the_alternates_file_has_one_plain_path_per_line_on_every_platform(tmp_path: Path) -> None:
    # Spec: gitrepository-layout, objects/info/alternates: one object folder per line. Git
    # takes a carriage return as part of the path ("objects\r does not exist"), so a
    # checkpoint's `git update-ref` failed on a Windows server (package checkpoint-proxy,
    # 2 Nov). libgit2 reads past it, which is why the mirror quarantine never showed it.
    scratch = tmp_path / "scratch.git"
    (scratch / "objects" / "info").mkdir(parents=True)
    first, second = tmp_path / "a.git", tmp_path / "b.git"

    borrow_objects(scratch, [first, second])

    written = (scratch / "objects" / "info" / "alternates").read_bytes()
    assert b"\r" not in written
    assert written.decode().splitlines() == [
        (first / "objects").resolve().as_posix(),
        (second / "objects").resolve().as_posix(),
    ]
