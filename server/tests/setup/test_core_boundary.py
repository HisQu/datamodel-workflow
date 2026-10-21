"""`just check-core-boundary` keeps feature-specific libraries and models out of the core
(processes.md P-1, P-2; NFR-17). The script is standard library only; it is loaded from
the repository's `scripts/` folder."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

if TYPE_CHECKING:
    from types import ModuleType

REPOSITORY: Final = Path(__file__).resolve().parents[3]
SCRIPT: Final = REPOSITORY / "scripts" / "check_core_boundary.py"


@pytest.fixture(scope="module")
def guard() -> ModuleType:
    spec = importlib.util.spec_from_file_location("check_core_boundary", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("check_core_boundary", module)
    spec.loader.exec_module(module)
    return module


def _write(root: Path, relative: str, text: str) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_the_core_names_no_feature_library(guard: ModuleType) -> None:
    assert guard.violations(REPOSITORY, guard.Rules.read(guard.RULES_FILE)) == []


def test_a_named_library_model_or_import_is_refused(guard: ModuleType, tmp_path: Path) -> None:
    _write(tmp_path, "server/src/dmw/search.py", "import faiss\nfrom embedding.cli import main\n")
    _write(tmp_path, "connector/src/model.ts", 'const m = "Paraphrase-Multilingual-mpnet";\n')
    _write(tmp_path, "frontend/src/ok.tsx", "export const embeddingSettings = 1;\n")
    _write(tmp_path, "frontend/node_modules/x/faiss.js", "faiss\n")
    _write(tmp_path, "tools/rg/uses_faiss.py", "import faiss\n")

    found = guard.violations(tmp_path, guard.Rules.read(guard.RULES_FILE))

    assert [(violation.path.as_posix(), violation.line) for violation in found] == [
        ("server/src/dmw/search.py", 1),
        ("server/src/dmw/search.py", 2),
        ("connector/src/model.ts", 1),
    ]
    assert guard.main(["--root", str(tmp_path)]) == 1


@pytest.mark.parametrize(
    "name", ["FCO", "https://hisqu.de/ontology#Thing", "RG", "dmw-text-corpus", "annual-reports"]
)
def test_project_names_stay_in_project_packages(
    guard: ModuleType, tmp_path: Path, name: str
) -> None:
    _write(tmp_path, "server/src/dmw/example.ttl", f"<{name}> a <urn:example:Term> .\n")
    _write(tmp_path, "projects/example/items/data.ttl", name)
    found = guard.violations(tmp_path, guard.Rules.read(guard.RULES_FILE))
    assert len(found) == 1
    assert found[0].path.as_posix() == "server/src/dmw/example.ttl"


def test_project_folder_names_are_also_refused(guard: ModuleType, tmp_path: Path) -> None:
    _write(tmp_path, "frontend/src/features/rg/example.ts", "export const x = 1;\n")
    found = guard.violations(tmp_path, guard.Rules.read(guard.RULES_FILE))
    assert len(found) == 1
    assert found[0].found == "rg"
