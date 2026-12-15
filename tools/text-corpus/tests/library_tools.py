"""The DMW library's tool scripts that use this package (server/seed/library/items/tools),
loaded as modules for their tests."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from types import ModuleType

    import pytest

REPOSITORY = Path(__file__).resolve().parents[3]
TOOLS = REPOSITORY / "server/seed/library/items/tools"
SDK = REPOSITORY / "server/src/dmw/threads/tool_runs/sdk"


def library_tool(name: str, monkeypatch: pytest.MonkeyPatch, run_folder: Path) -> ModuleType:
    """The tool `name`.py as a module; the SDK it imports wants the run folder a connector
    gives. No bytecode cache is written beside it: the library's items folder holds only its
    items, and tests that read every file there take a `__pycache__` for one."""
    monkeypatch.setenv("DMW_RUN_FOLDER", str(run_folder))
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    monkeypatch.delitem(sys.modules, "dmw_tool_sdk", raising=False)
    monkeypatch.syspath_prepend(str(SDK))
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), TOOLS / f"{name}.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
