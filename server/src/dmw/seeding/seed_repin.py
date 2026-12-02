"""`dmw-seed-repin`: keep a seed's process definitions canonical and pinned to each other's
current versions (`just seed-repin <seed>`).

    uv run dmw-seed-repin --seed seed/library           # rewrite files in place
    uv run dmw-seed-repin --seed seed/library --check   # report only; exit 1 if anything is off

A pin is `<item id>@<blob id>`: the Git blob ID of the pinned item's file (kernel refs). The
server stores every definition in one canonical byte form, so a seed file pins the right
version only if both files are canonical. The command therefore rewrites each definition in
that form (the server's own parse and serialise functions) and points every pin at the current
file with that item ID, and repeats until nothing changes, because a new prompt version changes
the step that pins it, which changes the Workflow that pins the step.

The pins are the ones the server reads in a definition (`structured_references`), never a text
that only looks like one (C1-01). Every one moves, lineage included (K2, built provisionally,
awaiting acceptance). A declared default is read against the shipped core's data types.

A seed's layers are `items/`, then `prepared/` (what a demo makes live on top, which may
replace a starter item) and `upcoming/` (a later wave): each layer's pins name the versions
current once it and the layers before it are loaded. `upcoming/` may hold definitions the
server cannot parse yet; those keep their bytes.

A seed's `repin.toml` names artifacts whose content is a converter's own file, so the two never
drift: each `[[generated]]` gives the `artifact` file, the file its `content_from` is read from
(JSON or TOML), both relative to the seed folder, and the artifact's `item_id`, `name`,
`schema` and `description`. The command writes the whole artifact before the pins, so a missing
or broken one is made again.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import tomllib
from dataclasses import fields
from importlib.resources import files
from pathlib import Path
from typing import TYPE_CHECKING, Final

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from dmw.content.public.definitions import (
    DefinitionLimits,
    ReferencePurpose,
    parse_definition,
    repinned,
    serialise_definition,
    structured_references,
)
from dmw.content.public.process import core_types
from dmw.kernel.errors import DmwError
from dmw.kernel.json_forms import compact_json_text
from dmw.kernel.refs import GitObjectId, VersionRef
from dmw.seeding.command import EXIT_CODE_FAILED
from dmw.seeding.failures import SeedingFailedError
from dmw.seeding.process_seed import (
    ITEM_DIRECTORY_KINDS,
    ITEMS_DIRECTORY,
    PREPARED_DIRECTORY,
    git_blob_id,
)

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from pydantic import JsonValue

UPCOMING_DIRECTORY: Final = "upcoming"
LAYERS: Final = (ITEMS_DIRECTORY, PREPARED_DIRECTORY, UPCOMING_DIRECTORY)
"""In loading order: a later layer's item replaces an earlier one with the same ID."""
UNPARSED_KEPT: Final = frozenset({UPCOMING_DIRECTORY})
"""Layers whose definitions the server may not parse yet; those keep their bytes."""
DEFINITION_DIRECTORIES: Final = tuple(
    folder for folder, kind in ITEM_DIRECTORY_KINDS.items() if kind.is_process_definition
)
REPIN_FILE: Final = "repin.toml"
MAXIMUM_ROUNDS: Final = 10
_ITEM_ID: Final = r"[0-9a-f]{8}-[0-9a-f]{4}-7[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}"
_DECLARED_ITEM_ID: Final = re.compile(rf"item_id\W+(?P<item>{_ITEM_ID})")
"""The first `item_id` of a file, in any of the formats' headers, parsed or not."""
_CONTENT_DEFAULTS: Final = tomllib.loads(
    files("dmw.kernel").joinpath("configuration_defaults.toml").read_text(encoding="utf-8")
)["content"]
LIMITS: Final = DefinitionLimits(
    **{field.name: _CONTENT_DEFAULTS[field.name] for field in fields(DefinitionLimits)}
)
"""The shipped `[content]` defaults, as the server applies them."""


