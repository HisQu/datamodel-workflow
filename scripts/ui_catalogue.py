"""The catalogue of shared UI parts in frontend/docs/ui-primitives.md, written with the code map.

Each file under frontend/src/ui/, and each component a feature exports for others through its
index.ts, is one row: the first sentence of its doc comment, the shared-components.json checks it
owns (its job), and how many product files import it. Only the text between the two markers is
generated; the standard above them and the notes below are written by hand. Standard library only.
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Final

CATALOGUE_FILE: Final = Path("frontend/docs/ui-primitives.md")
SOURCE_ROOT: Final = Path("frontend/src")
DECLARATION_FILE: Final = Path("frontend/shared-components.json")
BEGIN: Final = "<!-- catalogue:begin -->"
END: Final = "<!-- catalogue:end -->"
NO_DOC: Final = "**No doc comment.**"

IMPORT: Final = re.compile(
    r"^\s*(?:import|export)\s+(?:type\s+)?(\{[^}]*\}|\*\s+as\s+\w+|\w+(?:\s*,\s*\{[^}]*\})?)"
    r'\s*from\s*"(\.[^"]*)"',
    re.MULTILINE,
)
DECLARATION: Final = re.compile(
    r"/\*\*((?:(?!\*/).)*)\*/\s*(?:export\s+)?(default\s+)?(?:async\s+)?"
    r"(?:function|const|class)\s+(\w+)",
    re.DOTALL,
)
MODULE_DOC: Final = re.compile(
    r"\A\s*/\*\*((?:(?!\*/).)*)\*/\s*(?!export|function|const)", re.DOTALL
)


@dataclass(frozen=True, slots=True)
class Part:
    """One shared part: its name, its file (relative to frontend/src) and its catalogue facts."""

    name: str
    file: str
    doc: str | None
    checks: tuple[str, ...]
    users: int


def _sources(source_root: Path) -> list[Path]:
    return sorted(
        path
        for pattern in ("*.ts", "*.tsx")
        for path in source_root.rglob(pattern)
        if ".test." not in path.name and "node_modules" not in path.parts
    )


def _resolve(importer: Path, specifier: str, known: set[Path]) -> Path | None:
    base = (importer.parent / specifier).resolve()
    for candidate in (
        base,
        base.with_name(base.name + ".tsx"),
        base.with_name(base.name + ".ts"),
        base / "index.ts",
        base / "index.tsx",
    ):
        if candidate in known:
            return candidate
    return None


def _imported_names(clause: str) -> list[tuple[str, str, bool]]:
    """(imported name, local or exported name, type only) of one import or re-export clause."""
    if clause.startswith("*"):
        return [("*", "*", False)]
    names: list[tuple[str, str, bool]] = []
    default, _, braces = clause.partition("{")
    if default.strip(" ,"):
        names.append(("default", default.strip(" ,"), False))
    for item in braces.rstrip("}").split(","):
        words = item.split()
        type_only = bool(words) and words[0] == "type"
        words = words[1:] if type_only else words
        if words:
            names.append((words[0], words[-1], type_only))
    return names


def _first_sentence(comment: str) -> str:
    lines = [line.strip().lstrip("*").strip() for line in comment.splitlines()]
    paragraph = " ".join(line for line in lines if line).split(" @")[0]
    sentence = re.split(r"(?<=[.!?])\s", paragraph, maxsplit=1)[0]
    return sentence.replace("|", "\\|")


def _docs(text: str) -> dict[str, str]:
    """The doc comment of each declaration by name, the default export's also as `default`."""
    docs: dict[str, str] = {}
    for match in DECLARATION.finditer(text):
        docs.setdefault(match.group(3), _first_sentence(match.group(1)))
        if match.group(2):
            docs.setdefault("default", _first_sentence(match.group(1)))
    module = MODULE_DOC.match(text)
    if module:
        docs.setdefault("module", _first_sentence(module.group(1)))
    return docs


