"""`just code-map` writes docs/code-map.md from each package's own purpose statement, and
`just check` fails when a statement is missing or the map is stale. The script is standard
library only; it is loaded from the repository's `scripts/` folder."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from dmw.kernel.json_forms import compact_json_text

if TYPE_CHECKING:
    from types import ModuleType

REPOSITORY: Final = Path(__file__).resolve().parents[3]
SCRIPT: Final = REPOSITORY / "scripts" / "code_map.py"

INPUTS: Final = """
[[areas]]
title = "Server"
root = "server/src/dmw"
statement = "docstring"
packages = "all-folders"

[[areas]]
title = "Web app"
root = "frontend/src"
statement = "readme"

[owners]
"server/src/dmw" = "DMW server"
"server/src/dmw/content" = "B Project content"
"frontend/src" = "Web app"
"""
ARCHITECTURE: Final = """# Architecture

## 4. Building blocks

| Container | Responsibility |
|---|---|
| **DMW server** | The modules |
| **Web app** | The browser app |

| Module | Owns |
|---|---|
| **B Project content** | Everything versioned |

## 5. Runtime views
"""
CONTRACTS: Final = """
[[tool.importlinter.contracts]]
id = "kernel-imports-no-module"
name = "The shared kernel imports no module"
type = "forbidden"
"""
LAYERS: Final = {
    "description": "Only main.tsx imports app/.",
    "sourceRoot": "src",
    "layers": [["app"], ["ui"]],
    "baseline": [],
}
OWNER_MAP: Final = """
[[concerns]]
id = "container.server"
group = "Containers and modules"
concern = "The DMW server"
owner = "server/src/dmw"
claims = { folders = ["server", "scripts", "docs"] }

[[concerns]]
id = "module.content"
group = "Containers and modules"
concern = "Project content"
owner = "server/src/dmw/content"
claims = { stores = ["content"] }

[[concerns]]
id = "container.web"
group = "Containers and modules"
concern = "The web app"
owner = "frontend/src"
claims = { folders = ["frontend"] }

[[concerns]]
id = "container.connector"
group = "Containers and modules"
concern = "The connector"
owner = "connector/layers.json"
claims = { folders = ["connector"] }

[[concerns]]
id = "types.client"
group = "Types and contracts"
concern = "A Python client of the HTTP API"
gap = ["EDGES-6"]
target = "one generated client"
to_merge = [
  { path = "server/src/dmw/content/corpus/segmenter.py", finding = "EDGES-6", what = "x" },
]

