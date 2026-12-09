"""A seed on disk (a project package outside platform source): item files in `items/`, one
folder per item kind, an optional second layer in `prepared/` in the same layout, and an
optional corpus with its segmentation (seed/processes/README.md, "Folder layout"; build plan
M2-B4). Each layer is loaded as its own change set, `items/` first.

`corpus/` holds the corpus's `segmentation.json`, optionally `corpus.json` with its name,
and optionally `documents.jsonl`. A corpus without documents starts empty, to be filled by
reviewed imports, for example from a Workflow that converts source files. Documents prepared
outside the seed, such as a corpus whose text may not be committed, are named at load time.

An optional `seed.json` (`SeedManifest`) names the folders whose item files make up the
`items/` layer, so a seed can keep files under separate terms in a folder of their own, and a
folder of saved runs, finished example Threads imported after the items (saved_runs.py), which
may also hold change set histories, replayed in file-name order with the runs:
`{"items": ["items", "project-data/items"], "saved_runs": "project-data/saved-runs"}`.

A library seed names its `history` folder: the change sets that made its items' earlier
versions (change_set_history.py), replayed before `items/`, whose definitions then replace the
versions the history left. A project seed names the `libraries` it pins, each by project name
and the seed folder that loads it: the library is loaded first, and after the project's items
its bindings artifact pins the library's latest version (process-governance.md PG-5). A seed
may load a released ontology DMW ships (`released_modules`): the file itself, checked against
its release's digest, as an `items/` ontology module with the item ID and graph the seed gives
it, so the repository holds no copy (J-15 a)."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import TYPE_CHECKING, Final, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from dmw.content.public.corpus import SeedSource, SegmentationConfiguration
from dmw.content.public.process import released_ontology
from dmw.content.public.project import (
    ITEM_KIND_LAYOUTS,
    CheckedGraph,
    ProjectItemKind,
    ShapesContent,
    read_item_file,
)
from dmw.kernel.errors import DmwError
from dmw.seeding.api_client import DMW_LIBRARY_NAME
from dmw.seeding.change_set_history import (
    ChangeSetHistory,
    is_change_set_history,
    read_change_set_history,
    read_history_folder,
)
from dmw.seeding.document_versions import (
    RecordedDocument,
    read_document_records,
    recorded_documents,
)
from dmw.seeding.failures import SeedingFailedError
from dmw.seeding.hosted_sources import HostedSourceSeed
from dmw.seeding.manifest_upgrades import upgrade_manifest
from dmw.seeding.retired_runs import RetiredRun
from dmw.seeding.saved_runs import SavedRun, read_saved_run, recorded_heads
from dmw.seeding.source_provenance import corpus_source
from dmw.seeding.targeted_seed import ReplacedVersions, only_replaced

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.content.public.project import ItemFile

ITEM_DIRECTORY_KINDS: Final = {
    layout.directory.text: kind for kind, layout in ITEM_KIND_LAYOUTS.items()
}
"""The folders under `items/` and the kind of item each holds: a content tree's own."""
ITEMS_DIRECTORY: Final = "items"
PREPARED_DIRECTORY: Final = "prepared"
CORPUS_DIRECTORY: Final = "corpus"
CORPUS_DOCUMENTS_FILE: Final = "documents.jsonl"
CORPUS_SEGMENTATION_FILE: Final = "segmentation.json"
CORPUS_DESCRIPTION_FILE: Final = "corpus.json"
"""`{"name": …}`; without it the corpus has a neutral name."""
CORPUS_NAME: Final = "Corpus"
SEED_MANIFEST_FILE: Final = "seed.json"
HISTORY_DIRECTORY: Final = "history"
"""Where `dmw-seed-export --with-history` writes; `seed.json` names it as `history`."""
SAVED_RUN_SUFFIX: Final = ".json"


