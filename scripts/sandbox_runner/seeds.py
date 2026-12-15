"""Seed recipes and their snapshots: a seeded stack's database and data folder, built once per host
and restored by every later job there, instead of seeding again.

A recipe here seeds the running app through its API (the repo's own seed recipes, `just
seed-rg` and the like, with Ada and Konrad). A walk can also name a module of the app's own that
stages its world (`staged:<module>`, before the app starts; `staged-over-api:<module>`, against
the started app) and writes the people it made and the pages a walk names. Its snapshot is
MongoDB's own copy (`mongodump --archive`, `mongorestore --archive`), a tar of the server's data
folder, and those seed files, kept in the host's cache. Fleet hosts take git inputs only, so each
host builds its own once. A job walks with its own copy of the seed files, never the cache's.

The server migrates no stored data when it starts, so a snapshot is reused only where it is
certainly valid: its key covers the code that writes what it holds. Every walk at one commit
restores; a change to that code builds it once more per host."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import tarfile
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pinned_versions
from process_tree import ProcessTree

from . import SandboxError
from .accounts import CAST, add_member, create
from .stack import SERVER_TEMPLATE, own_environment

if TYPE_CHECKING:
    from .mapping_input import MappingInput
    from .stack import Stack

SEED_CACHE: Final = Path("~/fleet/cache/dmw-sandbox/seeds")
KEPT_PER_HOST: Final = 3
# A world may hold what times out (an invitation lasts 168 hours): a snapshot older than this is
# built again, so what it holds is as fresh as a seed made that day.
MOST_AGE_HOURS: Final = 24
# A build that stopped part way leaves a hidden folder; none takes this long to finish.
UNFINISHED_HOURS: Final = 6
DATABASE_ARCHIVE: Final = "database.archive.gz"
DATA_ARCHIVE: Final = "server-data.tar"
MANIFEST_FILE: Final = "manifest.json"
# The seed files a walk reads: the people (accounts.Accounts' file form) and, for a staged
# seed, the pages a walk names as "@name" (name: path).
ACCOUNTS_FILE: Final = "accounts.json"
PAGES_FILE: Final = "pages.json"
SEED_FILES: Final = (ACCOUNTS_FILE, PAGES_FILE)
# The tool's own code that decides what a snapshot holds, at the tool's commit: the recipes and
# people, and the stack's configuration. Nothing else of the tool's (its commands, the walk
# driver, the README) changes a seed, so changing it rebuilds none. Each recipe adds the app's.
SEED_WRITERS: Final = (
    *(
        f"scripts/sandbox_runner/{name}"
        for name in ("seeds.py", "accounts.py", "stack.py", "mapping_input.py")
    ),
    "server/tests/e2e/sandbox_cast.py",
)
RG_SOURCE: Final = "server/seed/rg/corpus/source.json"
RG_PROVENANCE_MAPPING: Final = "server/seed/rg/provenance-mapping.toml"
# A staged seed's command writes the seed files into this folder.
SEED_OUT_VARIABLE: Final = "SANDBOX_SEED_OUT"
# One seed command's bound. It holds the old stack's first library load (906 s on a loaded
# host on 14 Dec, dmw-rehearse-lb2-b1-1f0d-e48a) and the seeds after it (a full RG seed was
# unfinished after another 314 s); the job's own deadline still ends a command that hangs.
SEED_SECONDS: Final = 3600


@dataclass(frozen=True, slots=True)
class SeededProject:
    """A project one of the repo's seed recipes makes, and the project group Konrad joins there:
    one of DMW's own groups, named by its `system` value (permissions revision 3)."""

    recipe: str
    project: str
    historian_group: str
    follow_up_recipes: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ApiSeed:
    """Seeded through the running app: Ada and Konrad, then the repo's own seed recipes."""

    name: str
    projects: tuple[SeededProject, ...]
    # The RG seed's descriptor, which names the RG_data commit the job brings along.
    rg_source: str | None
    provenance_mapping_file: str | None = None
    # The justfile holds the seed recipes and what they read (`rg_per_volume`, for one).
    keyed_paths: tuple[str, ...] = ("server/src", "server/seed", "tools/rg", "justfile")


@dataclass(frozen=True, slots=True)
class StagedSeed:
    """Staged by a module of the app's own, `python -m <module> --sandbox-stage` in the server's
    environment, which writes the seed files into SANDBOX_SEED_OUT: accounts.json (the people a
    walk signs in as) and pages.json (the pages a walk names). Without `over_api` it runs before
    the server starts and reads the server's configuration as the server does
    (Stack.server_environment); with it, it runs against the started app, given its origin and
    setup token (SANDBOX_ORIGIN, SANDBOX_SETUP_TOKEN)."""

    name: str
    module: str
    over_api: bool
    # server/seed: the server installs its library from there as it starts, and a stage may read it.
    keyed_paths: tuple[str, ...] = ("server/src", "server/seed", "server/tests")
    rg_source: None = None

    @property
    def command(self) -> list[str]:
        return [
            "uv", "run", "--no-sync", "--directory", "server",
            "python", "-m", self.module, "--sandbox-stage",
        ]  # fmt: skip


