"""Seed recipes and their snapshots: a seeded stack's database and data folder, built once per host
and restored by every later job there, instead of seeding again.

A recipe is the repo's own seed recipes (`just seed-rg`, `just seed-text-corpus`) run against the
stack, with the two fictional people. Its snapshot is MongoDB's own copy (`mongodump --archive`,
`mongorestore --archive`), a tar of the server's data folder and the people's accounts, kept in
the host's cache. Fleet hosts take git inputs only, so each host builds its own once.

The server migrates no stored data when it starts, so a snapshot is reused only where it is
certainly valid: its key covers the code that writes what it holds. Every walk at one tip
restores; a server change builds it once more per host."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import tarfile
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pinned_versions

from . import SandboxError
from .accounts import Accounts, add_member, create

if TYPE_CHECKING:
    from .stack import Stack

SEED_CACHE: Final = Path("~/fleet/cache/dmw-sandbox/seeds")
KEPT_PER_HOST: Final = 3
# A build that stopped part way leaves a hidden folder; none takes this long to finish.
UNFINISHED_HOURS: Final = 6
DATABASE_ARCHIVE: Final = "database.archive.gz"
DATA_ARCHIVE: Final = "server-data.tar"
ACCOUNTS_FILE: Final = "accounts.json"
MANIFEST_FILE: Final = "manifest.json"
# The tip's code that writes what a snapshot holds: a change to any of it builds it again.
KEYED_PATHS: Final = ("server/src", "server/seed", "tools/rg", "scripts/sandbox_runner")
RG_SOURCE: Final = "server/seed/rg/corpus/source.json"
SEED_SECONDS: Final = 1200


@dataclass(frozen=True, slots=True)
class SeededProject:
    """A project one of the repo's seed recipes makes, and Konrad's role in it."""

    recipe: str
    project: str
    historian_role: str


@dataclass(frozen=True, slots=True)
class SeedRecipe:
    name: str
    projects: tuple[SeededProject, ...]
    # The RG seed's descriptor, which names the RG_data commit the job must bring along.
    rg_source: str | None


RECIPES: Final = {
    # What wf-sandbox seeded for the journey walks: RG's sample (40 entries a volume) and texts.
    "rg-texts": SeedRecipe(
        name="rg-texts",
        projects=(
            SeededProject(recipe="seed-rg", project="RG", historian_role="contributor"),
            SeededProject(recipe="seed-text-corpus", project="texts", historian_role="contributor"),
        ),
        rg_source=RG_SOURCE,
    ),
}


@dataclass(frozen=True, slots=True)
class Snapshot:
    folder: Path

    @property
    def database(self) -> Path:
        return self.folder / DATABASE_ARCHIVE

    @property
    def data(self) -> Path:
        return self.folder / DATA_ARCHIVE

    @property
    def accounts_file(self) -> Path:
        return self.folder / ACCOUNTS_FILE

    def accounts(self) -> Accounts:
        return Accounts.from_json(self.accounts_file.read_text(encoding="utf-8"))


def rg_data_commit(descriptor: str) -> str:
    """The RG_data commit an RG seed descriptor's text names (RG_SOURCE)."""
    commit = json.loads(descriptor).get("commit")
    if not isinstance(commit, str):
        message = f"{RG_SOURCE} names no RG_data commit"
        raise SandboxError(message)
    return commit


def snapshot_key(recipe: SeedRecipe, checkout: Path, files: Path) -> str:
    """The recipe, the tree ids of the keyed paths at the checkout's HEAD, the RG_data commit
    and the pinned MongoDB image."""
    git = shutil.which("git") or "git"
    listed = subprocess.run(  # noqa: S603 - fixed git arguments
        [git, "rev-parse", *(f"HEAD:{path}" for path in KEYED_PATHS)],
        cwd=checkout,
        capture_output=True,
        text=True,
        check=False,
    )
    if listed.returncode != 0:
        message = f"could not read the keyed paths' trees: {listed.stderr.strip()}"
        raise SandboxError(message)
    versions = (files / pinned_versions.VERSIONS_FILE).read_text(encoding="utf-8")
    mongo = pinned_versions.parse(versions).images["mongo"].reference
    rg = "" if recipe.rg_source is None else (files / recipe.rg_source).read_text(encoding="utf-8")
    material = [recipe.name, *listed.stdout.split(), rg and rg_data_commit(rg), mongo]
    return hashlib.sha256("\n".join(material).encode("utf-8")).hexdigest()[:16]


