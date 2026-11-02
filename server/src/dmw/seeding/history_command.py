"""`dmw-seed-history`: record the definition versions a seed's `items/` holds that its history
does not build, as a new history file (items_history.py).

    uv run dmw-seed-history --seed seed/library
    uv run dmw-seed-history --seed seed/library --from-git <commit> [--along origin/v2]

Run it after editing `items/`. `--from-git` also records the states `items/` had at the commit
and at each later first-parent commit of `--along` (HEAD) that changed it, read with Git: the
release line, from a package branch whose merges of it are second parents. No server.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import TYPE_CHECKING

from dmw.seeding.command import EXIT_CODE_FAILED
from dmw.seeding.failures import SeedingFailedError
from dmw.seeding.git_commands import run_git
from dmw.seeding.items_history import (
    ItemsState,
    definitions_in,
    seed_folder_state,
    write_recorded_history,
)
from dmw.seeding.process_seed import read_process_seed, read_seed_manifest

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.seeding.process_seed import ProcessSeed


def main(arguments: Sequence[str] | None = None) -> int:
    options = _parser().parse_args(arguments)
    try:
        seed = read_process_seed(options.seed, without_saved_runs=True)
        earlier = (
            () if options.from_git is None else git_states(seed, options.from_git, options.along)
        )
        written = write_recorded_history(seed, (*earlier, seed_folder_state(seed)))
    except SeedingFailedError as error:
        sys.stderr.write(f"Recording stopped: {error.message}\n")
        return EXIT_CODE_FAILED
    if written is None:
        sys.stdout.write("The history builds every definition version: nothing to record.\n")
    else:
        sys.stdout.write(f"Recorded in {options.seed / written}.\n")
    return 0


def git_states(seed: ProcessSeed, since: str, along: str = "HEAD") -> tuple[ItemsState, ...]:
    """The definitions the seed's item folders held at `since` and at each later
    first-parent commit of `along` that changed them, oldest first."""
    if seed.directory is None:
        message = f"The seed {seed.name} has no folder to read its Git history from."
        raise SeedingFailedError(message)
    top = Path(_text(seed.directory, "rev-parse", "--show-toplevel").strip())
    folders = [
        (seed.directory / name).resolve().relative_to(top.resolve()).as_posix()
        for name in read_seed_manifest(seed.directory).items
    ]
    start = _text(top, "rev-parse", "--verify", f"{since}^{{commit}}").strip()
    later = _text(
        top, "rev-list", "--first-parent", "--reverse", f"{start}..{along}", "--", *folders
    ).split()
    states: list[ItemsState] = []
    for commit in (start, *later):
        paths = _blob_paths(top, commit, folders)
        contents = _blobs(top, list(paths))
        definitions = definitions_in(
            (f"{path} at {commit[:12]}", contents[blob]) for blob, path in paths.items()
        )
        states.append(ItemsState(label=commit[:12], definitions=definitions))
    return tuple(states)


def _blob_paths(top: Path, commit: str, folders: list[str]) -> dict[str, str]:
    """Blob ID → path of every file in the folders at the commit."""
    listed = run_git("ls-tree", "-r", "-z", commit, "--", *folders, directory=top)
    paths: dict[str, str] = {}
    for line in filter(None, listed.split(b"\0")):
        fields, path = line.split(b"\t", 1)
        _mode, kind, blob = fields.split()
        if kind == b"blob":
            paths[blob.decode()] = path.decode()
    return paths


def _blobs(top: Path, object_ids: list[str]) -> dict[str, bytes]:
    """Each blob's bytes, read in one `git cat-file --batch`."""
    batch = run_git(
        "cat-file", "--batch", directory=top, standard_input="\n".join(object_ids).encode() + b"\n"
    )
    contents: dict[str, bytes] = {}
    position = 0
    while position < len(batch):
        header_end = batch.index(b"\n", position)
        object_id, _kind, size = batch[position:header_end].split()
        start = header_end + 1
        contents[object_id.decode()] = batch[start : start + int(size)]
        position = start + int(size) + 1
    return contents


def _text(directory: Path, *arguments: str) -> str:
    return run_git(*arguments, directory=directory).decode()


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="dmw-seed-history",
        description="Record the definition versions a seed's items/ holds that its history "
        "does not build, as its next history file, so a fresh install builds them.",
    )
    parser.add_argument("--seed", type=Path, required=True, help="the seed folder")
    parser.add_argument(
        "--from-git",
        metavar="COMMIT",
        help="also record the states items/ had at COMMIT and at each later first-parent "
        "commit of --along that changed it",
    )
    parser.add_argument(
        "--along",
        default="HEAD",
        metavar="REF",
        help="with --from-git: the line whose first-parent commits are the releases, such as "
        "origin/v2 from a package branch (default HEAD)",
    )
    return parser


if __name__ == "__main__":
    sys.exit(main())
