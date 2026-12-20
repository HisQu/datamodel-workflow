"""`just check-core-boundary` keeps feature-specific libraries and models out of the core
(processes.md P-1, P-2; NFR-17), and one project's genre words from gaining uses in DMW's code.
The script is loaded from the repository's `scripts/` folder."""

from __future__ import annotations

import importlib.util
import sys
import tomllib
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


def test_a_named_library_model_or_import_is_refused(guard: ModuleType, tmp_path: Path) -> None:
    _write(tmp_path, "server/src/dmw/search.py", "import faiss\nfrom embedding.cli import main\n")
    _write(tmp_path, "connector/src/model.ts", 'const m = "Paraphrase-Multilingual-mpnet";\n')
    _write(tmp_path, "frontend/src/ok.tsx", "export const embeddingSettings = 1;\n")
    _write(tmp_path, "frontend/node_modules/x/faiss.js", "faiss\n")
    _write(tmp_path, "tools/rg/uses_faiss.py", "import faiss\n")
    _baseline(tmp_path, {})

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


# Genre words: one project's names for its documents may not gain a use in DMW's code; their
# counts by folder only go down (consolidation plan wave 1 item 4). The words are taken from the
# rules file, the only place that names them.
GENRE: Final = tomllib.loads((REPOSITORY / "scripts/core_boundary.toml").read_text("utf-8"))
DOCUMENT, DOCUMENTS = GENRE["genre"][0]["forms"][:2]
PART: Final = GENRE["genre"][1]["forms"][1]
UMLAUT: Final = next(f for word in GENRE["genre"] for f in word["forms"] if not f.isascii())
COMPOUND: Final = next(f for word in GENRE["genre"] for f in word["forms"] if "_" in f)
PLAN = "server/src/dmw/batches/plan.py"


def _baseline(root: Path, counts: dict[str, int]) -> None:
    rows = "".join(
        f'\n[[folders]]\nfolder = "{folder}"\ncount = {count}\nreason = "Module C (SRD-2)."\n'
        for folder, count in counts.items()
    )
    _write(root, "scripts/core_boundary_baseline.toml", "# Genre words.\n" + rows)


def _check(guard: ModuleType, root: Path, *flags: str) -> int:
    return int(guard.main(["--root", str(root), *flags]))


@pytest.mark.parametrize(
    ("line", "hits"),
    [
        (f"assembled = Assembled{DOCUMENT.capitalize()}(maximum_{DOCUMENTS})", 2),
        (f'ROUTE = "/batches/:id/{DOCUMENTS}"; {DOCUMENT.upper()}_LIMIT = 5', 2),
        (f"segment = {PART}[0] or '{UMLAUT.capitalize()}'", 2),
        (f"{COMPOUND}_type = {COMPOUND.split('_')[0]}{COMPOUND.split('_')[1].capitalize()}", 2),
        (f"in{DOCUMENT}tion, {DOCUMENT}lity, the change set's head, Kopf der Seite", 0),
    ],
)
def test_genre_forms_count_as_whole_words(
    guard: ModuleType, tmp_path: Path, line: str, hits: int
) -> None:
    _write(tmp_path, PLAN, line + "\n")
    assert len(guard.genre_hits(tmp_path, guard.Rules.read(guard.RULES_FILE))) == hits


def test_a_new_genre_word_fails_and_says_where_it_belongs(
    guard: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _write(tmp_path, PLAN, f"source: Plan{DOCUMENT.capitalize()}\nmaximum = 3\n")
    _baseline(tmp_path, {"server/src/dmw/batches": 1})
    assert _check(guard, tmp_path) == 0
    _write(tmp_path, PLAN, f"source: Plan{DOCUMENT.capitalize()}\nmaximum_{DOCUMENTS} = 3\n")

    assert _check(guard, tmp_path) == 1
    message = capsys.readouterr().err
    assert "server/src/dmw/batches: 1 -> 2" in message
    assert f"{PLAN}:2: '{DOCUMENTS}'" in message
    assert GENRE["genre"][0]["instead"] in message
    assert "with the kind taken from the project" in message


def test_the_project_seed_and_the_vendored_view_are_not_counted(
    guard: ModuleType, tmp_path: Path
) -> None:
    _write(tmp_path, f"server/seed/project-x/items/{DOCUMENT}.json", f'["{DOCUMENT}"]\n')
    _write(tmp_path, f"{GENRE['genre_skip'][0]}/view.ts", f"export const {DOCUMENT} = 1;\n")
    _write(tmp_path, "server/seed/library/items/steps/split.json", f'["{PART}"]\n')
    found = guard.genre_hits(tmp_path, guard.Rules.read(guard.RULES_FILE))
    assert [hit.path for hit in found] == ["server/seed/library/items/steps/split.json"]


def test_a_lower_count_fails_until_tightened_which_keeps_the_reason(
    guard: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _write(tmp_path, PLAN, f"source: Plan{DOCUMENT.capitalize()}\n")
    _baseline(tmp_path, {"server/src/dmw/batches": 3})

    assert _check(guard, tmp_path) == 1
    message = capsys.readouterr().err
    assert "3 -> 1 genre words" in message
    assert "--tighten" in message
    assert _check(guard, tmp_path, "--tighten") == 0
    baseline = (tmp_path / "scripts/core_boundary_baseline.toml").read_text(encoding="utf-8")
    assert "count = 1" in baseline
    assert 'reason = "Module C (SRD-2)."' in baseline
    assert _check(guard, tmp_path) == 0


def test_a_moved_file_is_named_as_a_move_not_only_as_growth(
    guard: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _write(tmp_path, "server/src/dmw/threads/batches/plan.py", f"x: Plan{DOCUMENT.capitalize()}\n")
    _baseline(tmp_path, {"server/src/dmw/batches": 1})

    assert _check(guard, tmp_path) == 1
    message = capsys.readouterr().err
    assert "server/src/dmw/threads/batches: 0 -> 1" in message
    assert "server/src/dmw/batches: 1 -> 0" in message
    assert "The total did not grow" in message
    assert "move each count" in message
