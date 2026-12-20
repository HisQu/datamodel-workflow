"""Spec (nrese-image design, 20 Dec): `just nrese-artefact` keeps the build of the pin and the
one before it, so a rollback's archive can still be packed; it removes older builds it made, and
never a folder it did not make. Fictional folders under tmp_path only."""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from pathlib import Path

    import pytest

PINS: Final = ("a" * 40, "b" * 40, "c" * 40)


def test_it_keeps_the_pin_and_the_one_before_and_nothing_it_did_not_make(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    artefact = importlib.import_module("nrese_artefact")
    monkeypatch.setattr(artefact, "ARTEFACTS", tmp_path)
    (tmp_path / "kept by hand").mkdir()
    (tmp_path / "made.json").write_text('["kept by hand"]')  # a record that names no pin

    for pin in PINS:
        (tmp_path / pin).mkdir()
        artefact.keep_recent(pin)

    assert sorted(path.name for path in tmp_path.iterdir() if path.is_dir()) == [
        PINS[1],
        PINS[2],
        "kept by hand",
    ]


def test_building_a_kept_pin_again_keeps_the_one_before_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    artefact = importlib.import_module("nrese_artefact")
    monkeypatch.setattr(artefact, "ARTEFACTS", tmp_path)
    for pin in (*PINS[:2], PINS[1]):
        (tmp_path / pin).mkdir(exist_ok=True)
        artefact.keep_recent(pin)

    assert sorted(path.name for path in tmp_path.iterdir() if path.is_dir()) == list(PINS[:2])
