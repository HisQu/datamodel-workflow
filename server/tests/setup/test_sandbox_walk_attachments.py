"""A walk's `attach` action (scripts/sandbox_runner/walks.py, frontend/scripts/sandbox/drive.ts):
its files are read on this PC from the walk's own folder and travel in the walk's text, since
only the text reaches the job's host. All files are fictional."""

from __future__ import annotations

import base64
import importlib
import json
from typing import TYPE_CHECKING

import pytest

from dmw.kernel.json_forms import compact_json_text

if TYPE_CHECKING:
    from pathlib import Path
    from types import ModuleType

    from pydantic import JsonValue

sandbox_runner: ModuleType = importlib.import_module("sandbox_runner")
walks: ModuleType = importlib.import_module("sandbox_runner.walks")

PICKER = "input[type=file]:not([webkitdirectory])"


def _walk_file(folder: Path, attach: JsonValue) -> Path:
    walk: JsonValue = {
        "seed": "rg-texts",
        "segments": [
            {"as": "administrator", "actions": [{"attach": attach, "selector": PICKER}]}
        ],
    }
    file = folder / "attach-walk.json"
    file.write_text(compact_json_text(walk), encoding="utf-8")
    return file


# Spec: walks.py `attach`: files named beside the walk file travel in its text, by their names.
def test_a_walk_carries_the_files_it_attaches_from_its_own_folder(tmp_path: Path) -> None:
    (tmp_path / "lantern-bridge.txt").write_bytes(b"Fictional lantern bridge.\n")
    (tmp_path / "more").mkdir()
    (tmp_path / "more" / "second.txt").write_bytes(b"Second fictional file.\n")

    walk = walks.read_walk(_walk_file(tmp_path, ["lantern-bridge.txt", "more/second.txt"]))

    (action,) = json.loads(walk.text)["segments"][0]["actions"]
    assert {name: base64.b64decode(text) for name, text in action["files"].items()} == {
        "lantern-bridge.txt": b"Fictional lantern bridge.\n",
        "more/second.txt": b"Second fictional file.\n",
    }


# Spec: walks.py `attach`: only the walk's own folder; nothing outside it is read.
@pytest.mark.parametrize("name", ["../outside.txt", "missing.txt", ""])
def test_a_walk_attaches_nothing_from_outside_its_folder(tmp_path: Path, name: str) -> None:
    (tmp_path / "outside.txt").write_bytes(b"Not the walk's.\n")
    folder = tmp_path / "walk"
    folder.mkdir()
    absolute = str(tmp_path / "outside.txt")

    for given in (name, absolute):
        with pytest.raises(sandbox_runner.SandboxError, match="attach"):
            walks.read_walk(_walk_file(folder, given))
