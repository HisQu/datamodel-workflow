"""The source release includes the loadable library and excludes project packages."""

from __future__ import annotations

import importlib
import zipfile
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from types import ModuleType

ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture
def distribution(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    return importlib.import_module("package_platform")


@pytest.mark.parametrize(
    "path",
    [
        "projects/example/seed.json",
        "server/seed/rg/items/example.json",
        "server/seed/annual-reports/items/example.json",
        "server/seed/text-corpus/items/example.json",
        "server/seed/processes/items/example.json",
        "tools/rg/main.py",
        "server/.env",
        "connector/agent-profiles/example/account.json",
        "../outside.txt",
    ],
)
def test_project_content_cannot_be_added_to_the_manifest(
    distribution: ModuleType, path: str
) -> None:
    with pytest.raises(ValueError, match="separate project package"):
        distribution.validate_paths([path])


def test_renaming_a_project_input_does_not_make_it_platform_code(
    distribution: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    manifest = tmp_path / "distribution.toml"
    manifest.write_text(
        'paths = []\n[[copies]]\nsource = "projects/example/file.py"\n'
        'target = "server/src/dmw/example.py"\n',
        encoding="utf-8",
    )
    monkeypatch.setattr(distribution, "MANIFEST", manifest)
    with pytest.raises(ValueError, match="separate project package"):
        distribution.release_files(tmp_path)


def test_the_actual_release_is_loadable_without_project_packages(
    distribution: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    output = tmp_path / "platform.zip"
    monkeypatch.setattr("sys.argv", ["package_platform.py", "--output", str(output)])
    assert distribution.main() == 0
    with zipfile.ZipFile(output) as archive:
        paths = archive.namelist()
        distribution.validate_paths(paths)
        assert "server/seed/library/seed.json" in paths
        assert "server/src/dmw/entry_point.py" in paths
        assert "connector/src/cli/main.ts" in paths
        recipes = archive.read("justfile").decode()
        assert "seed-library" not in recipes  # the server installs it (ADR-0037)
        assert "load-project folder email project" in recipes
        assert "seed-rg" not in recipes
        assert not any("__pycache__" in path for path in paths)
