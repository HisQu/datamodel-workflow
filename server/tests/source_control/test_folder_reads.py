"""A folder read of an upstream (an adopted skill folder, M6, built provisionally 2026-12-07)
sizes every file from its header before reading any, refuses a folder over the item limit in
all, and names a link or submodule rather than leaving it out. Fictional repository."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pygit2
import pytest

from dmw.content.git_host.quarantine import files_at
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from pathlib import Path

REFERENCE = "refs/heads/main"


def _repository(root: Path, files: dict[str, bytes], gitlink: str | None = None) -> Path:
    """A bare repository whose `main` holds `files` under `skill/`, and a submodule entry."""
    repository = pygit2.init_repository(str(root / "fictional.git"), bare=True)
    folder = repository.TreeBuilder()
    for name, data in files.items():
        folder.insert(name, repository.create_blob(data), pygit2.enums.FileMode.BLOB)
    if gitlink is not None:
        folder.insert(gitlink, pygit2.Oid(hex="1" * 40), pygit2.enums.FileMode.COMMIT)
    top = repository.TreeBuilder()
    top.insert("skill", folder.write(), pygit2.enums.FileMode.TREE)
    signature = pygit2.Signature("Fictional", "fictional@example.invalid")
    repository.create_commit(REFERENCE, signature, signature, "Fictional.", top.write(), [])
    repository.free()
    return root / "fictional.git"


def test_a_folder_read_takes_every_file_under_it(tmp_path: Path) -> None:
    repository = _repository(tmp_path, {"SKILL.md": b"# A\n", "notes.md": b"# B\n"})

    _commit, files = files_at(repository, REFERENCE, ["skill/"], maximum_bytes=100)

    assert files == {"skill/SKILL.md": b"# A\n", "skill/notes.md": b"# B\n"}


def test_a_folder_over_the_item_limit_in_all_is_refused(tmp_path: Path) -> None:
    repository = _repository(tmp_path, {"a.md": b"x" * 6, "b.md": b"y" * 6})

    with pytest.raises(DmwError) as refused:
        files_at(repository, REFERENCE, ["skill/"], maximum_bytes=10)

    assert refused.value.code is ErrorCode.CONTENT_LIMIT_EXCEEDED


def test_a_submodule_in_a_folder_is_named_not_left_out(tmp_path: Path) -> None:
    repository = _repository(tmp_path, {"SKILL.md": b"# A\n"}, gitlink="handbook")

    with pytest.raises(DmwError) as refused:
        files_at(repository, REFERENCE, ["skill/"], maximum_bytes=100)

    assert refused.value.code is ErrorCode.INVALID_VALUE
    assert "skill/handbook" in refused.value.message
