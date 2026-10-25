"""import-linter only sees modules inside folders that have an `__init__.py`. A folder without
one is a namespace package: Python imports it, but every contract in `server/pyproject.toml`
is blind to it (14 folders were, until 25 Oct 2026). Every source folder is a real package."""

from __future__ import annotations

from pathlib import Path
from typing import Final

SOURCE_ROOT: Final = Path(__file__).resolve().parents[2] / "src" / "dmw"


def test_every_source_folder_with_python_files_is_a_package() -> None:
    folders = {path.parent for path in SOURCE_ROOT.rglob("*.py") if "__pycache__" not in path.parts}

    assert len(folders) > 50, "the scan found almost no source folders"
    without_init = sorted(
        folder.relative_to(SOURCE_ROOT).as_posix()
        for folder in folders
        if not (folder / "__init__.py").is_file()
    )
    assert without_init == [], (
        "Add an __init__.py with a one-line docstring, or import-linter cannot see these "
        f"folders: {without_init}"
    )