class LibrarySeed(BaseModel):
    """A library a project seed pins: its project's name, and its seed folder, relative to
    the project seed, which the loader loads first. The DMW library (`DMW_LIBRARY_NAME`)
    names no folder: the server loads it at its start (ADR-0037 D1)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    project: str = Field(min_length=1)
    seed: str | None = Field(default=None, min_length=1)

    @model_validator(mode="after")
    def _only_the_dmw_library_is_installed(self) -> Self:
        if (self.seed is None) is not (self.project == DMW_LIBRARY_NAME):
            message = (
                f"Name the seed folder of every library but {DMW_LIBRARY_NAME!r}, which the "
                "server loads; that one names none."
            )
            raise ValueError(message)
        return self


class RetiredItem(BaseModel):
    """An item a library's earlier versions held and this one no longer ships, such as one
    moved to another library (ADR-0037 D4). The loader removes it if the project holds it."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: ProjectItemKind
    item_id: str = Field(min_length=1)


class ReleasedModuleSeed(BaseModel):
    """A released ontology the seed loads as one of its ontology modules (J-15 a, built
    provisionally, awaiting acceptance): the DMW library as its core (`process`), the DMW
    project that develops it as its draft (`model`)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    release: str = Field(min_length=1)
    """Its name in `released-ontologies.toml`, such as `dmw-process`."""
    item_id: str = Field(min_length=1)
    graph: CheckedGraph = CheckedGraph.MODEL


class SeedManifest(BaseModel):
    """`seed.json`: where a seed keeps its items and saved runs, relative to it."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    format: Literal["dmw-seed/2"] = "dmw-seed/2"
    corpus_source: str | None = None
    items: tuple[str, ...] = Field(default=(ITEMS_DIRECTORY,), min_length=1)
    saved_runs: str | None = None
    """A folder of `dmw-saved-run/1` and `dmw-change-set-history/1` files, in name order."""
    history: str | None = None
    """A folder of `dmw-change-set-history/1` files, replayed before `items/`."""
    libraries: tuple[LibrarySeed, ...] = ()
    """The libraries the project pins, loaded before this seed."""
    retired: tuple[RetiredItem, ...] = ()
    """Items earlier versions of the seed held, removed after its layers."""
    retired_runs: tuple[RetiredRun, ...] = ()
    """Saved runs earlier versions of the seed shipped, retired after its layers."""
    released_modules: tuple[ReleasedModuleSeed, ...] = ()
    """Released ontologies the `items/` layer holds as ontology modules."""
    hosted_sources: tuple[HostedSourceSeed, ...] = ()
    """Upstream files the seed carries, pinned, as the project's hosted sources."""
    document_records: str | None = None
    """A `dmw-seed-document-records/1` file: documents its items name that no saved run
    records, so a load maps them to the loaded corpus too (document_versions.py)."""
    replaces: ReplacedVersions | None = None
    """A targeted seed's items and the versions they replace (targeted_seed.py)."""


@dataclass(frozen=True, slots=True)
class SeedItem:
    path: Path
    file: ItemFile
    stored_as_written: bool
    """Definitions are stored byte for byte, so their Git blob is known before storing and
    pins to them resolve; RDF graphs and examples are stored in canonical form."""
    content: bytes
    """The file's bytes: as the seed folder holds them, or, for a released module, the release
    with its item header (`path` then names the release, not a file)."""

    @property
    def blob(self) -> str:
        """The Git blob ID of the file's bytes: the version a pin names."""
        return git_blob_id(self.content)

    @property
    def kind(self) -> ProjectItemKind:
        return self.file.content.item_kind


@dataclass(frozen=True, slots=True)
class CorpusSeed:
    name: str
    documents_json_lines: bytes | None
    """`None`: the corpus starts empty."""
    segmentation: SegmentationConfiguration
    source: SeedSource | None = None
    source_dropped: str | None = None
    """Why the seed's source descriptor was not used for these documents."""


class ExistingItemPolicy(StrEnum):
    """What a layer does with an item the project already has."""

    KEEP = "keep"
    """Leave it at whatever version it has, even if the team changed it since."""
    REPLACE_DEFINITION = "replace_definition"
    """Replace a definition at another version by the layer's; keep other kinds (their
    stored form is canonical, so their version cannot be compared with the file)."""
    REPLACE_CHANGED = "replace_changed"
    """Replace any item whose content differs from the layer's: the `items/` of a seed with
    history, whose files are canonical (`just seed-repin <seed> --check`), so a stored shapes
    graph or question compares with its file too. The history builds the earlier versions;
    this layer brings each item to the seed's, so a release that changes a shape or a
    question changes it in every installation (V21)."""


