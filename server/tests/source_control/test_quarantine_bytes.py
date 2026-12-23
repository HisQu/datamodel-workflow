"""Spec (content.md, "Pull mirror"): what a quarantine gives back when it is deleted is what the
file system allocated for it, not how long its files are."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

from dmw.content.git_host.quarantine import quarantine_bytes

if TYPE_CHECKING:
    from pathlib import Path


def _entry(size: int, allocated: int | None, *entries: SimpleNamespace) -> SimpleNamespace:
    """A file or folder of `size` bytes, for which the file system says it `allocated` so many
    bytes, or says nothing (as on Windows)."""
    blocks = {} if allocated is None else {"st_blocks": allocated // 512}
    found = SimpleNamespace(st_size=size, **blocks)
    return SimpleNamespace(stat=lambda: found, rglob=lambda _pattern: iter(entries))


def test_a_small_file_counts_as_much_as_the_file_system_gave_it() -> None:
    kib = 1024
    large_blocks = _entry(0, 16 * kib, *(_entry(41, 16 * kib) for _ in range(400)))
    unsaid = _entry(0, None, _entry(41, None), _entry(5 * kib, None))

    assert quarantine_bytes(cast("Path", large_blocks)) == 401 * 16 * kib
    assert quarantine_bytes(cast("Path", unsaid)) == (4 + 4 + 8) * kib
