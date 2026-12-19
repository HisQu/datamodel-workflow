# ruff: noqa: T201 - command-line feedback
"""Generate docs/code-map.md: what lives where, what may depend on what, and who owns each area.

Every package states its own purpose: a Python package in its `__init__.py` docstring, a
TypeScript or tool folder in the first paragraph of its README.md. The dependency rules come
from the import-linter contracts in `server/pyproject.toml` and the `layers.json` of the web app
and the connector; owners and the list of areas come from `scripts/code_map.toml`.

`python scripts/code_map.py` writes the map; `--check` (part of `just check`) fails when a package
lacks its statement, an owner is not a building block of docs/architecture.md, the owner map
(scripts/owner_map.py, from `scripts/owner_map.toml`) finds a problem, or the map is stale. It
also writes the catalogue of shared UI parts in frontend/docs/ui-primitives.md
(scripts/ui_catalogue.py), which the check holds current the same way. `--root` reads another
folder, which the check's own test uses. Standard library only.

The map is built from a neutral model (areas with path, purpose and owner; rule sets), so a shared
architecture manifest can later feed it instead of the files above.
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Final, Literal, NotRequired, TypedDict, cast

import owner_map
import ui_catalogue

INPUT_FILE: Final = Path("scripts/code_map.toml")
MAP_FILE: Final = Path("docs/code-map.md")
ARCHITECTURE_FILE: Final = Path("docs/architecture.md")
CONTRACTS_FILE: Final = Path("server/pyproject.toml")
LAYER_FILES: Final = (
    ("Web app", Path("frontend/layers.json")),
    ("Connector", Path("connector/layers.json")),
)
SKIPPED_FOLDERS: Final = frozenset({"__pycache__", "tests", "node_modules", "dist", "generated"})

StatementKind = Literal["docstring", "readme"]


class AreaEntry(TypedDict):
    """One `[[areas]]` entry of scripts/code_map.toml."""

    title: str
    root: str
    statement: StatementKind
    packages: NotRequired[str]


class Contract(TypedDict):
    id: str
    name: str
    type: str


class BaselineEntry(TypedDict):
    file: str
    imports: str
    reason: str


class SurfaceDeclaration(TypedDict):
    """The folders whose subfolders show only their entry file (`dmw/public-surface`)."""

    description: str
    folders: list[str]
    entry: str
    baseline: list[BaselineEntry]


class LayerDeclaration(TypedDict):
    """A package's layers.json, as scripts/eslint-layer-order.mjs reads it."""

    description: NotRequired[str]
    layers: list[list[str]]
    baseline: list[BaselineEntry]
    surfaces: NotRequired[SurfaceDeclaration]


STATEMENT_FILES: Final = {"docstring": "__init__.py docstring", "readme": "README.md"}


@dataclass(frozen=True, slots=True)
class Area:
    """One folder of the code: where it is, what it is for, and who owns it."""

    path: str
    purpose: str | None
    owner: str | None


@dataclass(frozen=True, slots=True)
class AreaGroup:
    title: str
    root: str
    statement: StatementKind
    areas: tuple[Area, ...]


@dataclass(frozen=True, slots=True)
class RuleSet:
    """The dependency rules of one part of the code, as Markdown lines, and where they live."""

    title: str
    source: str
    lines: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class CodeMap:
    groups: tuple[AreaGroup, ...]
    rule_sets: tuple[RuleSet, ...]
    owners: dict[str, str]
    owner_lines: tuple[str, ...]
    problems: tuple[str, ...]


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _first_paragraph(text: str) -> str | None:
    paragraph = " ".join(line.strip() for line in text.strip().split("\n\n", 1)[0].splitlines())
    return paragraph or None


def python_purpose(package: Path) -> str | None:
    init = package / "__init__.py"
    if not init.is_file():
        return None
    docstring = ast.get_docstring(ast.parse(init.read_text(encoding="utf-8")))
    return _first_paragraph(docstring) if docstring else None


def readme_purpose(folder: Path) -> str | None:
    readme = folder / "README.md"
    if not readme.is_file():
        return None
    lines = readme.read_text(encoding="utf-8").splitlines()
    paragraph = _first_paragraph(
        "\n".join(lines[1:] if lines and lines[0].startswith("# ") else lines)
    )
    return None if paragraph is None or paragraph.startswith("#") else paragraph


