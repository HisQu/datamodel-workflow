"""Derive the RG seed's process items from MVP 1's, then keep every definition of the seed
canonical and pinned to current versions.

Run from `server/`:

    uv run python seed/rg/derive.py           # rewrite files in place
    uv run python seed/rg/derive.py --check   # report only; exit 1 if anything is off

`derivation.toml` names the copied files and the RG ID of every MVP 1 item ID they
mention. The copies are MVP 1's generic definitions with RG IDs, so they bind RG's items
(label list, guideline, abbreviation table, modelling conventions); nothing else changes.
They are written to `items/`; RG's own items sit next to them in `items/` and in
`rg-derived/items/` (RG text, see rg-derived/README.md). Both folders load as one layer
(`seed.json`), so pins may cross between them.

A pin is `<item id>@<blob id>`, the Git blob ID of the pinned file; the server stores
every definition in one canonical byte form (the rules of `seed/processes/repin.py`).
Pinning repeats until nothing changes, because a new prompt version changes the step that
pins it, which changes the Workflow that pins the step.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import tomllib
from dataclasses import dataclass, fields
from importlib.resources import files
from pathlib import Path
from typing import Final

from dmw.content.process.definition_files import (
    DefinitionLimits,
    parse_definition,
    serialise_definition,
)
from dmw.kernel.errors import DmwError

SEED_DIRECTORY: Final = Path(__file__).resolve().parent
DERIVATION_FILE: Final = SEED_DIRECTORY / "derivation.toml"
PROVENANCE_FILE: Final = SEED_DIRECTORY / "derived-items.json"
"""Written by this script: each copy with the MVP 1 item version it is derived from, since
only artifacts can name a source in the item itself (`derived_from`), and that must
resolve in the project."""
LAYER_DIRECTORIES: Final = (SEED_DIRECTORY / "items", SEED_DIRECTORY / "rg-derived" / "items")
"""The directories of the seed's one layer (seed.json)."""
DEFINITION_DIRECTORIES: Final = (
    "prompts",
    "label-lists",
    "steps",
    "workflows",
    "tools",
    "skills",
    "artifacts",
)
ITEM_ID: Final = r"[0-9a-f]{8}-[0-9a-f]{4}-7[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}"
PIN: Final = re.compile(rf"(?P<item>{ITEM_ID})@(?P<blob>[0-9a-f]{{40}})")
ANY_ITEM_ID: Final = re.compile(ITEM_ID)
DECLARED_ITEM_ID: Final = re.compile(rf"item_id\W+(?P<item>{ITEM_ID})")
_CONTENT_DEFAULTS: Final = tomllib.loads(
    files("dmw.kernel").joinpath("configuration_defaults.toml").read_text(encoding="utf-8")
)["content"]
LIMITS: Final = DefinitionLimits(
    **{field.name: _CONTENT_DEFAULTS[field.name] for field in fields(DefinitionLimits)}
)
MAXIMUM_ROUNDS: Final = 10


class SeedFileInvalidError(Exception):
    """A seed file or the derivation is not valid; the message names it."""


@dataclass(frozen=True, slots=True)
class Derivation:
    source: Path
    copied: tuple[str, ...]
    item_ids: dict[str, str]


def read_derivation() -> Derivation:
    value = tomllib.loads(DERIVATION_FILE.read_text(encoding="utf-8"))
    return Derivation(
        source=(SEED_DIRECTORY / value["source"]).resolve(),
        copied=tuple(value["copied"]),
        item_ids=dict(value["item_ids"]),
    )


def git_blob_id(content: bytes) -> str:
    """The Git (SHA-1) blob ID of a file's bytes: what a `VersionRef` names."""
    return hashlib.sha1(b"blob %d\0" % len(content) + content, usedforsecurity=False).hexdigest()


def derived_copy(derivation: Derivation, relative: str) -> bytes:
    """MVP 1's file with RG item IDs, before canonicalising and repinning;
    `SeedFileInvalidError` if it names an item ID the map lacks."""
    text = (derivation.source / relative).read_text(encoding="utf-8")
    unmapped = sorted(set(ANY_ITEM_ID.findall(text)) - derivation.item_ids.keys())
    if unmapped:
        message = f"{relative}: no RG ID for {', '.join(unmapped)} in derivation.toml"
        raise SeedFileInvalidError(message)
    return ANY_ITEM_ID.sub(lambda match: derivation.item_ids[match.group(0)], text).encode()


