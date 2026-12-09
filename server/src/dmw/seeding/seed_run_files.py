"""A seed folder's saved runs (`seed.json`'s `saved_runs`): its recordings of Threads and its
exported change set histories, read in name order, and the heads they name."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.seeding.change_set_history import (
    ChangeSetHistory,
    is_change_set_history,
    read_change_set_history,
)
from dmw.seeding.saved_runs import SavedRun, read_saved_run, recorded_heads

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.seeding.process_seed import SeedManifest

SAVED_RUN_SUFFIX: Final = ".json"


def read_saved_runs(files: dict[Path, bytes]) -> tuple[SavedRun | ChangeSetHistory, ...]:
    return tuple(
        read_change_set_history(content, shown_as=str(path))
        if is_change_set_history(content)
        else read_saved_run(content, shown_as=str(path))
        for path, content in files.items()
    )


def saved_run_files(directory: Path, manifest: SeedManifest) -> dict[Path, bytes]:
    """The saved runs folder's files, in name order."""
    if manifest.saved_runs is None:
        return {}
    folder = directory / manifest.saved_runs
    return {path: path.read_bytes() for path in sorted(folder.glob(f"*{SAVED_RUN_SUFFIX}"))}


def saved_run_heads(directory: Path, manifest: SeedManifest) -> dict[str, tuple[str, ...]]:
    """Per change set, the heads the seed's saved runs read, in order: an exported history
    replays them as revisions, so the versions the runs name exist (change_set_history.py)."""
    heads: dict[str, tuple[str, ...]] = {}
    for run in read_saved_runs(saved_run_files(directory, manifest)):
        if isinstance(run, SavedRun):
            entries = run.thread.get("entries", [])
            for change_set_id, found in recorded_heads(
                [entry for entry in entries if isinstance(entry, dict)]
                if isinstance(entries, list)
                else []
            ).items():
                heads[change_set_id] = tuple(dict.fromkeys((*heads.get(change_set_id, ()), *found)))
    return heads