type SeedRecipe = ApiSeed | StagedSeed

RECIPES: Final[dict[str, SeedRecipe]] = {
    # What wf-sandbox seeded for the journey walks: RG's sample (40 entries a volume) and texts.
    "rg-texts": ApiSeed(
        name="rg-texts",
        projects=(
            SeededProject(recipe="seed-rg", project="RG", historian_group="contributors"),
            SeededProject(
                recipe="seed-text-corpus", project="texts", historian_group="contributors"
            ),
        ),
        rg_source=RG_SOURCE,
    ),
    # RG with its shipped demo extraction workflows and worked vitae (`seed-rg` + `seed-rg-demo`)
    # and RG's own provenance mapping (`server/seed/rg/provenance-mapping.toml`).
    "rg-demo": ApiSeed(
        name="rg-demo",
        projects=(
            SeededProject(
                recipe="seed-rg",
                project="RG",
                historian_group="contributors",
                follow_up_recipes=("seed-rg-demo",),
            ),
        ),
        rg_source=RG_SOURCE,
        provenance_mapping_file=RG_PROVENANCE_MAPPING,
    ),
}
# A walk names a staged seed by its module, so a new world needs no change here.
STAGED_PREFIXES: Final = {"staged:": False, "staged-over-api:": True}
MODULE: Final = re.compile(r"[A-Za-z_]\w*(\.[A-Za-z_]\w*)*")


def recipe(name: str) -> SeedRecipe:
    """The seed a walk names: a recipe here, or `staged:<module>` / `staged-over-api:<module>`."""
    if name in RECIPES:
        return RECIPES[name]
    for prefix, over_api in STAGED_PREFIXES.items():
        module = name.removeprefix(prefix)
        if name.startswith(prefix) and MODULE.fullmatch(module):
            return StagedSeed(name=name, module=module, over_api=over_api)
    message = f"no seed {name!r}: {', '.join(RECIPES)}, staged:<module> or staged-over-api:<module>"
    raise SandboxError(message)


def folder_name(recipe: SeedRecipe, key: str) -> str:
    return f"{re.sub(r'[^A-Za-z0-9.-]+', '-', recipe.name)}-{key}"


@dataclass(frozen=True, slots=True)
class Snapshot:
    folder: Path

    @property
    def database(self) -> Path:
        return self.folder / DATABASE_ARCHIVE

    @property
    def data(self) -> Path:
        return self.folder / DATA_ARCHIVE


def rg_data_commit(descriptor: str) -> str:
    """The RG_data commit an RG seed descriptor's text names (RG_SOURCE)."""
    commit = json.loads(descriptor).get("commit")
    if not isinstance(commit, str):
        message = f"{RG_SOURCE} names no RG_data commit"
        raise SandboxError(message)
    return commit


