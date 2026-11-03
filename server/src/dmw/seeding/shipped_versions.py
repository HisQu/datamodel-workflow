"""Whether a project's version of an item is one its seed wrote itself (F158 part 2c).

A load of a seed with a history replaces an item whose content differs from the seed's
(`ExistingItemPolicy.REPLACE_CHANGED`). That is right for a version an earlier load wrote, and
wrong for one a person made on the server since: their edit would be overwritten. A version is
the seed's when its blob is one the seed shipped (its item files now, the versions its history
recorded, and every earlier blob of its item files in the Git history of the checkout the
loader runs from), or when the change set that made it is the seed's own: one its loader
titled (`Seed <name>: …`) or a replay of its history. The second covers what the server
stores in another form than the file, RDF items and examples in canonical form. Anything else
a person made, and the load keeps it; so does a version whose maker cannot be read.
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from typing import TYPE_CHECKING, final

from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.seeding.change_set_history import recorded_titles
from dmw.seeding.loader_change_sets import change_set_title
from dmw.seeding.process_seed import git_blob_id

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.seeding.api_client import DmwApiClient
    from dmw.seeding.process_seed import ProcessSeed

_GIT_TIMEOUT_SECONDS = 60


@final
@dataclass(frozen=True, slots=True)
class SeedVersions:
    blobs: frozenset[str]
    """Blob IDs of every version of its item files the seed shipped."""
    titles: frozenset[str]
    """Titles of the change sets its history replays."""
    title_prefix: str
    """How its loader begins the titles of its own change sets."""

    def wrote(self, api: DmwApiClient, project_id: str, reference: str) -> bool:
        """Whether the project's version `reference` is the seed's own."""
        version = VersionRef.parse(reference)
        if str(version.version) in self.blobs:
            return True
        latest = CollectionVersionRef.parse(api.project_content(project_id).latest_version)
        for origin in api.item_origins(project_id, str(version.item_id), str(latest.commit)):
            if origin.reference == reference and origin.made_by is not None:
                read = api.json("GET", f"/content/change-sets/{origin.made_by.change_set_id}")
                change_set = read.get("change_set") if isinstance(read, dict) else None
                title = change_set.get("title") if isinstance(change_set, dict) else None
                return isinstance(title, str) and (
                    title.startswith(self.title_prefix) or title in self.titles
                )
        return False

    def including(self, blobs: frozenset[str]) -> SeedVersions:
        return SeedVersions(
            blobs=self.blobs | blobs, titles=self.titles, title_prefix=self.title_prefix
        )


def seed_versions(seed: ProcessSeed) -> SeedVersions:
    """What the seed wrote itself; its shipped blobs as `seed.shipped` gives them if set."""
    return SeedVersions(
        blobs=seed.shipped if seed.shipped is not None else _shipped_blobs(seed),
        titles=recorded_titles(seed.history),
        title_prefix=change_set_title(seed.name, ""),
    )


def _shipped_blobs(seed: ProcessSeed) -> frozenset[str]:
    current = {item.blob for item in seed.items}
    recorded = {
        git_blob_id(item.file.encode())
        for history in seed.history
        for change_set in history.change_sets
        for items in (change_set.items, *(revision.items for revision in change_set.revisions))
        for item in items
        if item.file is not None
    }
    earlier = set() if seed.directory is None else _blobs_in_git(seed.directory)
    return frozenset(current | recorded | earlier)


def _blobs_in_git(directory: Path) -> set[str]:
    """Every blob a file under `directory` has had in the checkout's history; none outside a
    checkout or when Git cannot say."""
    log = _git(directory, "log", "--format=%x00%H", "--name-only", "--no-renames", "--", ".")
    if log is None:
        return set()
    wanted: list[str] = []
    commit = ""
    for line in log.splitlines():
        if line.startswith("\0"):
            commit = line[1:]
        elif line and commit:
            wanted.append(f"{commit}:{line}")
    if not wanted:
        return set()
    checked = _git(directory, "cat-file", "--batch-check", stdin="\n".join(wanted) + "\n")
    if checked is None:
        return set()
    return {
        fields[0]
        for line in checked.splitlines()
        if len(fields := line.split()) == 3 and fields[1] == "blob"
    }


def _git(directory: Path, *arguments: str, stdin: str | None = None) -> str | None:
    """Git's output (paths are from the repository root, as `cat-file` reads them); `None`
    if Git refuses or is absent."""
    try:
        done = subprocess.run(  # noqa: S603 - a fixed Git command on the seed folder
            ["git", "-c", "core.quotePath=false", *arguments],  # noqa: S607 - Git from PATH
            cwd=directory,
            input=stdin,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=_GIT_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.stdout if done.returncode == 0 else None
