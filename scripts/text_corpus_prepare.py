"""`just text-corpus-prepare <folder>`: what the connector needs to ingest your own text
documents (docs/demo/mvp2/own-corpus.md).

1. Builds the text converter's wheel into `.local/dmw/wheels/`, the folder
   `[tool_runtimes.python] find_links` names, so the reviewed tool can install it.
2. Copies the folder into `.local/dmw/workspace/text-corpus/<folder name>/`, inside the
   workspace a permission profile opens to reviewed tools. Files already there are
   overwritten; others are left.
3. Checks that `.local/dmw/connector.toml` has such a profile: `text-corpus`, or
   `annual-reports` from settings written before it existed.

Standard library only; uv does the building. Prints the path to give in "Choose the
documents".
"""

from __future__ import annotations

import argparse
import shutil
import sys
import tomllib
from pathlib import Path
from typing import Final

from local_setup import (
    CONNECTOR_CONFIGURATION_FILE,
    REPOSITORY_ROOT,
    WHEELS_DIRECTORY,
    WORKSPACE_DIRECTORY,
)
from mvp2_prepare import build_converter_wheel, say

CONVERTER_DIRECTORY: Final = REPOSITORY_ROOT / "tools" / "text-corpus"
CONVERTER_WHEELS: Final = "dmw_text_corpus-*.whl"
CORPORA_DIRECTORY: Final = WORKSPACE_DIRECTORY / "text-corpus"
PROFILES: Final = ("text-corpus", "annual-reports")
"""Profiles that open the workspace to reviewed tools, the generic one first."""


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Prepare your own text corpus for DMW.")
    parser.add_argument("folder", type=Path, help="A folder of TXT, MD, HTML, DOCX or PDF files.")
    parsed = parser.parse_args(arguments)
    source: Path = parsed.folder.resolve()
    if not source.is_dir():
        say(f"{source} is not a folder.")
        return 1
    profile = workspace_profile()
    if profile is None:
        say(f"{CONNECTOR_CONFIGURATION_FILE} has no profile that opens the workspace to tools.")
        say("Run `just configure-local` (or `just configure-local docker`) again, then this.")
        return 1
    say("1/2 Building the text converter's wheel...")
    wheel = build_converter_wheel(WHEELS_DIRECTORY, CONVERTER_DIRECTORY, CONVERTER_WHEELS)
    say(f"    {wheel.name} in {WHEELS_DIRECTORY}")
    say("2/2 Copying the documents into the workspace...")
    target = CORPORA_DIRECTORY / source.name
    copied, kept = copy_changed_files(source, target)
    say(f"    {copied} files copied, {kept} already there, in {target}")
    say("\nReady. Restart `just connector-run` if it runs, so it reads the settings again.")
    say(f"Under Go live, choose the permission profile '{profile}' for 'Ingest text documents'.")
    say(f"In 'Choose the documents', give: text-corpus/{source.name}")
    return 0


def copy_changed_files(source: Path, target: Path) -> tuple[int, int]:
    """Copy each file of `source` that `target` lacks or holds at another size or time;
    the numbers copied and kept."""
    copied = kept = 0
    for path in sorted(source.rglob("*")):
        if not path.is_file():
            continue
        destination = target / path.relative_to(source)
        status = path.stat()
        if destination.is_file():
            existing = destination.stat()
            same = (existing.st_size, int(existing.st_mtime)) == (
                status.st_size,
                int(status.st_mtime),
            )
            if same:
                kept += 1
                continue
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, destination)
        copied += 1
    return copied, kept


def workspace_profile() -> str | None:
    """The first of `PROFILES` the connector's settings have with the workspace opened."""
    if not CONNECTOR_CONFIGURATION_FILE.is_file():
        return None
    settings = tomllib.loads(CONNECTOR_CONFIGURATION_FILE.read_text(encoding="utf-8"))
    profiles = settings.get("permission_profiles", {})
    for name in PROFILES:
        profile = profiles.get(name, {})
        if isinstance(profile, dict) and profile.get("item_tools_workspace") in {
            "read",
            "read_write",
        }:
            return name
    return None


if __name__ == "__main__":
    sys.exit(main())