def owner_of(path: str, owners: dict[str, str]) -> str | None:
    matches = [prefix for prefix in owners if path == prefix or path.startswith(f"{prefix}/")]
    return owners[max(matches, key=len)] if matches else None


def _is_skipped(folder: Path, root: Path) -> bool:
    return any(
        part in SKIPPED_FOLDERS or part.startswith(".") for part in folder.relative_to(root).parts
    )


def _python_packages(root: Path, packages: str) -> list[Path]:
    marker = "*.py" if packages == "all-folders" else "__init__.py"
    return sorted(
        {path.parent for path in root.rglob(marker) if not _is_skipped(path.parent, root)}
    )


def _group(repository: Path, entry: AreaEntry, owners: dict[str, str]) -> AreaGroup:
    root = repository / entry["root"]
    statement = entry["statement"]
    if statement == "readme":
        folders = sorted(
            path for path in root.iterdir() if path.is_dir() and not _is_skipped(path, root)
        )
    else:
        folders = _python_packages(root, entry.get("packages", "all-folders"))
    purpose_of = readme_purpose if statement == "readme" else python_purpose
    areas = tuple(
        Area(
            path=folder.relative_to(repository).as_posix(),
            purpose=purpose_of(folder),
            owner=owner_of(folder.relative_to(repository).as_posix(), owners),
        )
        for folder in folders
    )
    return AreaGroup(entry["title"], entry["root"], statement, areas)


def architecture_blocks(architecture: str) -> frozenset[str]:
    """The bold names in the tables of docs/architecture.md §4 (containers, modules)."""
    section = architecture.split("\n## 4.", 1)[-1].split("\n## 5.", 1)[0]
    return frozenset(re.findall(r"^\| \*\*(.+?)\*\* \|", section, flags=re.MULTILINE))


def contract_rules(contracts: list[Contract]) -> RuleSet:
    lines = ["| Contract | Kind | Rule |", "|---|---|---|"]
    lines += [
        f"| `{contract['id']}` | {contract['type']} | {contract['name']} |"
        for contract in contracts
    ]
    return RuleSet(
        "Server", f"the import-linter contracts in `{CONTRACTS_FILE.as_posix()}`", tuple(lines)
    )


def layer_rules(title: str, source: Path, declaration: LayerDeclaration) -> RuleSet:
    layers = declaration["layers"]
    baseline = declaration["baseline"]
    lines = [declaration.get("description", ""), "", "| Layer | Folders |", "|---|---|"]
    lines += [
        f"| {len(layers) - index} | {', '.join(f'`{folder}/`' for folder in folders)} |"
        for index, folders in enumerate(layers)
    ]
    if baseline:
        lines += [
            "",
            f"Baseline: {len(baseline)} imports against the order, each with its reason."
            " It only shrinks.",
            "",
        ]
        lines += ["| File | Imports | Reason |", "|---|---|---|"]
        lines += [
            f"| `{entry['file']}` | `{entry['imports']}/` | {entry['reason']} |"
            for entry in baseline
        ]
    if surfaces := declaration.get("surfaces"):
        lines += [
            "",
            f"{surfaces['description']} Baseline: {len(surfaces['baseline'])} file/feature pairs"
            ", with reasons, in `layers.json`. It only shrinks.",
        ]
    return RuleSet(title, f"ESLint `dmw/layer-order` over `{source.as_posix()}`", tuple(lines))


def build(repository: Path) -> CodeMap:
    inputs = tomllib.loads((repository / INPUT_FILE).read_text(encoding="utf-8"))
    owners: dict[str, str] = inputs["owners"]
    entries = cast("list[AreaEntry]", inputs["areas"])
    groups = tuple(_group(repository, entry, owners) for entry in entries)
    blocks = architecture_blocks((repository / ARCHITECTURE_FILE).read_text(encoding="utf-8"))
    problems = [
        f"{area.path}: no purpose statement"
        f" (the first paragraph of its {STATEMENT_FILES[group.statement]})"
        for group in groups
        for area in group.areas
        if area.purpose is None
    ]
    problems += [
        f"{INPUT_FILE.as_posix()}: owner {owner!r} is not a building block"
        f" in {ARCHITECTURE_FILE.as_posix()} §4"
        for owner in sorted(set(owners.values()))
        if owner not in blocks
    ]
    pyproject = tomllib.loads((repository / CONTRACTS_FILE).read_text(encoding="utf-8"))
    contracts = cast("list[Contract]", pyproject["tool"]["importlinter"]["contracts"])
    concerns = owner_map.build(repository)
    problems += [f"owner map: {problem}" for problem in concerns.problems]
    rule_sets = [contract_rules(contracts)] + [
        layer_rules(title, source, cast("LayerDeclaration", json.loads(_text(repository / source))))
        for title, source in LAYER_FILES
    ]
    return CodeMap(
        groups, tuple(rule_sets), owners, tuple(owner_map.render(concerns)), tuple(problems)
    )