@dataclass(frozen=True, slots=True)
class SeedLayer:
    """The item files of one or more folders, loaded as one change set."""

    name: str
    items: tuple[SeedItem, ...]
    existing_items: ExistingItemPolicy
    replaces: Mapping[str, str | None] | None = None
    """A targeted seed's items and the versions they replace (targeted_seed.py)."""


@dataclass(frozen=True, slots=True)
class ProcessSeed:
    name: str
    """The seed folder's name, such as `processes`; it names the seed's change sets."""
    layers: tuple[SeedLayer, ...]
    """`items/` first, then `prepared/` if asked for."""
    corpus: CorpusSeed | None
    """`None` for a seed without `corpus/`."""
    curated_kinds: frozenset[ProjectItemKind]
    """Every kind in `items/` and `prepared/`, loaded or not: what the seed has and what a
    demo on it makes live, so the user can merge both. Also `capability_overrides`: an
    agent may not report what a step requires, such as its context size, and the host then
    asserts it for the project in a reviewed override (capabilities.md CAP-3)."""
    saved_runs: tuple[SavedRun | ChangeSetHistory, ...] = ()
    """Finished example Threads, and curator change sets, imported after the items, in
    order."""
    history: tuple[ChangeSetHistory, ...] = ()
    """The change sets that made the items' earlier versions, replayed first."""
    libraries: tuple[LibrarySeed, ...] = ()
    """The libraries the seed's bindings pin (PG-5)."""
    directory: Path | None = None
    """The seed folder, which library seed folders are relative to."""
    retired: tuple[RetiredItem, ...] = ()
    """Items the seed's earlier versions held and this one no longer ships."""
    retired_runs: tuple[RetiredRun, ...] = ()
    """Recordings the seed's earlier versions shipped as saved runs and this one retired."""
    hosted_sources: tuple[HostedSourceSeed, ...] = ()
    """Hosted sources the seed carries, made after its items."""
    recorded_documents: tuple[RecordedDocument, ...] = ()
    """The documents its saved runs name, imported or not: their keys map its annotation sets
    to the loaded corpus (document_versions.py)."""
    core: tuple[SeedItem, ...] = ()
    """The DMW process ontology it ships as its project's core: its released modules of graph
    `process`, also in `items/`, with its shapes of graph `process`, which check what this
    server's process graph writer writes. A load brings the ones a project holds to the
    release before anything else, since every change set's checks read them (M-4): an older
    release's shapes ask for terms this server no longer writes."""

    @property
    def items(self) -> tuple[SeedItem, ...]:
        """Every layer's items, in loading order."""
        return tuple(item for layer in self.layers for item in layer.items)


