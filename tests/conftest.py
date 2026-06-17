from __future__ import annotations

import importlib
import sys
from pathlib import Path


def _prepend_source_path(path: Path) -> None:
    resolved = str(path.resolve())
    try:
        sys.path.remove(resolved)
    except ValueError:
        pass
    sys.path.insert(0, resolved)


_REPO_ROOT = Path(__file__).resolve().parents[1]
for _source_path in (
    _REPO_ROOT.parent / "OPA" / "src",
    _REPO_ROOT.parent / "haiu" / "src",
    _REPO_ROOT.parent / "apprc" / "src",
    _REPO_ROOT,
):
    _prepend_source_path(_source_path)

importlib.import_module("apprc")
importlib.import_module("haiu")
importlib.import_module("haiu.config")
