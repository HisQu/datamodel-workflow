"""What an import adds to a project's pinned items and retires from them, besides moving its
pins to the version named (built provisionally 2026-12-09, awaiting Johannes; the pins are
`upstream_modules.py`'s).

A curator names both in two inputs of the import, one entry per line, so one change set
holds a whole upstream release: the moved pins, the newly pinned files and the items they
replace, for one review.

- A file to pin: `<path> as <kind>`, the kind one of `module`, `shapes`, `rule`, `guide` or
  `example`; an example names the corpus entry its input is (`<path> as example for <entry
  key>`), as its output is the file. The new item takes the file as an import does
  (`upstream_items.new_pinned_item`), and a pin of its own.
- An item to retire, by its ID: a few-shot example, ontology module, shapes graph or
  derivation rule, which the change set removes, with its pin if it has one. Its versions
  stay in the project's history. A guide or a skill is retired through its lifecycle
  (process items are never removed, lifecycle.py), not here.

Pure: the lines and the rules. Reading the files and the entries is the caller's.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, NoReturn

from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId

if TYPE_CHECKING:
    from pydantic import JsonValue

ADDED_KINDS: Final = {
    "module": ProjectItemKind.ONTOLOGY_MODULE,
    "shapes": ProjectItemKind.SHAPES,
    "rule": ProjectItemKind.DERIVATION_RULE,
    "guide": ProjectItemKind.ARTIFACT,
    "example": ProjectItemKind.FEW_SHOT_EXAMPLE,
}
"""The word a line names a kind by, and the kind of the item it makes."""

RETIRED_KINDS: Final = (
    ProjectItemKind.FEW_SHOT_EXAMPLE,
    ProjectItemKind.ONTOLOGY_MODULE,
    ProjectItemKind.SHAPES,
    ProjectItemKind.DERIVATION_RULE,
)
"""The kinds an import may remove: project items without a lifecycle."""

ADDED_INPUT: Final = "add"
RETIRED_INPUT: Final = "retire"
_ADDED_LINE: Final = re.compile(
    r"(?P<path>\S+)\s+as\s+(?P<kind>[a-z]+)(?:\s+for\s+(?P<entry>\S(?:.*\S)?))?",
    re.IGNORECASE,
)
_PATH: Final = re.compile(r"[A-Za-z0-9_.@+-]+(/[A-Za-z0-9_.@+-]+){0,19}")


@dataclass(frozen=True, slots=True)
class AddedFile:
    path: str
    kind: ProjectItemKind
    entry: str | None
    """The corpus entry an example's input is, by its key; `None` for any other kind."""


@dataclass(frozen=True, slots=True)
class PinChanges:
    added: tuple[AddedFile, ...] = ()
    retired: tuple[ItemId, ...] = ()

    def __bool__(self) -> bool:
        return bool(self.added or self.retired)

    def key_part(self) -> JsonValue:
        """What `follow_key` adds for these changes: an import that adds or retires other
        items is a change set of its own."""
        added: list[JsonValue] = [[file.path, file.kind.value, file.entry] for file in self.added]
        retired: list[JsonValue] = [*sorted(str(item) for item in self.retired)]
        return {"added": added, "retired": retired}


NO_PIN_CHANGES: Final = PinChanges()


def pin_changes(added: str, retired: str) -> PinChanges:
    """The changes the two inputs' lines name, in their order; blank lines are skipped.
    `INVALID_VALUE` naming the input and the line it can't read."""
    files = tuple(_added_file(line) for line in _lines(added))
    paths = [file.path for file in files]
    if len(set(paths)) != len(paths):
        _refuse(ADDED_INPUT, "Each file is pinned once: a path is named twice.")
    items = tuple(dict.fromkeys(_retired_item(line) for line in _lines(retired)))
    return PinChanges(added=files, retired=items)


def _added_file(line: str) -> AddedFile:
    match = _ADDED_LINE.fullmatch(line)
    words = ", ".join(ADDED_KINDS)
    if match is None:
        _refuse(
            ADDED_INPUT, f"Write each file as '<path> as <kind>', a kind one of {words}: {line}"
        )
    path, word, entry = match.group("path").strip("/"), match.group("kind").lower(), match["entry"]
    kind = ADDED_KINDS.get(word)
    if kind is None:
        _refuse(ADDED_INPUT, f"'{word}' is no kind a file is pinned as; one of {words}: {line}")
    if _PATH.fullmatch(path) is None or ".." in path.split("/"):
        _refuse(ADDED_INPUT, f"A file is a plain path in the repository, such as src/x.ttl: {line}")
    if (kind is ProjectItemKind.FEW_SHOT_EXAMPLE) != (entry is not None):
        _refuse(
            ADDED_INPUT,
            "An example names the corpus entry its input is ('<path> as example for <entry "
            f"key>'); no other kind does: {line}",
        )
    return AddedFile(path=path, kind=kind, entry=entry)


def _retired_item(line: str) -> ItemId:
    try:
        return ItemId.parse(line)
    except (DmwError, ValueError):
        _refuse(RETIRED_INPUT, f"Name each item to retire by its ID: {line}")


def _lines(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines() if line.strip()]


def _refuse(field: str, message: str) -> NoReturn:
    raise DmwError(ErrorCode.INVALID_VALUE, message, details={"field": field})