def snapshot_key(
    recipe: SeedRecipe,
    checkout: Path,
    app_commit: str,
    files: Path,
    mapping: MappingInput | None = None,
    *,
    held: bool = False,
) -> str:
    """The recipe; the git ids of its keyed paths and the server template at the app's commit,
    and of the tool's SEED_WRITERS at the checkout's HEAD; the RG_data commit; the pinned
    MongoDB image; and whether a held stack's people have the cast's held password."""
    app = [f"{app_commit}:{path}" for path in (*recipe.keyed_paths, SERVER_TEMPLATE)]
    trees = app + [f"HEAD:{path}" for path in SEED_WRITERS]
    git = shutil.which("git") or "git"
    listed = subprocess.run(  # noqa: S603 - fixed git arguments
        [git, "rev-parse", *trees],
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
    rg = (
        ""
        if recipe.rg_source is None
        else (files / recipe.rg_source).read_text(encoding="utf-8")
    )
    material = [
        recipe.name,
        *listed.stdout.split(),
        rg and rg_data_commit(rg),
        mongo,
        "provenance-mapping:absent" if mapping is None else mapping.identity,
        *(["held"] if held else []),
    ]
    return hashlib.sha256("\n".join(material).encode("utf-8")).hexdigest()[:16]


def stored(recipe: SeedRecipe, key: str) -> Snapshot | None:
    """The recipe's snapshot for this key, unless there is none or it is past MOST_AGE_HOURS."""
    folder = SEED_CACHE.expanduser() / folder_name(recipe, key)
    try:
        made = float(json.loads((folder / MANIFEST_FILE).read_text(encoding="utf-8"))["made"])
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return Snapshot(folder) if time.time() - made < MOST_AGE_HOURS * 3600 else None


def restore(stack: Stack, snapshot: Snapshot, seed_files: Path) -> None:
    """The snapshot into the stack's databases and data folder, before its app starts, and its
    seed files into the job's own folder. Using it makes it the newest, so trim keeps it."""
    os.utime(snapshot.folder)
    for name in SEED_FILES:
        if (snapshot.folder / name).is_file():
            shutil.copyfile(snapshot.folder / name, seed_files / name)
    stack.restore_database(snapshot.database)
    stack.data_directory.mkdir(parents=True, exist_ok=True)
    with tarfile.open(snapshot.data) as tar:
        tar.extractall(stack.data_directory, filter="data")


def build(  # noqa: PLR0913
    recipe: SeedRecipe, key: str, stack: Stack, rg_data: Path, seed_files: Path, *, held: bool
) -> None:
    """Seed the stack, its app stopped again, write the seed files, and store the snapshot.
    `rg_data` is a git object source holding the RG_data commit (`just seed-rg`'s rg_data).
    A held stack's people (`held`) get the cast's held password, a staged world's through
    the cast's HELD_VARIABLE."""
    marked = {CAST.HELD_VARIABLE: "1"} if held else {}
    match recipe:
        case StagedSeed(over_api=False):
            environment = {
                **stack.server_environment(),
                **marked,
                SEED_OUT_VARIABLE: str(seed_files),
            }
            run_seed_command(recipe.command, stack.files, stack.logs, environment, None)
        case StagedSeed(over_api=True):
            stack.start_app()
            environment = {
                **stack.server_environment(),
                "SANDBOX_ORIGIN": stack.origin,
                "SANDBOX_SETUP_TOKEN": stack.setup_token,
                **marked,
                SEED_OUT_VARIABLE: str(seed_files),
            }
            run_seed_command(recipe.command, stack.files, stack.logs, environment, None)
            stack.stop_app()
        case ApiSeed(projects=projects):
            stack.start_app()
            accounts = create(stack.origin, stack.setup_token, held=held)
            (seed_files / ACCOUNTS_FILE).write_text(accounts.to_json(), encoding="utf-8")
            environment = {
                **own_environment(),
                "LOCAL_ORIGIN": stack.origin,
                "RG_DATA_DIRECTORY": str(rg_data),
            }
            just = shutil.which("just") or "just"
            for seeded in projects:
                password = accounts.administrator.password + "\n"
                for recipe_name in (seeded.recipe, *seeded.follow_up_recipes):
                    argv = [just, recipe_name, accounts.administrator.email, seeded.project]
                    run_seed_command(
                        [*argv, "--password-stdin"], stack.files, stack.logs, environment, password
                    )
                add_member(stack.origin, accounts, seeded.project, seeded.historian_group)
            stack.stop_app()
    if not (seed_files / ACCOUNTS_FILE).is_file():
        message = f"{recipe.name}'s staging wrote no {ACCOUNTS_FILE}; see logs/seed.log"
        raise SandboxError(message)
    store(recipe, key, stack, seed_files)


def run_seed_command(  # noqa: PLR0913
    argv: list[str],
    files: Path,
    logs: Path,
    environment: dict[str, str],
    stdin_text: str | None,
    *,
    log: str = "seed.log",
) -> None:
    """One command of the app's own in its `files`, logged to `logs`/`log`, with all it starts:
    stopped together when it runs past SEED_SECONDS or the job stops, so nothing of it outlives
    the stack (a deploy rehearsal's too, scripts/deploy_rehearse.py)."""
    with (logs / log).open("a", encoding="utf-8") as sink:
        sink.write(f"\n$ {' '.join(argv)}\n")
        sink.flush()
        tree = ProcessTree(argv, files, environment, stdin=subprocess.PIPE, stdout=sink)
        given = None if stdin_text is None else stdin_text.encode()
        try:
            tree.communicate(SEED_SECONDS, given)
        except subprocess.TimeoutExpired as error:
            message = f"`{' '.join(argv[:2])}` ran past {SEED_SECONDS} s; see logs/{log}"
            raise SandboxError(message) from error
    if (code := tree.process.returncode) != 0:
        message = f"`{' '.join(argv[:2])}` failed (exit {code}); see logs/{log}"
        raise SandboxError(message)


def store(recipe: SeedRecipe, key: str, stack: Stack, seed_files: Path) -> None:
    """Write the snapshot beside the cache and move it in whole, so a job never meets half of
    one; another job's snapshot of the same key, stored first and still young, is kept instead,
    and one past its age is replaced."""
    cache = SEED_CACHE.expanduser()
    cache.mkdir(parents=True, exist_ok=True)
    final = cache / folder_name(recipe, key)
    building = Path(tempfile.mkdtemp(prefix=f".{final.name}-", dir=cache))
    try:
        stack.dump_database(building / DATABASE_ARCHIVE)
        with tarfile.open(building / DATA_ARCHIVE, "w") as tar:
            tar.add(stack.data_directory, arcname=".")
        for name in SEED_FILES:
            if (seed_files / name).is_file():
                shutil.copyfile(seed_files / name, building / name)
        manifest = {"recipe": recipe.name, "key": key, "made": time.time()}
        (building / MANIFEST_FILE).write_text(json.dumps(manifest), encoding="utf-8")  # noqa: TID251
        if final.exists() and stored(recipe, key) is None:
            shutil.rmtree(final, ignore_errors=True)
        if not final.exists():
            building.rename(final)
    finally:
        shutil.rmtree(building, ignore_errors=True)
    trim(cache, keep=final)


def trim(cache: Path, keep: Path) -> None:
    """At most KEPT_PER_HOST snapshots, the most recently used; unfinished builds past their
    time go too."""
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