def build(repository: Path) -> tuple[list[Part], list[Part]]:
    """The parts under ui/ and the components features export through their index.ts."""
    source_root = (repository / SOURCE_ROOT).resolve()
    sources = _sources(source_root)
    known = set(sources)
    texts = {path: path.read_text(encoding="utf-8") for path in sources}
    users: defaultdict[tuple[Path, str], set[Path]] = defaultdict(set)
    reexports: dict[tuple[Path, str], tuple[Path, str]] = {}
    for importer, text in texts.items():
        for match in IMPORT.finditer(text):
            target = _resolve(importer, match.group(2), known)
            if target is None:
                continue
            reexport = (
                importer.name == "index.ts"
                and importer.relative_to(source_root).parts[0] == "features"
                and match.group(0).lstrip().startswith("export ")
            )
            for imported, local, type_only in _imported_names(match.group(1)):
                users[(target, imported)].add(importer)
                if reexport and not type_only and "export type" not in match.group(0):
                    reexports[(importer, local)] = (target, imported)
    declaration = json.loads((repository / DECLARATION_FILE).read_text(encoding="utf-8"))

    def checks_of(name: str, file: str) -> tuple[str, ...]:
        """The checks that send hand-built copies to this part: by its file or by its name."""
        return tuple(
            check["id"]
            for check in declaration["checks"]
            if file in check["owners"] or re.search(rf"\b{re.escape(name)}\b", check["use"])
        )

    ui_parts = []
    for path in sources:
        file = path.relative_to(source_root).as_posix()
        if not file.startswith("ui/"):
            continue
        docs = _docs(texts[path])
        importers = set().union(*(found for (target, _), found in users.items() if target == path))
        ui_parts.append(
            Part(
                path.stem,
                file,
                docs.get(path.stem) or docs.get("module"),
                checks_of(path.stem, file),
                len(importers - {path}),
            )
        )
    feature_parts = []
    for (index, exported), (target, imported) in sorted(reexports.items()):
        if not exported[0].isupper() or target.suffix != ".tsx":
            continue
        file = target.relative_to(source_root).as_posix()
        feature_parts.append(
            Part(
                exported,
                file,
                _docs(texts[target]).get(imported),
                checks_of(exported, file),
                len(users[(index, exported)]),
            )
        )
    return ui_parts, feature_parts


def _row(part: Part, shown_file: str) -> str:
    checks = ", ".join(f"`{check}`" for check in part.checks) or "—"
    return f"| `{part.name}` | `{shown_file}` | {part.doc or NO_DOC} | {checks} | {part.users} |"


def render_block(ui_parts: list[Part], feature_parts: list[Part]) -> list[str]:
    """The generated catalogue, markers included."""
    undocumented = sum(part.doc is None for part in ui_parts + feature_parts)
    return [
        BEGIN,
        "",
        "## Shared parts (`src/ui/`)",
        "",
        "Generated by `just code-map`; change a part's doc comment, not this table. One row per"
        " file: what its doc comment says first, the `shared-components.json` checks that send"
        " hand-built copies of its job to it, and how many product files import it."
        f" {undocumented} parts have no doc comment yet; write one where the part lives.",
        "",
        "| Part | File | What it is for | Job check | Used by |",
        "|---|---|---|---|---|",
        *(_row(part, part.file.removeprefix("ui/")) for part in ui_parts),
        "",
        "## Parts a feature shares (its `index.ts`)",
        "",
        'Components a feature exports for other features; "Used by" counts the files that'
        " import them through the index.",
        "",
        "| Part | File | What it is for | Job check | Used by |",
        "|---|---|---|---|---|",
        *(_row(part, part.file) for part in feature_parts),
        "",
        END,
    ]


def render(repository: Path) -> tuple[str | None, str | None]:
    """The catalogue file's text with a fresh block, or a problem when its markers are missing."""
    current = (repository / CATALOGUE_FILE).read_text(encoding="utf-8")
    head, begin, rest = current.partition(BEGIN)
    _, end, tail = rest.partition(END)
    if not begin or not end:
        return None, f"{CATALOGUE_FILE.as_posix()} lacks the lines {BEGIN} and {END}"
    block = "\n".join(render_block(*build(repository)))
    return head + block + tail, None
