"""Keep the text-corpus seed's process definitions canonical and pinned to each other's
current versions, and its segmentation rules the converter's defaults.

Run from `server/`:

    uv run python seed/text-corpus/repin.py           # rewrite files in place
    uv run python seed/text-corpus/repin.py --check   # report only; exit 1 if anything is off

The rules are those of MVP 1's seed (`seed/processes/repin.py`, whose functions this
reuses): a pin is `<item id>@<blob id>`, the Git blob ID of the pinned item's file, and the
server stores every definition in one canonical byte form. The script repeats until
nothing changes, because a new prompt version changes the step that pins it, which
changes the Workflow that pins the step.

It also writes the artifact *Segmentation rules* from the converter's
`tools/text-corpus/dmw_text_corpus/default_rules.json`, so the reviewed rules the "Ingest
text documents" Workflow starts with and the converter's own defaults are one set.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw.content.process.definition_files import serialise_definition
from dmw.kernel.errors import DmwError
from dmw.kernel.json_forms import compact_json_text

if TYPE_CHECKING:
    from types import ModuleType

SEED_DIRECTORY: Final = Path(__file__).resolve().parent
ITEMS_DIRECTORY: Final = SEED_DIRECTORY / "items"
RULES_FILE: Final = (
    SEED_DIRECTORY.parents[2] / "tools" / "text-corpus" / "dmw_text_corpus" / "default_rules.json"
)
RULES_ARTIFACT: Final = ITEMS_DIRECTORY / "artifacts" / "segmentation-rules.json"
RULES_ITEM_ID: Final = "01a157fb-c0ac-7c30-995f-0ec72669a809"
RULES_DESCRIPTION: Final = (
    "The reviewed rules by which the converter cuts text documents into segments, starting "
    "from its defaults."
)
"""One sentence of at most 200 characters (process shape PS-1)."""
MAXIMUM_ROUNDS: Final = 10


def _mvp_1_repin() -> ModuleType:
    """MVP 1's repin module: its pin, canonical-form and blob functions."""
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


def rules_artifact() -> bytes:
    """The artifact file *Segmentation rules*, holding the converter's default rules."""
    content = json.loads(RULES_FILE.read_text(encoding="utf-8"))
    stored = REPIN.parse_definition(
        compact_json_text(
            {
                "content": content,
                "derived_from": [],
                "description": RULES_DESCRIPTION,
                "format": "dmw-artifact/1",
                "item_id": RULES_ITEM_ID,
                "media_type": "application/json",
                "name": "Segmentation rules",
                "schema": "dmw-text-segmentation/1",
            }
        ).encode()
    )
    return serialise_definition(stored.item_id, stored.content, REPIN.LIMITS)


def definition_files() -> list[Path]:
    return REPIN.definition_files(ITEMS_DIRECTORY)


def problems_after_one_round(*, write: bool) -> list[str]:
    """One pass; the files that are not canonical, not pinned to current versions, or (the
    rules artifact) not the converter's defaults. With `write`, those are rewritten."""
    problems: list[str] = []
    artifact = rules_artifact()
    if not RULES_ARTIFACT.is_file() or RULES_ARTIFACT.read_bytes() != artifact:
        problems.append(RULES_ARTIFACT.relative_to(SEED_DIRECTORY).as_posix())
        if write:
            RULES_ARTIFACT.write_bytes(artifact)
    files = definition_files()
    versions = {
        REPIN.declared_item_id(path): REPIN.git_blob_id(path.read_bytes()) for path in files
    }
    for path in files:
        content = path.read_bytes()
        try:
            result = REPIN.canonical(REPIN.repinned(content, versions))
        except DmwError as error:
            relative = path.relative_to(SEED_DIRECTORY).as_posix()
            message = f"{relative}: {error.message} {error.details}"
            raise REPIN.SeedFileInvalidError(message) from error
        if result != content:
            problems.append(path.relative_to(SEED_DIRECTORY).as_posix())
            if write:
                path.write_bytes(result)
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description="Canonicalise and repin the text-corpus seed.")
    parser.add_argument("--check", action="store_true", help="report only, change nothing")
    arguments = parser.parse_args()
    try:
        if arguments.check:
            problems = problems_after_one_round(write=False)
            for problem in problems:
                sys.stdout.write(f"not canonical or not pinned to current versions: {problem}\n")
            return 1 if problems else 0
        for _ in range(MAXIMUM_ROUNDS):
            changed = problems_after_one_round(write=True)
            for path in changed:
                sys.stdout.write(f"rewrote {path}\n")
            if not changed:
                return 0
    except REPIN.SeedFileInvalidError as error:
        sys.stdout.write(f"{error}\n")
        return 1
    sys.stdout.write("pins did not settle; is there a pin cycle?\n")
    return 1


if __name__ == "__main__":
    sys.exit(main())
