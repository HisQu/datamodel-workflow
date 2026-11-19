"""The catalogue of shared UI parts in frontend/docs/ui-primitives.md, written with the code map.

Each component under frontend/src/ui/ (a file's stem where it exports none), and each component
outside ui/ that another feature or folder imports, is one row: the first sentence of its doc
comment, the shared-components.json checks that point to it (its job), and in how many other files
an import statement names it. The count is plain text matching, to show 0 and many, not an exact
figure. Only the text between the two markers is generated; the standard above them and the
notes below are written by hand.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Final, NamedTuple

CATALOGUE_FILE: Final = Path("frontend/docs/ui-primitives.md")
SOURCE_ROOT: Final = Path("frontend/src")
DECLARATION_FILE: Final = Path("frontend/shared-components.json")
BEGIN: Final = "<!-- catalogue:begin -->"
END: Final = "<!-- catalogue:end -->"
NO_DOC: Final = "**No doc comment.**"
HEADER: Final = ("| Part | File | What it is for | Job check | Named in |", "|---|---|---|---|---|")

IMPORT: Final = re.compile(r"^\s*import\b[^;]*?from\s*\"[^\"]*\"", re.MULTILINE)
EXPORT: Final = re.compile(  # components (a capital and a lowercase letter), not CONSTANTS
    r"^export\s+(?:default\s+(?:React\.)?memo\(|(?:default\s+)?(?:function|const|class)\s+)"
    r"([A-Z]\w*[a-z]\w*)",
    re.MULTILINE,
)
DECLARATION: Final = re.compile(
    r"/\*\*((?:(?!\*/).)*)\*/\s*(?:export\s+)?(default\s+)?(?:function|const|class)\s+(\w+)",
    re.DOTALL,
)
MODULE_DOC: Final = re.compile(
    r"\A\s*/\*\*((?:(?!\*/).)*)\*/\s*(?!export|function|const)", re.DOTALL
)


class Part(NamedTuple):
    name: str
    file: str
    doc: str | None


def _first_sentence(comment: str) -> str:
    lines = [line.strip().lstrip("*").strip() for line in comment.splitlines()]
    paragraph = " ".join(line for line in lines if line).split(" @")[0]
    return re.split(r"(?<=[.!?])\s", paragraph, maxsplit=1)[0].replace("|", "\\|")


def _doc(text: str, name: str) -> str | None:
    """The first doc sentence on `name`'s declaration, else the file's own leading doc comment."""
    for match in DECLARATION.finditer(text):
        if match.group(3) == name:
            return _first_sentence(match.group(1))
    module = MODULE_DOC.match(text)
    return _first_sentence(module.group(1)) if module else None


def _area(file: str) -> str:
    """A file's feature (`features/<name>`) or other top folder."""
    parts = file.split("/")
    return "/".join(parts[:2]) if parts[0] == "features" else parts[0]


def build(repository: Path) -> tuple[list[str], list[str], list[str]]:
    """The rows of the ui/ parts and of the parts features share, and the names used twice."""
    source_root = (repository / SOURCE_ROOT).resolve()
    texts = {
        path.relative_to(source_root).as_posix(): path.read_text(encoding="utf-8")
        for pattern in ("*.ts", "*.tsx")
        for path in source_root.rglob(pattern)
        if ".test." not in path.name
    }
    named_in: dict[str, set[str]] = {}
    for file, text in texts.items():
        for word in set(re.findall(r"\w+", " ".join(IMPORT.findall(text)))):
            named_in.setdefault(word, set()).add(file)
    checks = json.loads((repository / DECLARATION_FILE).read_text(encoding="utf-8"))["checks"]
    ui: list[Part] = []
    shared: list[Part] = []
    for file, text in sorted(texts.items()):
        names = EXPORT.findall(text)
        if file.startswith("ui/"):
            ui += [Part(name, file, _doc(text, name)) for name in names or [Path(file).stem]]
        elif file.endswith(".tsx"):
            shared += [
                Part(name, file, _doc(text, name))
                for name in names
                if any(_area(user) != _area(file) for user in named_in.get(name, ()))
            ]

    def row(part: Part, shown: str) -> str:
        word = re.compile(rf"\b{re.escape(part.name)}\b")
        jobs = [c["id"] for c in checks if part.file in c["owners"] or word.search(c["use"])]
        job = ", ".join(f"`{check}`" for check in jobs) or "—"
        named = len(named_in.get(part.name, set()) - {part.file})
        return f"| `{part.name}` | `{shown}` | {part.doc or NO_DOC} | {job} | {named} |"

    files: dict[str, set[str]] = {}
    for part in ui + shared:
        files.setdefault(part.name, set()).add(part.file)
    twice = [
        f"`{name}` ({', '.join(f'`{f}`' for f in sorted(found))})"
        for name, found in sorted(files.items())
        if len(found) > 1
    ]
    return (
        [row(part, part.file.removeprefix("ui/")) for part in ui],
        [row(part, part.file) for part in shared],
        twice,
    )


def render(repository: Path) -> tuple[str | None, str | None]:
    """The catalogue file's text with a fresh block, or a problem when its markers are missing."""
    current = (repository / CATALOGUE_FILE).read_text(encoding="utf-8")
    head, begin, rest = current.partition(BEGIN)
    _, end, tail = rest.partition(END)
    if not begin or not end:
        return None, f"{CATALOGUE_FILE.as_posix()} lacks the lines {BEGIN} and {END}"
    ui, shared, twice = build(repository)
    undocumented = sum(NO_DOC in line for line in ui + shared)
    block = [
        BEGIN,
        "",
        "## Shared parts (`src/ui/`)",
        "",
        "Generated by `just code-map`; change a part's doc comment, not this table. One row per"
        " component: what its doc comment says first, the `shared-components.json` checks that send"
        " hand-built copies of its job to it, and in how many other files an import names it"
        f" (a text match, so 0 and many are what it shows). {undocumented} parts have no doc"
        " comment yet; write one where the part lives.",
        "",
        *HEADER,
        *ui,
        "",
        "## Parts a feature shares",
        "",
        "Components outside `src/ui/` that another feature or folder imports: candidates for"
        " `src/ui/` when their job is not the feature's own.",
        "",
        *HEADER,
        *shared,
        "",
        *([f"Same name twice: {'; '.join(twice)}.", ""] if twice else []),
        END,
    ]
    return head + "\n".join(block) + tail, None