def definition_files() -> list[Path]:
    return sorted(
        path
        for layer in LAYER_DIRECTORIES
        for directory in DEFINITION_DIRECTORIES
        for path in (layer / directory).glob("*")
        if path.is_file()
    )


def declared_item_id(path: Path, content: bytes) -> str:
    match = DECLARED_ITEM_ID.search(content.decode())
    if match is None:
        message = f"{_shown(path)}: no item_id in the file"
        raise SeedFileInvalidError(message)
    return match.group("item")


def canonical(path: Path, content: bytes, versions: dict[str, str]) -> bytes:
    """`content` in canonical form, with every pin to a seed item at its current version."""

    def current(match: re.Match[str]) -> str:
        return f"{match.group('item')}@{versions.get(match.group('item'), match.group('blob'))}"

    pinned = PIN.sub(current, content.decode()).encode()
    try:
        stored = parse_definition(pinned)
        return serialise_definition(stored.item_id, stored.content, LIMITS)
    except DmwError as error:
        message = f"{_shown(path)}: {error.message} {error.details}"
        raise SeedFileInvalidError(message) from error


def planned_contents(derivation: Derivation) -> dict[Path, bytes]:
    """Every definition file as it should be: copies derived afresh, then all pinned until
    the pins settle."""
    contents = {path: path.read_bytes() for path in definition_files()}
    for relative in derivation.copied:
        contents[LAYER_DIRECTORIES[0] / relative] = derived_copy(derivation, relative)
    for _ in range(MAXIMUM_ROUNDS):
        versions = {
            declared_item_id(path, content): git_blob_id(content)
            for path, content in contents.items()
        }
        rewritten = {path: canonical(path, content, versions) for path, content in contents.items()}
        if rewritten == contents:
            return contents
        contents = rewritten
    message = "pins did not settle; is there a pin cycle?"
    raise SeedFileInvalidError(message)


def provenance(derivation: Derivation, contents: dict[Path, bytes]) -> bytes:
    """`derived-items.json`: per copy, its RG version and the MVP 1 version it comes from."""
    entries = []
    for relative in derivation.copied:
        source = (derivation.source / relative).read_bytes()
        copy = contents[LAYER_DIRECTORIES[0] / relative]
        entries.append(
            {
                "file": f"items/{relative}",
                "rg_version": f"{declared_item_id(Path(relative), copy)}@{git_blob_id(copy)}",
                "derived_from": f"{declared_item_id(Path(relative), source)}@{git_blob_id(source)}",
                "derived_from_file": f"seed/processes/items/{relative}",
            }
        )
    value = {
        "about": "Generated by derive.py: the RG seed's copies of MVP 1's generic process "
        "items, unchanged apart from item IDs and pins.",
        "items": entries,
    }
    return json.dumps(value, indent=2).encode() + b"\n"


def _shown(path: Path) -> str:
    return path.relative_to(SEED_DIRECTORY).as_posix() if path.is_absolute() else path.as_posix()


def main() -> int:
    parser = argparse.ArgumentParser(description="Derive, canonicalise and repin the RG seed.")
    parser.add_argument("--check", action="store_true", help="report only, change nothing")
    arguments = parser.parse_args()
    try:
        derivation = read_derivation()
        planned = planned_contents(derivation)
        planned[PROVENANCE_FILE] = provenance(derivation, planned)
    except SeedFileInvalidError as error:
        sys.stdout.write(f"{error}\n")
        return 1
    differing = [
        path
        for path, content in planned.items()
        if not path.is_file() or path.read_bytes() != content
    ]
    for path in differing:
        if arguments.check:
            sys.stdout.write(
                f"not derived, canonical or pinned to current versions: {_shown(path)}\n"
            )
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(planned[path])
            sys.stdout.write(f"wrote {_shown(path)}\n")
    return 1 if arguments.check and differing else 0


if __name__ == "__main__":
    sys.exit(main())