def read_process_seed(
    directory: Path,
    *,
    with_prepared: bool = False,
    corpus_documents: Path | None = None,
    without_saved_runs: bool = False,
) -> ProcessSeed:
    """The seed in `directory`, with its `prepared/` layer if `with_prepared`, and its
    corpus's documents from `corpus_documents` if named; `SeedingFailedError` naming the
    file if any is not what its folder says, or two items of one layer share an ID. A
    later layer gives an item of an earlier one a new version by declaring the same ID."""
    if not directory.is_dir():
        message = f"No seed folder at {directory}. Name it with --seed-directory."
        raise SeedingFailedError(message)
    manifest = read_seed_manifest(directory)
    items_directories = tuple(directory / name for name in manifest.items)
    history = (
        read_history_folder(directory / manifest.history) if manifest.history is not None else ()
    )
    targeted = manifest.replaces
    replacing = bool(history) or targeted is not None
    items_policy = ExistingItemPolicy.REPLACE_CHANGED if replacing else ExistingItemPolicy.KEEP
    released = [(module, _released_item(module)) for module in manifest.released_modules]
    layers = [
        _seed_layer(
            ITEMS_DIRECTORY, items_directories, items_policy, tuple(item for _m, item in released)
        )
    ]
    if targeted is not None:
        layers = [only_replaced(layers[0], targeted, directory)]
    prepared = directory / PREPARED_DIRECTORY
    if with_prepared:
        if targeted is not None or not prepared.is_dir():
            what = "folder" if targeted is None else "layer: a targeted seed checks one"
            message = f"The seed {directory} has no {PREPARED_DIRECTORY}/ {what} to load."
            raise SeedingFailedError(message)
        layers.append(
            _seed_layer(PREPARED_DIRECTORY, (prepared,), ExistingItemPolicy.REPLACE_DEFINITION)
        )
    corpus_directory = directory / CORPUS_DIRECTORY
    if corpus_documents is not None and not corpus_directory.is_dir():
        message = f"The seed {directory} has no {CORPUS_DIRECTORY}/ folder for these documents."
        raise SeedingFailedError(message)
    run_files = _saved_run_files(directory, manifest)
    return ProcessSeed(
        name=directory.resolve().name,
        layers=tuple(layers),
        corpus=_corpus_seed(
            corpus_directory,
            corpus_documents,
            None if manifest.corpus_source is None else directory / manifest.corpus_source,
        )
        if corpus_directory.is_dir()
        else None,
        curated_kinds=frozenset(item.kind for item in layers[0].items)
        if targeted is not None
        else _kinds_in((*items_directories, prepared))
        | {ProjectItemKind.CAPABILITY_OVERRIDES}
        | ({ProjectItemKind.ONTOLOGY_MODULE} if manifest.released_modules else set()),
        saved_runs=() if without_saved_runs else _saved_runs(run_files),
        history=history,
        libraries=manifest.libraries,
        directory=directory,
        retired=manifest.retired,
        retired_runs=manifest.retired_runs,
        hosted_sources=manifest.hosted_sources,
        recorded_documents=(
            *recorded_documents(run_files.values()),
            *_document_records(directory, manifest),
        ),
        core=_core(released, layers[0]),
    )


def _core(
    released: Sequence[tuple[ReleasedModuleSeed, SeedItem]], items: SeedLayer
) -> tuple[SeedItem, ...]:
    """`ProcessSeed.core`: the released modules of graph `process`, and, if there are any,
    the seed's shapes of that graph."""
    modules = tuple(item for module, item in released if module.graph is CheckedGraph.PROCESS)
    if not modules:
        return ()
    shapes = tuple(
        item
        for item in items.items
        if isinstance(item.file.content, ShapesContent)
        and item.file.content.graph is CheckedGraph.PROCESS
    )
    return (*modules, *shapes)


def read_seed_manifest(directory: Path) -> SeedManifest:
    """`seed.json`, or the default: `items/` alone and no saved runs."""
    manifest = directory / SEED_MANIFEST_FILE
    if not manifest.is_file():
        return SeedManifest()
    try:
        return SeedManifest.model_validate(upgrade_manifest(json.loads(manifest.read_bytes())))
    except (OSError, ValueError) as error:  # a ValidationError is a ValueError
        message = f"{manifest} cannot be read: {error}"
        raise SeedingFailedError(message) from error


def _saved_runs(files: dict[Path, bytes]) -> tuple[SavedRun | ChangeSetHistory, ...]:
    return tuple(
        read_change_set_history(content, shown_as=str(path))
        if is_change_set_history(content)
        else read_saved_run(content, shown_as=str(path))
        for path, content in files.items()
    )


def _document_records(directory: Path, manifest: SeedManifest) -> tuple[RecordedDocument, ...]:
    if manifest.document_records is None:
        return ()
    path = directory / manifest.document_records
    return read_document_records(path.read_bytes(), shown_as=str(path))


def _saved_run_files(directory: Path, manifest: SeedManifest) -> dict[Path, bytes]:
    """The saved runs folder's files, in name order."""
    if manifest.saved_runs is None:
        return {}
    folder = directory / manifest.saved_runs
    return {path: path.read_bytes() for path in sorted(folder.glob(f"*{SAVED_RUN_SUFFIX}"))}


def saved_run_heads(directory: Path, manifest: SeedManifest) -> dict[str, tuple[str, ...]]:
    """Per change set, the heads the seed's saved runs read, in order: an exported history
    replays them as revisions, so the versions the runs name exist (change_set_history.py)."""
    heads: dict[str, tuple[str, ...]] = {}
    for run in _saved_runs(_saved_run_files(directory, manifest)):
        if isinstance(run, SavedRun):
            entries = run.thread.get("entries", [])
            for change_set_id, found in recorded_heads(
                [entry for entry in entries if isinstance(entry, dict)]
                if isinstance(entries, list)
                else []
            ).items():
                heads[change_set_id] = tuple(dict.fromkeys((*heads.get(change_set_id, ()), *found)))
    return heads


