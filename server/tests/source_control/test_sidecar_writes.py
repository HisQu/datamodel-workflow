"""A repository's state files beside it are replaced whole (CP-17): a reader, a crash or a
failed write never leaves one half-written, and no temporary file stays for good."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from dmw.content.git_host.mirror import (
    HOST_STATE_FILE_NAME,
    HostState,
    read_host_state,
    write_host_state,
)
from dmw.content.public.git_host import MirrorIn

FIRST = HostState(
    MirrorIn("https://example.invalid/team/letters.git", ("main",), 3600, None),
    datetime(2026, 11, 19, 10, 1, tzinfo=UTC),
)
SECOND = HostState(FIRST.mirror_in, datetime(2026, 11, 19, 11, 0, tzinfo=UTC))


def test_the_host_settings_keep_their_bytes(tmp_path: Path) -> None:
    write_host_state(tmp_path, FIRST)

    assert (tmp_path / HOST_STATE_FILE_NAME).read_bytes() == (
        b"{\n"
        b'  "last_fetched_at": "2026-11-19T10:01:00+00:00",\n'
        b'  "mirror_in": {\n'
        b'    "branches": ["main"],\n'
        b'    "credential_binding": null,\n'
        b'    "interval_seconds": 3600,\n'
        b'    "remote": "https://example.invalid/team/letters.git"\n'
        b"  }\n"
        b"}\n"
    ), "the same bytes the server wrote before"


def test_a_write_cut_off_halfway_leaves_the_old_file_whole(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    write_host_state(tmp_path, FIRST)
    before = (tmp_path / HOST_STATE_FILE_NAME).read_bytes()

    def half_then_fail(path: Path, data: bytes) -> int:
        with path.open("wb") as file:
            file.write(data[: len(data) // 2])
        message = "Fictional full disk"
        raise OSError(message)

    monkeypatch.setattr(Path, "write_bytes", half_then_fail)
    with pytest.raises(OSError, match="Fictional full disk"):
        write_host_state(tmp_path, SECOND)
    monkeypatch.undo()

    assert (tmp_path / HOST_STATE_FILE_NAME).read_bytes() == before
    assert read_host_state(tmp_path) == FIRST
    assert sorted(p.name for p in tmp_path.iterdir()) == [HOST_STATE_FILE_NAME]


def test_a_write_removes_what_a_dead_writer_of_that_file_left_and_nothing_else(
    tmp_path: Path,
) -> None:
    left = ["dmw-host.0123456789abcdef.tmp", "dmw-host.fedcba9876543210.tmp"]
    others = [
        "dmw-host.tmp",
        "dmw-host.ABCDEF0123456789.tmp",
        "dmw-host.0123456789abcde.tmp",
        "dmw-connections.0123456789abcdef.tmp",
    ]
    for name in (*left, *others):
        (tmp_path / name).write_bytes(b"{")

    write_host_state(tmp_path, FIRST)

    assert sorted(p.name for p in tmp_path.iterdir()) == sorted([HOST_STATE_FILE_NAME, *others]), (
        "only the host settings' own temporary files are gone"
    )
