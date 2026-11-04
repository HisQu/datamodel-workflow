"""Keep the library seed's process definitions canonical and pinned to each other's current
versions, and its starter *Segmentation rules* the converter's defaults.

Run from `server/`:

    uv run python seed/library/repin.py           # rewrite files in place
    uv run python seed/library/repin.py --check   # report only; exit 1 if anything is off

The rules are those of MVP 1's seed (`seed/processes/repin.py`, whose functions this
reuses): a pin is `<item id>@<blob id>`, the Git blob ID of the pinned item's file, and the
server stores every definition in one canonical byte form. It repeats until nothing
changes, because a new prompt version changes the step that pins it, which changes the
Workflow that pins the step. The history (`history/`) is recorded and never rewritten; it
keeps every version a Run may have pinned.

It also writes the starter artifact *Segmentation rules* from the converter's
`tools/text-corpus/dmw_text_corpus/default_rules.json`, so the rules a new project's copy
starts from and the converter's own defaults are one set. A project seed that pins the
library (`seed/text-corpus/repin.py`) runs the same steps on its own folder.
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
    from collections.abc import Mapping
    from types import ModuleType

SEED_DIRECTORY: Final = Path(__file__).resolve().parent
ITEMS_DIRECTORY: Final = SEED_DIRECTORY / "items"
CONVERTER_RULES_FILE: Final = (
    SEED_DIRECTORY.parents[2] / "tools" / "text-corpus" / "dmw_text_corpus" / "default_rules.json"
)
STARTER_RULES_FILE: Final = ITEMS_DIRECTORY / "artifacts" / "segmentation-rules.json"
STARTER_RULES_ITEM_ID: Final = "01a17ad1-2147-702e-a8c0-f15bf4b9616f"
STARTER_RULES_DESCRIPTION: Final = (
    "How imported text documents are cut into segments: Markdown headings of levels 1 to 3, "
    "then paragraphs."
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


def segmentation_rules_artifact(item_id: str, description: str) -> bytes:
    """An artifact *Segmentation rules* (`dmw-text-segmentation/1`) holding the converter's
    default rules, in the server's canonical form."""
    content = json.loads(CONVERTER_RULES_FILE.read_text(encoding="utf-8"))
    stored = REPIN.parse_definition(
        compact_json_text(
            {
                "content": content,
                "derived_from": [],
                "description": description,
                "format": "dmw-artifact/1",
                "item_id": item_id,
                "media_type": "application/json",
                "name": "Segmentation rules",
                "schema": "dmw-text-segmentation/1",
            }
        ).encode()
    )
    return serialise_definition(stored.item_id, stored.content, REPIN.LIMITS)


def problems_after_one_round(
    seed_directory: Path,
    generated: Mapping[Path, bytes],
    *,
    write: bool,
) -> list[str]:
    """One pass over `seed_directory`; the files that are not canonical, not pinned to
    current versions, or not the `generated` content written for them. With `write`, those
    are rewritten."""
    problems: list[str] = []
    for path, content in generated.items():
        if not path.is_file() or path.read_bytes() != content:
            problems.append(path.relative_to(seed_directory).as_posix())
            if write:
                path.write_bytes(content)
    files = REPIN.definition_files(seed_directory / "items")
    versions = {
        REPIN.declared_item_id(path): REPIN.git_blob_id(path.read_bytes()) for path in files
    }
    for path in files:
        content = path.read_bytes()
        try:
            result = REPIN.canonical(REPIN.repinned(content, versions))
        except DmwError as error:
            relative = path.relative_to(seed_directory).as_posix()
            message = f"{relative}: {error.message} {error.details}"
            raise REPIN.SeedFileInvalidError(message) from error
        if result != content:
            problems.append(path.relative_to(seed_directory).as_posix())
            if write:
                path.write_bytes(result)
    return problems


def repin_seed(
    seed_directory: Path,
    generated: Mapping[Path, bytes],
    description: str,
) -> int:
    """The command line of a seed's `repin.py`: check or rewrite `seed_directory`."""
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--check", action="store_true", help="report only, change nothing")
    arguments = parser.parse_args()
    try:
        if arguments.check:
            problems = problems_after_one_round(seed_directory, generated, write=False)
            for problem in problems:
                sys.stdout.write(f"not canonical or not pinned to current versions: {problem}\n")
            return 1 if problems else 0
        for _ in range(MAXIMUM_ROUNDS):
            changed = problems_after_one_round(seed_directory, generated, write=True)
            for path in changed:
                sys.stdout.write(f"rewrote {path}\n")
            if not changed:
                return 0
    except REPIN.SeedFileInvalidError as error:
        sys.stderr.write(f"{error}\n")
        return 1
    sys.stderr.write(f"Pins did not settle after {MAXIMUM_ROUNDS} rounds.\n")
    return 1


def main() -> int:
    starter = segmentation_rules_artifact(STARTER_RULES_ITEM_ID, STARTER_RULES_DESCRIPTION)
    return repin_seed(
        SEED_DIRECTORY,
        {STARTER_RULES_FILE: starter},
        "Canonicalise and repin the library seed.",
    )


if __name__ == "__main__":
    sys.exit(main())