def _kinds_in(directories: tuple[Path, ...]) -> frozenset[ProjectItemKind]:
    """The kinds of the layers' folders that hold a file, without reading the files."""
    return frozenset(
        kind
        for directory in directories
        for folder, kind in ITEM_DIRECTORY_KINDS.items()
        if any(path.is_file() for path in (directory / folder).glob("*"))
    )


def _seed_layer(
    name: str,
    directories: tuple[Path, ...],
    existing_items: ExistingItemPolicy,
    released: tuple[SeedItem, ...] = (),
) -> SeedLayer:
    items = released + tuple(
        _seed_item(path, kind)
        for directory in directories
        for folder, kind in ITEM_DIRECTORY_KINDS.items()
        for path in sorted((directory / folder).glob("*"))
        if path.is_file()
    )
    item_ids = [item.file.item_id for item in items]
    if len(set(item_ids)) != len(item_ids):
        shown = ", ".join(str(directory) for directory in directories)
        message = f"Two seed items in {shown} declare the same item ID."
        raise SeedingFailedError(message)
    return SeedLayer(name=name, items=items, existing_items=existing_items)


def git_blob_id(content: bytes) -> str:
    """The ID Git gives `content` as a blob: the version of an item stored as written."""
    header = f"blob {len(content)}\0".encode()
    return hashlib.sha1(header + content, usedforsecurity=False).hexdigest()


def _seed_item(path: Path, kind: ProjectItemKind) -> SeedItem:
    content = path.read_bytes()
    try:
        item_file = read_item_file(content)
    except DmwError as error:
        message = f"{path} is no {kind.value.replace('_', ' ')} file: {error.message}"
        raise SeedingFailedError(message) from error
    if item_file.content.item_kind is not kind:
        message = f"{path} holds a {item_file.content.item_kind.value}, not a {kind.value}."
        raise SeedingFailedError(message)
    return SeedItem(
        path=path,
        file=item_file,
        stored_as_written=kind.is_process_definition,
        content=content,
    )


def _released_item(module: ReleasedModuleSeed) -> SeedItem:
    """The released file with an item header: comments, so its Turtle is the release's."""
    try:
        released = released_ontology(module.release)
    except DmwError as error:
        message = f"The seed's released module {module.release!r}: {error.message}"
        raise SeedingFailedError(message) from error
    header = [
        "# dmw-ontology-module/1",
        f"# item_id: {module.item_id}",
        f"# name: {released.name} {released.version}",
        *(["# graph: process"] if module.graph is CheckedGraph.PROCESS else []),
    ]
    content = "\n".join(header).encode() + b"\n" + released.turtle
    return SeedItem(
        path=Path(released.release),
        file=read_item_file(content),
        stored_as_written=False,
        content=content,
    )


def _corpus_seed(directory: Path, documents: Path | None, descriptor: Path | None) -> CorpusSeed:
    segmentation_path = directory / CORPUS_SEGMENTATION_FILE
    documents_path = documents if documents is not None else directory / CORPUS_DOCUMENTS_FILE
    description_path = directory / CORPUS_DESCRIPTION_FILE
    try:
        segmentation = SegmentationConfiguration.model_validate(
            json.loads(segmentation_path.read_bytes())
        )
        documents_json_lines = (
            documents_path.read_bytes()
            if documents is not None or documents_path.is_file()
            else None
        )
        name = (
            str(json.loads(description_path.read_bytes())["name"])
            if description_path.is_file()
            else CORPUS_NAME
        )
    except (OSError, ValueError, KeyError) as error:  # a ValidationError is a ValueError
        message = f"The seed corpus in {directory} cannot be read: {error}"
        raise SeedingFailedError(message) from error
    evidence = corpus_source(descriptor, documents, documents_json_lines, segmentation)
    return CorpusSeed(
        name=name,
        documents_json_lines=documents_json_lines,
        segmentation=segmentation,
        source=evidence.source,
        source_dropped=evidence.dropped,
    )