def _tree_lines(group: AreaGroup, root_owner: str | None) -> list[str]:
    """One bullet per area, nested under its nearest listed ancestor; the owner where it changes."""
    listed = {area.path: area for area in group.areas}
    lines = []
    for area in group.areas:
        ancestors = [path for path in listed if area.path.startswith(f"{path}/")]
        parent = max(ancestors, key=len, default=group.root)
        name = area.path.removeprefix(f"{parent}/") if area.path != parent else area.path
        parent_owner = listed[parent].owner if parent in listed else root_owner
        owner = f" *Owner: {area.owner}.*" if area.owner != parent_owner else ""
        lines.append(f"{'  ' * len(ancestors)}- **`{name}/`** {area.purpose}{owner}")
    return lines


def render(code_map: CodeMap) -> str:
    lines = [
        "# Code map",
        "",
        "Generated by `just code-map` (`scripts/code_map.py`); do not edit it by hand.",
        "`just check` fails when a package lacks its purpose statement or this map is stale.",
        "Each entry is the package's own statement: a Python package's `__init__.py` docstring,",
        "or the first paragraph of a folder's README.md. Owners are",
        "building blocks of [architecture.md §4](architecture.md#4-building-blocks), assigned in",
        "`scripts/code_map.toml`; an entry names its owner where it differs from the section's.",
        "The owner of each concern is under Who owns what (`scripts/owner_map.toml`).",
        "",
        "## Where things live",
    ]
    for group in code_map.groups:
        root_owner = owner_of(group.root, code_map.owners)
        lines += [
            "",
            f"### {group.title}: `{group.root}/`",
            "",
            f"Owner: {root_owner or 'not assigned'}.",
            "",
        ]
        lines += _tree_lines(group, root_owner)
    lines += code_map.owner_lines
    lines += ["", "## What may depend on what"]
    for rule_set in code_map.rule_sets:
        lines += [
            "",
            f"### {rule_set.title}",
            "",
            f"Source and check: {rule_set.source}.",
            "",
            *rule_set.lines,
        ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate or check docs/code-map.md and the UI parts catalogue."
    )
    parser.add_argument(
        "--check", action="store_true", help="fail on a missing statement or a stale map"
    )
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    arguments = parser.parse_args(argv)
    repository: Path = arguments.root
    code_map = build(repository)
    if code_map.problems:
        print(
            "Code map: state each package's purpose where it lives, and own each concern once.",
            file=sys.stderr,
        )
        for problem in code_map.problems:
            print(f"  {problem}", file=sys.stderr)
        return 1
    catalogue, missing_markers = ui_catalogue.render(repository)
    if catalogue is None:
        print(f"Code map: {missing_markers}", file=sys.stderr)
        return 1
    outputs = ((MAP_FILE, render(code_map)), (ui_catalogue.CATALOGUE_FILE, catalogue))
    if arguments.check:
        stale = [
            path.as_posix()
            for path, text in outputs
            if not (repository / path).is_file()
            or (repository / path).read_text(encoding="utf-8") != text
        ]
        if stale:
            print(
                f"Code map: {', '.join(stale)} is stale; run `just code-map` and commit it.",
                file=sys.stderr,
            )
            return 1
        areas = sum(len(group.areas) for group in code_map.groups)
        print(
            f"Code map: {areas} packages and folders state their purpose;"
            f" {' and '.join(path.as_posix() for path, _ in outputs)} are current."
        )
        return 0
    for path, text in outputs:
        (repository / path).write_bytes(text.encode("utf-8"))
        print(f"Wrote {path.as_posix()}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
