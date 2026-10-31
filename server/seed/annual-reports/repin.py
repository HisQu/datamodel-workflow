"""Keep the annual-reports seed's process definitions canonical and pinned to each other's
current versions.

Run from `server/`:

    uv run python seed/annual-reports/repin.py           # rewrite files in place
    uv run python seed/annual-reports/repin.py --check   # report only; exit 1 if anything is off

The rules are those of MVP 1's seed (`seed/processes/repin.py`, whose pin reading this
reuses): a pin is `<item id>@<blob id>`, the Git blob ID of the pinned item's file, as the
server reads it in a definition, and the server stores every definition in one canonical
byte form. This seed has two layers:

- `items/`, the starter project, pins only starter items;
- `prepared/`, what the demo makes live, loaded on top of the starter as a fallback. It
  may replace a starter item with a new version (same item ID), and its pins name the
  version that is current once both layers are loaded.

The script repeats until nothing changes, because a new prompt version changes the step
that pins it, which changes the Workflow that pins the step.

It also writes the artifact *Annual report sources* from the converter's
`tools/annual-reports/reports.toml`, so the reviewed source list the "Ingest a report"
Workflow reads and the converter's own list are one list.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import re
import sys
import tomllib
from dataclasses import fields
from importlib.resources import files
from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw.content.process.definition_files import (
    DefinitionLimits,
    parse_definition,
    serialise_definition,
)
from dmw.kernel.errors import DmwError
from dmw.kernel.json_forms import compact_json_text

if TYPE_CHECKING:
    from types import ModuleType

SEED_DIRECTORY: Final = Path(__file__).resolve().parent
STARTER_DIRECTORY: Final = SEED_DIRECTORY / "items"
PREPARED_DIRECTORY: Final = SEED_DIRECTORY / "prepared"
LAYERS: Final = (STARTER_DIRECTORY, PREPARED_DIRECTORY)
"""In loading order: a later layer's item replaces an earlier one with the same ID."""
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
REPORTS_FILE: Final = SEED_DIRECTORY.parents[2] / "tools" / "annual-reports" / "reports.toml"
SOURCE_LIST_ARTIFACT: Final = STARTER_DIRECTORY / "artifacts" / "annual-report-sources.json"
SOURCE_LIST_DESCRIPTION: Final = (
    "The corpus's annual reports and how the converter cuts each into chapter documents, "
    "generated from reports.toml."
)
"""One sentence of at most 200 characters (process shape PS-1)."""
SOURCE_LIST_ITEM_ID: Final = "01a154bc-e3a7-75d5-ab6d-330955333a46"


def _mvp_1_repin() -> ModuleType:
    """MVP 1's repin module, whose pin reading this seed's is."""
    specification = importlib.util.spec_from_file_location(
        "mvp_1_repin", SEED_DIRECTORY.parent / "processes" / "repin.py"
    )
    if specification is None or specification.loader is None:
        message = "seed/processes/repin.py is missing"
        raise FileNotFoundError(message)
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


REPIN: Final = _mvp_1_repin()


class SeedFileInvalidError(Exception):
    """A seed file is not a valid definition; the message names it and its problems."""


def git_blob_id(content: bytes) -> str:
    """The Git (SHA-1) blob ID of a file's bytes: what a `VersionRef` names."""
    return hashlib.sha1(b"blob %d\0" % len(content) + content, usedforsecurity=False).hexdigest()


def definition_files(layer: Path) -> list[Path]:
    return sorted(
        path
        for directory in DEFINITION_DIRECTORIES
        for path in (layer / directory).glob("*")
        if path.is_file()
    )


def declared_item_id(path: Path) -> str:
    match = DECLARED_ITEM_ID.search(path.read_text(encoding="utf-8"))
    if match is None:
        message = f"{path.relative_to(SEED_DIRECTORY).as_posix()}: no item_id in the file"
        raise SeedFileInvalidError(message)
    return match.group("item")


def versions_seen_from(layer: Path) -> dict[str, str]:
    """Item ID → blob ID of each definition current when `layer` and the layers before it
    are loaded."""
    versions: dict[str, str] = {}
    for loaded in LAYERS[: LAYERS.index(layer) + 1]:
        versions |= {
            declared_item_id(path): git_blob_id(path.read_bytes())
            for path in definition_files(loaded)
        }
    return versions


def fixed(path: Path, content: bytes, versions: dict[str, str]) -> bytes:
    """`content` in canonical form, with every pin to a seed item at its current version."""
    pinned = REPIN.repinned(content, versions)
    try:
        stored = parse_definition(pinned)
        return serialise_definition(stored.item_id, stored.content, LIMITS)
    except DmwError as error:
        raise SeedFileInvalidError(_invalid_message(path, error)) from error


def source_list_artifact() -> bytes:
    """The artifact *Annual report sources*: reports.toml as JSON, in canonical form."""
    value = tomllib.loads(REPORTS_FILE.read_text(encoding="utf-8"))
    draft = {
        "content": value,
        "derived_from": [],
        "description": SOURCE_LIST_DESCRIPTION,
        "format": "dmw-artifact/1",
        "item_id": SOURCE_LIST_ITEM_ID,
        "media_type": "application/json",
        "name": "Annual report sources",
        "schema": "dmw-annual-reports/1",
    }
    stored = parse_definition(compact_json_text(draft).encode())
    return serialise_definition(stored.item_id, stored.content, LIMITS)


def source_list_problems(*, write: bool) -> list[str]:
    """The source list artifact, if it is not reports.toml's current form."""
    expected = source_list_artifact()
    current = SOURCE_LIST_ARTIFACT.read_bytes() if SOURCE_LIST_ARTIFACT.is_file() else b""
    if current == expected:
        return []
    if write:
        SOURCE_LIST_ARTIFACT.write_bytes(expected)
    return [SOURCE_LIST_ARTIFACT.relative_to(SEED_DIRECTORY).as_posix()]


def problems_after_one_round(*, write: bool) -> list[str]:
    """One pass over every definition; the files that are not canonical or not pinned to
    current versions. With `write`, those files are rewritten."""
    problems: list[str] = []
    for layer in LAYERS:
        versions = versions_seen_from(layer)
        for path in definition_files(layer):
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
    parser = argparse.ArgumentParser(description="Canonicalise and repin the annual-reports seed.")
    parser.add_argument("--check", action="store_true", help="report only, change nothing")
    arguments = parser.parse_args()
    try:
        return _check() if arguments.check else _repin()
    except SeedFileInvalidError as error:
        sys.stdout.write(f"{error}\n")
        return 1


def _check() -> int:
    problems = source_list_problems(write=False) + problems_after_one_round(write=False)
    for problem in problems:
        sys.stdout.write(f"not canonical or not pinned to current versions: {problem}\n")
    return 1 if problems else 0


def _repin() -> int:
    for path in source_list_problems(write=True):
        sys.stdout.write(f"rewrote {path}\n")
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
