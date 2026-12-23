"""Spec (accounts.md SU-1): one count of the data volume for everything that asks: bytes
promised to a write not on the disk yet are no longer free for anyone else."""

from __future__ import annotations

import shutil
from types import SimpleNamespace
from typing import TYPE_CHECKING

import pytest

from dmw.kernel.data_volume import DataVolume
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from pathlib import Path


def test_bytes_promised_to_a_write_are_not_free_until_it_gives_them_back(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(shutil, "disk_usage", lambda _: SimpleNamespace(free=100))
    volume = DataVolume(tmp_path, 40)

    volume.claim(60)
    assert not volume.read().low, "exactly the floor is left"
    with pytest.raises(DmwError) as refused:
        volume.claim(1)
    assert refused.value.code is ErrorCode.STORAGE_LOW
    volume.require_room()  # what was refused was not promised

    volume.release(60)
    volume.claim(60)