def stored(recipe: SeedRecipe, key: str) -> Snapshot | None:
    folder = SEED_CACHE.expanduser() / f"{recipe.name}-{key}"
    return Snapshot(folder) if (folder / MANIFEST_FILE).is_file() else None


def restore(stack: Stack, snapshot: Snapshot) -> None:
    """The snapshot into the stack's databases and data folder, before its app starts."""
    stack.restore_database(snapshot.database)
    stack.data_directory.mkdir(parents=True, exist_ok=True)
    with tarfile.open(snapshot.data) as tar:
        tar.extractall(stack.data_directory, filter="data")


def build(recipe: SeedRecipe, key: str, stack: Stack, rg_data: Path, seed_log: Path) -> Snapshot:
    """Seed the running stack, stop its app, and store what it holds as the recipe's snapshot.
    `rg_data` is a git object source holding the RG_data commit (`just seed-rg`'s rg_data)."""
    accounts = create(stack.origin, stack.setup_token)
    environment = {**os.environ, "LOCAL_ORIGIN": stack.origin, "RG_DATA_DIRECTORY": str(rg_data)}
    just = shutil.which("just") or "just"
    for seeded in recipe.projects:
        argv = [just, seeded.recipe, accounts.administrator.email, seeded.project]
        with seed_log.open("a", encoding="utf-8") as sink:
            sink.write(f"\n$ {' '.join(argv)} --password-stdin\n")
            sink.flush()
            result = subprocess.run(  # noqa: S603 - the repo's own seed recipe
                [*argv, "--password-stdin"],
                cwd=stack.files,
                env=environment,
                input=accounts.administrator.password + "\n",
                stdout=sink,
                stderr=subprocess.STDOUT,
                text=True,
                timeout=SEED_SECONDS,
                check=False,
            )
        if result.returncode != 0:
            message = f"`just {seeded.recipe}` failed (exit {result.returncode}); see logs/seed.log"
            raise SandboxError(message)
        add_member(stack.origin, accounts, seeded.project, seeded.historian_role)
    stack.stop_app()
    return store(recipe, key, stack, accounts)


def store(recipe: SeedRecipe, key: str, stack: Stack, accounts: Accounts) -> Snapshot:
    """Write the snapshot beside the cache and move it in whole, so a job never meets half of
    one; another job's snapshot of the same key, stored first, is kept instead."""
    cache = SEED_CACHE.expanduser()
    cache.mkdir(parents=True, exist_ok=True)
    final = cache / f"{recipe.name}-{key}"
    building = Path(tempfile.mkdtemp(prefix=f".{final.name}-", dir=cache))
    try:
        stack.dump_database(building / DATABASE_ARCHIVE)
        with tarfile.open(building / DATA_ARCHIVE, "w") as tar:
            tar.add(stack.data_directory, arcname=".")
        (building / ACCOUNTS_FILE).write_text(accounts.to_json(), encoding="utf-8")
        manifest = {"recipe": recipe.name, "key": key, "stored": time.strftime("%Y-%m-%dT%H:%M")}
        (building / MANIFEST_FILE).write_text(json.dumps(manifest), encoding="utf-8")  # noqa: TID251
        if not final.exists():
            building.rename(final)
    finally:
        shutil.rmtree(building, ignore_errors=True)
    trim(cache, keep=final)
    return Snapshot(final)


def trim(cache: Path, keep: Path) -> None:
    """At most KEPT_PER_HOST snapshots, the newest; unfinished builds past their time go too."""
    folders = [folder for folder in cache.iterdir() if folder.is_dir()]
    stored_folders = sorted(
        (folder for folder in folders if not folder.name.startswith(".")),
        key=lambda folder: folder.stat().st_mtime,
        reverse=True,
    )
    unfinished = [
        folder
        for folder in folders
        if folder.name.startswith(".")
        and time.time() - folder.stat().st_mtime > UNFINISHED_HOURS * 3600
    ]
    for folder in [*stored_folders[KEPT_PER_HOST:], *unfinished]:
        if folder != keep:
            shutil.rmtree(folder, ignore_errors=True)
