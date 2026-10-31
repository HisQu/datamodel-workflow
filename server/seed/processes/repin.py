"""Keep the seed's process definitions canonical and pinned to each other's current versions.

Run from `server/`:

    uv run python seed/processes/repin.py           # rewrite files in place
    uv run python seed/processes/repin.py --check   # report only; exit 1 if anything is off

A pin is `<item id>@<blob id>`: the Git blob ID of the pinned item's file (kernel refs).
The server stores every definition in one canonical byte form, so a seed file pins the
right version only if both files are canonical. This script therefore

1. rewrites each definition under `items/` in DMW's canonical form (the server's own
   parse and serialise functions), and
2. points every pin at the current file with that item ID,

and repeats until nothing changes, because a new prompt version changes the step that
pins it, which changes the Workflow that pins the step.

The pins are the ones the server reads in a definition (`definition_references`), never a
text that only looks like one (C1-01). Every one moves, lineage included: in the shipped
library, a Workflow or step that is derived from another one records the other's new version
when it gets its own (K2, built provisionally, awaiting acceptance); the versions already
released keep theirs. A declared default is read against the shipped core's data types: no
seed ontology module makes a class an item.

Files under `upcoming/` (wave 2) are pinned the same way. The server cannot parse some of
them yet (their Python tools come with later work packages); those hold no pin, so this
script leaves their bytes alone; `just check-json-layout` keeps their JSON in the readable
layout, which is the form the server writes (D-4).
"""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
import tomllib
from dataclasses import fields
from importlib.resources import files
from pathlib import Path
from typing import Final

from dmw.content.process import definition_references
from dmw.content.process.datatypes.type_model import core_types
from dmw.content.process.definition_files import (
    DefinitionLimits,
    parse_definition,
    serialise_definition,
)
from dmw.content.process.definition_references import ReferencePurpose
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import VersionRef

SEED_DIRECTORY: Final = Path(__file__).resolve().parent
CURRENT_DIRECTORY: Final = SEED_DIRECTORY / "items"
UPCOMING_DIRECTORY: Final = SEED_DIRECTORY / "upcoming"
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
DECLARED_ITEM_ID: Final = re.compile(rf"item_id\W+(?P<item>{ITEM_ID})")
"""The first `item_id` of a file, in any of the formats' headers."""
_CONTENT_DEFAULTS: Final = tomllib.loads(
    files("dmw.kernel").joinpath("configuration_defaults.toml").read_text(encoding="utf-8")
)["content"]
LIMITS: Final = DefinitionLimits(
    **{field.name: _CONTENT_DEFAULTS[field.name] for field in fields(DefinitionLimits)}
)
"""The shipped `[content]` defaults, as the server applies them."""
MAXIMUM_ROUNDS: Final = 10


class SeedFileInvalidError(Exception):
    """A seed file is not a valid definition; the message names it and its problems."""


def git_blob_id(content: bytes) -> str:
    """The Git (SHA-1) blob ID of a file's bytes: what a `VersionRef` names."""
    return hashlib.sha1(b"blob %d\0" % len(content) + content, usedforsecurity=False).hexdigest()


def definition_files(root: Path) -> list[Path]:
    return sorted(
        path
        for directory in DEFINITION_DIRECTORIES
        for path in (root / directory).glob("*")
        if path.is_file()
    )


def seed_definition_files() -> list[Path]:
    return definition_files(CURRENT_DIRECTORY) + definition_files(UPCOMING_DIRECTORY)


def declared_item_id(path: Path) -> str:
    match = DECLARED_ITEM_ID.search(path.read_text(encoding="utf-8"))
    if match is None:
        message = f"{path.relative_to(SEED_DIRECTORY)}: no item_id in the file"
        raise SeedFileInvalidError(message)
    return match.group("item")


def current_versions() -> dict[str, str]:
    """Item ID → blob ID of each seed definition."""
    return {
        declared_item_id(path): git_blob_id(path.read_bytes()) for path in seed_definition_files()
    }


def canonical(content: bytes) -> bytes:
    stored = parse_definition(content)
    return serialise_definition(stored.item_id, stored.content, LIMITS)


def repinned(content: bytes, versions: dict[str, str]) -> bytes:
    """`content` with every pin to a seed item pointing at that item's current version, in
    canonical form where one moves; a file the server cannot parse keeps its bytes."""
    try:
        stored = parse_definition(content)
    except DmwError:
        return content
    types = core_types()
    pins: dict[str, str] = {}
    for _path, text in definition_references.structured_references(
        stored.content, {}, purpose=ReferencePurpose.EVERY, types=types
    ):
        pin = VersionRef.parse(text)
        current = versions.get(str(pin.item_id), str(pin.version))
        if current != str(pin.version):
            pins[text] = f"{pin.item_id}@{current}"
    if not pins:
        return content
    moved = definition_references.repinned(
        stored.content, pins, purpose=ReferencePurpose.EVERY, types=types
    )
    return serialise_definition(stored.item_id, moved, LIMITS)


def fixed(path: Path, content: bytes, versions: dict[str, str]) -> bytes:
    pinned = repinned(content, versions)
    try:
        return canonical(pinned)
    except DmwError as error:
        if path.is_relative_to(UPCOMING_DIRECTORY):
            return pinned
        raise SeedFileInvalidError(_invalid_message(path, error)) from error


def problems_after_one_round(*, write: bool) -> list[str]:
    """One pass over every definition; the files that are not canonical or not pinned to
    current versions. With `write`, those files are rewritten."""
    versions = current_versions()
    problems: list[str] = []
    for path in seed_definition_files():
        content = path.read_bytes()
        result = fixed(path, content, versions)
        if result != content:
            problems.append(path.relative_to(SEED_DIRECTORY).as_posix())
            if write:
                path.write_bytes(result)
    return problems


def _invalid_message(path: Path, error: DmwError) -> str:
    problems = error.details.get("problems") if isinstance(error.details, dict) else None
    listed = "; ".join(str(problem) for problem in problems) if isinstance(problems, list) else ""
    cause = f" ({error.__cause__})" if error.__cause__ is not None and not listed else ""
    return f"{path.relative_to(SEED_DIRECTORY).as_posix()}: {error.message} {listed}{cause}".strip()


def main() -> int:
    parser = argparse.ArgumentParser(description="Canonicalise and repin the seed processes.")
    parser.add_argument("--check", action="store_true", help="report only, change nothing")
    arguments = parser.parse_args()
    try:
        return _check() if arguments.check else _repin()
    except SeedFileInvalidError as error:
        sys.stdout.write(f"{error}\n")
        return 1


def _check() -> int:
    problems = problems_after_one_round(write=False)
    for problem in problems:
        sys.stdout.write(f"not canonical or not pinned to current versions: {problem}\n")
    return 1 if problems else 0


def _repin() -> int:
    for _ in range(MAXIMUM_ROUNDS):
        changed = problems_after_one_round(write=True)
        for path in changed:
            sys.stdout.write(f"rewrote {path}\n")
        if not changed:
            return 0
    sys.stdout.write("pins did not settle; is there a pin cycle?\n")
    return 1


if __name__ == "__main__":
    sys.exit(main())