class _GeneratedArtifact(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    artifact: Path
    content_from: Path
    item_id: str
    name: str
    schema_name: str = Field(alias="schema")
    description: str
    """One sentence of at most 200 characters (process shape PS-1)."""


class _RepinFile(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    generated: tuple[_GeneratedArtifact, ...] = ()


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Canonicalise a seed's process definitions and repin them."
    )
    parser.add_argument("--seed", type=Path, required=True, help="the seed folder")
    parser.add_argument("--check", action="store_true", help="report only, change nothing")
    options = parser.parse_args(arguments)
    try:
        if options.check:
            problems = seed_problems(options.seed)
            for problem in problems:
                sys.stdout.write(f"not canonical or not pinned to current versions: {problem}\n")
            return EXIT_CODE_FAILED if problems else 0
        for path in repin_seed(options.seed):
            sys.stdout.write(f"rewrote {path}\n")
    except SeedingFailedError as error:
        sys.stderr.write(f"{error.message}\n")
        return EXIT_CODE_FAILED
    return 0


def seed_problems(seed: Path) -> list[str]:
    """The seed's files that are not canonical, not pinned to current versions, or not their
    generated content, relative to the seed folder; nothing is written."""
    _require_seed_folder(seed)
    return _generated_round(seed, write=False) + _definitions_round(seed, write=False)


def repin_seed(seed: Path) -> list[str]:
    """Rewrite the seed until it has no problem; the files rewritten, in the order written.
    `SeedingFailedError` for an invalid file or pins that do not settle."""
    _require_seed_folder(seed)
    rewritten = _generated_round(seed, write=True)
    for _ in range(MAXIMUM_ROUNDS):
        changed = _definitions_round(seed, write=True)
        rewritten += changed
        if not changed:
            return rewritten
    message = f"Pins did not settle after {MAXIMUM_ROUNDS} rounds; is there a pin cycle?"
    raise SeedingFailedError(message)


def pins_moved(content: bytes, versions: Mapping[str, str]) -> bytes:
    """`content` with every pin to an item in `versions` (item ID → blob ID) at that version,
    in canonical form where one moves; a file the server cannot parse keeps its bytes."""
    try:
        stored = parse_definition(content)
    except DmwError:
        return content
    types = core_types()
    pins: dict[str, str] = {}
    for _path, text in structured_references(
        stored.content, {}, purpose=ReferencePurpose.EVERY, types=types
    ):
        pin = VersionRef.parse(text)
        current = versions.get(str(pin.item_id), str(pin.version))
        if current != str(pin.version):
            pins[text] = str(VersionRef(pin.item_id, GitObjectId.parse(current)))
    if not pins:
        return content
    moved = repinned(stored.content, pins, purpose=ReferencePurpose.EVERY, types=types)
    return serialise_definition(stored.item_id, moved, LIMITS)


def _definitions_round(seed: Path, *, write: bool) -> list[str]:
    problems: list[str] = []
    versions: dict[str, str] = {}
    for layer in LAYERS:
        layer_files = _definition_files(seed / layer)
        versions |= {
            _item_id_of(seed, path): git_blob_id(path.read_bytes()) for path in layer_files
        }
        for path in layer_files:
            content = path.read_bytes()
            result = _fixed(
                seed, path, pins_moved(content, versions), keep_unparsed=layer in UNPARSED_KEPT
            )
            if result != content:
                problems.append(_shown(seed, path))
                if write:
                    path.write_bytes(result)
    return problems


def _fixed(seed: Path, path: Path, content: bytes, *, keep_unparsed: bool) -> bytes:
    try:
        stored = parse_definition(content)
        return serialise_definition(stored.item_id, stored.content, LIMITS)
    except DmwError as error:
        if keep_unparsed:
            return content
        raise SeedingFailedError(_invalid_message(_shown(seed, path), error)) from error


def _generated_round(seed: Path, *, write: bool) -> list[str]:
    problems: list[str] = []
    for generated in _repin_file(seed).generated:
        path = seed / generated.artifact
        expected = _generated_artifact(seed, generated)
        if not path.is_file() or path.read_bytes() != expected:
            problems.append(_shown(seed, path))
            if write:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(expected)
    return problems


def _generated_artifact(seed: Path, generated: _GeneratedArtifact) -> bytes:
    """The artifact with the content of its source file, in canonical form."""
    path = seed / generated.artifact
    source = seed / generated.content_from
    try:
        text = source.read_text(encoding="utf-8")
        content = tomllib.loads(text) if source.suffix == ".toml" else json.loads(text)
        draft: dict[str, JsonValue] = {
            "content": content,
            "derived_from": [],
            "description": generated.description,
            "format": "dmw-artifact/1",
            "item_id": generated.item_id,
            "media_type": "application/json",
            "name": generated.name,
            "schema": generated.schema_name,
        }
        stored = parse_definition(compact_json_text(draft).encode())
    except (OSError, ValueError) as error:
        message = f"{_shown(seed, path)} cannot be generated from {generated.content_from}: {error}"
        raise SeedingFailedError(message) from error
    except DmwError as error:
        raise SeedingFailedError(_invalid_message(_shown(seed, path), error)) from error
    return serialise_definition(stored.item_id, stored.content, LIMITS)


def _repin_file(seed: Path) -> _RepinFile:
    path = seed / REPIN_FILE
    if not path.is_file():
        return _RepinFile()
    try:
        return _RepinFile.model_validate(tomllib.loads(path.read_text(encoding="utf-8")))
    except (tomllib.TOMLDecodeError, ValidationError) as error:
        message = f"{_shown(seed, path)} is no valid repin file: {error}"
        raise SeedingFailedError(message) from error


def _definition_files(layer: Path) -> list[Path]:
    return sorted(
        path
        for directory in DEFINITION_DIRECTORIES
        for path in (layer / directory).glob("*")
        if path.is_file()
    )


def _require_seed_folder(seed: Path) -> None:
    if not seed.is_dir():
        message = f"{seed} is no seed folder."
        raise SeedingFailedError(message)


def _item_id_of(seed: Path, path: Path) -> str:
    """The item ID the server reads in the file; for a file it cannot parse yet, the first
    `item_id` in its header."""
    try:
        return str(parse_definition(path.read_bytes()).item_id)
    except DmwError:
        pass
    match = _DECLARED_ITEM_ID.search(path.read_text(encoding="utf-8"))
    if match is None:
        message = f"{_shown(seed, path)}: no item_id in the file"
        raise SeedingFailedError(message)
    return match.group("item")


def _shown(seed: Path, path: Path) -> str:
    return path.relative_to(seed).as_posix()


def _invalid_message(shown: str, error: DmwError) -> str:
    problems = error.details.get("problems") if isinstance(error.details, dict) else None
    listed = "; ".join(str(problem) for problem in problems) if isinstance(problems, list) else ""
    cause = f" ({error.__cause__})" if error.__cause__ is not None and not listed else ""
    return f"{shown}: {error.message} {listed}{cause}".strip()
