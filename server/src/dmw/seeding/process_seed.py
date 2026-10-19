"""A seed on disk (`server/seed/processes`, `server/seed/annual-reports`): item files in
`items/`, one folder per item kind, an optional second layer in `prepared/` in the same
layout, and an optional corpus with its segmentation (seed/processes/README.md, "Folder
layout"; build plan M2-B4).

Each layer is loaded as its own change set, `items/` first. `corpus/` holds the corpus's
`segmentation.json`, optionally `corpus.json` with its name, and optionally
`documents.jsonl`. A corpus without documents starts empty: the annual-reports seed's
corpus is filled by its "Ingest a report" Workflow, one reviewed import per report."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.content import ProjectItemKind, SegmentationConfiguration, read_item_file
from dmw.kernel.errors import DmwError
from dmw.seeding.failures import SeedingFailedError

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.content import ItemFile

ITEM_DIRECTORY_KINDS: Final = {
    "ontology-modules": ProjectItemKind.ONTOLOGY_MODULE,
    "shapes": ProjectItemKind.SHAPES,
    "competency-questions": ProjectItemKind.COMPETENCY_QUESTION,
    "few-shot-examples": ProjectItemKind.FEW_SHOT_EXAMPLE,
    "label-lists": ProjectItemKind.LABEL_LIST,
    "prompts": ProjectItemKind.PROMPT,
    "steps": ProjectItemKind.STEP,
    "workflows": ProjectItemKind.WORKFLOW,
    "tools": ProjectItemKind.TOOL,
    "skills": ProjectItemKind.SKILL,
    "artifacts": ProjectItemKind.ARTIFACT,
    "capability-overrides": ProjectItemKind.CAPABILITY_OVERRIDES,
}
"""The folders under `items/` and the kind of item each holds."""
ITEMS_DIRECTORY: Final = "items"
PREPARED_DIRECTORY: Final = "prepared"
CORPUS_DIRECTORY: Final = "corpus"
CORPUS_DOCUMENTS_FILE: Final = "documents.jsonl"
CORPUS_SEGMENTATION_FILE: Final = "segmentation.json"
CORPUS_DESCRIPTION_FILE: Final = "corpus.json"
"""`{"name": …}`; without it the corpus has the MVP 1 seed's name."""
CORPUS_NAME: Final = "Fictional register of Valdoria"


@dataclass(frozen=True, slots=True)
class SeedItem:
    path: Path
    file: ItemFile
    stored_as_written: bool
    """Definitions are stored byte for byte, so their Git blob is known before storing and
    pins to them resolve; RDF graphs and examples are stored in canonical form."""
    blob: str
    """The Git blob ID of the file's bytes: the version a pin names."""

    @property
    def kind(self) -> ProjectItemKind:
        return self.file.content.item_kind


@dataclass(frozen=True, slots=True)
class CorpusSeed:
    name: str
    documents_json_lines: bytes | None
    """`None`: the corpus starts empty."""
    segmentation: SegmentationConfiguration


class ExistingItemPolicy(StrEnum):
    """What a layer does with an item the project already has."""

    KEEP = "keep"
    """Leave it at whatever version it has, even if the team changed it since."""
    REPLACE_DEFINITION = "replace_definition"
    """Replace a definition at another version by the layer's; keep other kinds (their
    stored form is canonical, so their version cannot be compared with the file)."""


@dataclass(frozen=True, slots=True)
class SeedLayer:
    """One folder of item files, loaded as one change set."""

    name: str
    items: tuple[SeedItem, ...]
    existing_items: ExistingItemPolicy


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

    @property
    def items(self) -> tuple[SeedItem, ...]:
        """Every layer's items, in loading order."""
        return tuple(item for layer in self.layers for item in layer.items)


def read_process_seed(directory: Path, *, with_prepared: bool = False) -> ProcessSeed:
    """The seed in `directory`, with its `prepared/` layer if `with_prepared`;
    `SeedingFailedError` naming the file if any is not what its folder says, or two items
    of one layer share an ID. A later layer gives an item of an earlier one a new version
    by declaring the same ID."""
    if not directory.is_dir():
        message = f"No seed folder at {directory}. Name it with --seed-directory."
        raise SeedingFailedError(message)
    layers = [_seed_layer(directory / ITEMS_DIRECTORY, ExistingItemPolicy.KEEP)]
    prepared = directory / PREPARED_DIRECTORY
    if with_prepared:
        if not prepared.is_dir():
            message = f"The seed {directory} has no {PREPARED_DIRECTORY}/ folder to load."
            raise SeedingFailedError(message)
        layers.append(_seed_layer(prepared, ExistingItemPolicy.REPLACE_DEFINITION))
    corpus_directory = directory / CORPUS_DIRECTORY
    return ProcessSeed(
        name=directory.resolve().name,
        layers=tuple(layers),
        corpus=_corpus_seed(corpus_directory) if corpus_directory.is_dir() else None,
        curated_kinds=_kinds_in(directory / ITEMS_DIRECTORY)
        | _kinds_in(prepared)
        | {ProjectItemKind.CAPABILITY_OVERRIDES},
    )


def _kinds_in(directory: Path) -> frozenset[ProjectItemKind]:
    """The kinds of a layer's folders that hold a file, without reading the files."""
    return frozenset(
        kind
        for folder, kind in ITEM_DIRECTORY_KINDS.items()
        if any(path.is_file() for path in (directory / folder).glob("*"))
    )


def _seed_layer(directory: Path, existing_items: ExistingItemPolicy) -> SeedLayer:
    items = tuple(
        _seed_item(path, kind)
        for folder, kind in ITEM_DIRECTORY_KINDS.items()
        for path in sorted((directory / folder).glob("*"))
        if path.is_file()
    )
    item_ids = [item.file.item_id for item in items]
    if len(set(item_ids)) != len(item_ids):
        message = f"Two seed items in {directory} declare the same item ID."
        raise SeedingFailedError(message)
    return SeedLayer(name=directory.name, items=items, existing_items=existing_items)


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
        blob=git_blob_id(content),
    )


def _corpus_seed(directory: Path) -> CorpusSeed:
    segmentation_path = directory / CORPUS_SEGMENTATION_FILE
    documents_path = directory / CORPUS_DOCUMENTS_FILE
    description_path = directory / CORPUS_DESCRIPTION_FILE
    try:
        segmentation = SegmentationConfiguration.model_validate(
            json.loads(segmentation_path.read_bytes())
        )
        documents = documents_path.read_bytes() if documents_path.is_file() else None
        name = (
            str(json.loads(description_path.read_bytes())["name"])
            if description_path.is_file()
            else CORPUS_NAME
        )
    except (OSError, ValueError, KeyError) as error:  # a ValidationError is a ValueError
        message = f"The seed corpus in {directory} cannot be read: {error}"
        raise SeedingFailedError(message) from error
    return CorpusSeed(name=name, documents_json_lines=documents, segmentation=segmentation)