[baselines]
"frontend/layers.json" = 0
"connector/layers.json" = 0
"frontend/shared-components.json" = 0
"frontend/scripts/gates-baseline.json" = 1
"frontend/.prettierignore" = { entries = 1, table = "packed" }
"""
PRETTIER_IGNORE: Final = (
    "src/api/generated\n\n# packed: files left unformatted until split.\n# More words.\n"
    "src/Big.tsx\n\nsrc/vendor\n"
)
CATALOGUE: Final = (
    "# UI\n\nThe standard.\n\n<!-- catalogue:begin -->\n<!-- catalogue:end -->\n\nTheme.\n"
)
SHARED_COMPONENTS: Final = {
    "sourceRoot": "src",
    "checks": [{"id": "card", "owners": ["ui/"], "selectors": ["X"], "use": "Section or ListCard"}],
    "baseline": [],
}
SECTION: Final = (
    "/** One titled part of a form, as a card. More. */\nexport default function Section() {}\n"
)


@pytest.fixture(scope="module")
def code_map() -> ModuleType:
    spec = importlib.util.spec_from_file_location("code_map", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("code_map", module)
    spec.loader.exec_module(module)
    return module


def _write(root: Path, relative: str, text: str) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


@pytest.fixture
def repository(tmp_path: Path) -> Path:
    _write(tmp_path, "scripts/code_map.toml", INPUTS)
    _write(tmp_path, "scripts/owner_map.toml", OWNER_MAP)
    _write(tmp_path, "frontend/scripts/gates-baseline.json", compact_json_text(GATES))
    _write(tmp_path, "frontend/.prettierignore", PRETTIER_IGNORE)
    _write(tmp_path, "server/src/dmw/content/records.py", 'COLLECTION_NAME = "content_records"\n')
    _write(tmp_path, "docs/architecture.md", ARCHITECTURE)
    _write(tmp_path, "server/pyproject.toml", CONTRACTS)
    for package in ("frontend", "connector"):
        _write(tmp_path, f"{package}/layers.json", compact_json_text(LAYERS))
    _write(tmp_path, "server/src/dmw/__init__.py", '"""DMW v2 server."""\n')
    _write(
        tmp_path,
        "server/src/dmw/content/__init__.py",
        '"""Project content (module B).\n\nMore."""\n',
    )
    _write(tmp_path, "server/src/dmw/content/corpus/__init__.py", '"""Corpus repositories."""\n')
    _write(tmp_path, "server/src/dmw/content/corpus/segmenter.py", "")
    _write(tmp_path, "frontend/src/app/README.md", "# app/\n\nThe composition root.\n")
    _write(tmp_path, "frontend/src/ui/README.md", "# ui/\n\nReusable components.\n")
    _write(tmp_path, "frontend/docs/ui-primitives.md", CATALOGUE)
    _write(tmp_path, "frontend/shared-components.json", compact_json_text(SHARED_COMPONENTS))
    _write(tmp_path, "frontend/src/ui/forms/Section.tsx", SECTION)
    _write(
        tmp_path,
        "frontend/src/ui/layout/Fold.tsx",
        "function ABFold() {}\nexport default memo(ABFold);\n",
    )
    _write(
        tmp_path,
        "frontend/src/app/ToolPage.tsx",
        'import Section from "../ui/forms/Section";\nimport ABFold from "../ui/layout/Fold";\n',
    )
    return tmp_path


def test_the_map_lists_each_package_with_its_statement_nested_and_owned(
    code_map: ModuleType, repository: Path
) -> None:
    assert code_map.main(["--root", str(repository)]) == 0
    text = (repository / "docs" / "code-map.md").read_text(encoding="utf-8")
    assert "- **`server/src/dmw/`** DMW v2 server.\n" in text
    assert "  - **`content/`** Project content (module B). *Owner: B Project content.*\n" in text
    assert "    - **`corpus/`** Corpus repositories.\n" in text
    assert "- **`app/`** The composition root.\n" in text
    assert (
        "| `kernel-imports-no-module` | forbidden | The shared kernel imports no module |" in text
    )
    assert "| 2 | `app/` |" in text
    assert "5 concerns: 4 with one owner, 0 with one owner and places to merge" in text
    assert "| Project content | `server/src/dmw/content` | — | — |" in text
    assert "**none: gap** (EDGES-6). Target: one generated client." in text
    assert code_map.main(["--root", str(repository), "--check"]) == 0


def test_the_check_fails_on_a_stale_map(
    code_map: ModuleType, repository: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert code_map.main(["--root", str(repository)]) == 0
    _write(
        repository,
        "server/src/dmw/content/corpus/__init__.py",
        '"""Corpus repositories and their layout."""\n',
    )
    assert code_map.main(["--root", str(repository), "--check"]) == 1
    assert "docs/code-map.md is stale" in capsys.readouterr().err


def test_the_ui_catalogue_lists_each_part_with_its_doc_job_and_users_and_goes_stale(
    code_map: ModuleType, repository: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # Spec: the brief of 19 Nov (ui-parts-guards): every ui/ part with its first doc line, its
    # job and how many places use it, between the markers; the check fails when it is stale.
    assert code_map.main(["--root", str(repository)]) == 0
    text = (repository / "frontend" / "docs" / "ui-primitives.md").read_text(encoding="utf-8")
    assert text.startswith("# UI\n\nThe standard.\n\n<!-- catalogue:begin -->\n")
    assert text.endswith("<!-- catalogue:end -->\n\nTheme.\n")
    assert (
        "| `Section` | `forms/Section.tsx` | One titled part of a form, as a card. | `card` | 1 |"
        in text
    )
    # A memo-wrapped default export with a name that starts in capitals is a part too (Sol S1).
    assert "| `ABFold` | `layout/Fold.tsx` | **No doc comment.** | — | 1 |" in text
    _write(repository, "frontend/src/ui/forms/Section.tsx", SECTION.replace("form", "page"))
    assert code_map.main(["--root", str(repository), "--check"]) == 1
    assert "frontend/docs/ui-primitives.md is stale" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("files", "named"),
    [
        (
            {
                "server/src/dmw/threads/runner.py": "",
                "server/src/dmw/content/corpus/__init__.py": "",
                "frontend/src/theme/README.md": "# theme/\n\n## Tokens\n",
            },
            (
                "server/src/dmw/threads: no purpose statement (the first paragraph of its"
                " __init__.py",
                "server/src/dmw/content/corpus: no purpose statement",
                "frontend/src/theme: no purpose statement (the first paragraph of its README.md)",
            ),
        ),
        (
            {"scripts/code_map.toml": INPUTS.replace('"Web app"\n', '"Frontend team"\n')},
            ("owner 'Frontend team' is not a building block in docs/architecture.md §4",),
        ),
    ],
    ids=["a package without its statement", "an owner the architecture lacks"],
)
def test_a_package_without_its_statement_fails(
    code_map: ModuleType,
    repository: Path,
    capsys: pytest.CaptureFixture[str],
    files: dict[str, str],
    named: tuple[str, ...],
) -> None:
    for relative, text in files.items():
        _write(repository, relative, text)
    assert code_map.main(["--root", str(repository), "--check"]) == 1
    errors = capsys.readouterr().err
    assert all(message in errors for message in named)


GATES: Final = {"features/a/A.tsx": {"count": 1, "reason": "r"}}
LAYERS_WITH_A_NESTED_EXCEPTION: Final = {
    **LAYERS,
    "selfContained": [{"folder": "vendor/v", "baseline": [{"file": "vendor/v/a.ts"}]}],
}


@pytest.mark.parametrize(
    ("files", "named"),
    [
        (
            {"server/src/dmw/api/routes/billing/__init__.py": ""},
            "route group 'billing' has no row",
        ),
        (
            {"server/src/dmw/kernel/configuration_defaults.toml": "[billing]\nlimit = 1\n"},
            "settings section 'billing' has no row",
        ),
        ({"tools/x.py": ""}, "top-level folder 'tools' has no row"),
        (
            {"server/src/dmw/accounts/store.py": 'COLLECTION_NAME = "content_people"\n'},
            "server/src/dmw/accounts/store.py: a content_ collection outside its owner"
            " module.content",
        ),
        (
            {
                "scripts/owner_map.toml": OWNER_MAP
                + '[[concerns]]\nid = "x"\ngroup = "g"\nconcern = "c"\nowner = "frontend/src"\n'
                'claims = { folders = ["frontend"] }\n'
            },
            "top-level folder 'frontend' is claimed by two rows: container.web and x",
        ),
        (
            {
                "scripts/owner_map.toml": OWNER_MAP.replace(
                    'finding = "EDGES-6"', 'finding = "soon"'
                )
            },
            "'soon' is not a finding id",
        ),
        (
            {"scripts/owner_map.toml": OWNER_MAP.replace("corpus/segmenter.py", "corpus/gone.py")},
            "types.client: server/src/dmw/content/corpus/gone.py does not exist",
        ),
        (
            {"frontend/layers.json": compact_json_text(LAYERS_WITH_A_NESTED_EXCEPTION)},
            "baseline frontend/layers.json grew: 1 entries, ceiling 0",
        ),
        (
            {
                "frontend/scripts/gates-baseline.json": compact_json_text(
                    {"features/a/A.tsx": {"count": 2, "reason": "r"}}
                )
            },
            "baseline frontend/scripts/gates-baseline.json grew: 2 entries, ceiling 1",
        ),
        (
            {"frontend/scripts/gates-baseline.json": "{}"},
            "baseline frontend/scripts/gates-baseline.json shrank to 0: lower its ceiling to 0",
        ),
        (
            {
                "frontend/.prettierignore": PRETTIER_IGNORE.replace(
                    "Big.tsx\n", "Big.tsx\nsrc/X.ts\n"
                )
            },
            "baseline frontend/.prettierignore grew: 2 entries, ceiling 1",
        ),
        (
            {
                "server/src/dmw/accounts/store.py": (
                    'due = connection.document_collection("billing_due")\n'
                )
            },
            "store prefix 'billing' has no row",
        ),
        (
            {
                "scripts/owner_map.toml": OWNER_MAP.replace(
                    'owner = "server/src/dmw"\n', 'owner = "server/src/dmw"\nowner2 = "x"\n'
                )
            },
            "container.server: unknown field 'owner2'",
        ),
    ],
    ids=[
        "a new route group",
        "a new settings section",
        "a new top-level folder",
        "a collection outside the module that owns its prefix",
        "two rows claiming one folder",
        "a place to merge without a finding id",
        "a place to merge that is gone",
        "a nested baseline that grew",
        "an allowance count that grew",
        "a baseline that shrank under its ceiling",
        "a file added to the formatter's packed list",
        "a collection opened by name that no row claims",
        "a field the map does not know",
    ],
)
def test_the_owner_map_fails_on_an_unowned_or_twice_owned_concern(
    code_map: ModuleType,
    repository: Path,
    capsys: pytest.CaptureFixture[str],
    files: dict[str, str],
    named: str,
) -> None:
    # Spec: the architecture brief of 19 Dec 2026, job 4: the check fails when a new top-level
    # folder, route group, store or settings group has no row, when a baseline grows, and when
    # two modules claim one concern; and a row never lists two owners as valid.
    assert code_map.main(["--root", str(repository)]) == 0
    for relative, text in files.items():
        _write(repository, relative, text)
    assert code_map.main(["--root", str(repository), "--check"]) == 1
    assert named in capsys.readouterr().err
