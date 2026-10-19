"""The seed on disk (`server/seed/processes`): item files, one folder per item kind, and a
corpus of documents with its segmentation (seed/processes/README.md, "Folder layout")."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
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
}
"""The folders under `items/` and the kind of item each holds."""
ITEMS_DIRECTORY: Final = "items"
CORPUS_DIRECTORY: Final = "corpus"
CORPUS_DOCUMENTS_FILE: Final = "documents.jsonl"
CORPUS_SEGMENTATION_FILE: Final = "segmentation.json"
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
    documents_json_lines: bytes
    segmentation: SegmentationConfiguration


@dataclass(frozen=True, slots=True)
class ProcessSeed:
    items: tuple[SeedItem, ...]
    corpus: CorpusSeed


def read_process_seed(directory: Path) -> ProcessSeed:
    """The seed in `directory`; `SeedingFailedError` naming the file if any is not what its
    folder says, or two items share an ID."""
    if not directory.is_dir():
        message = f"No seed folder at {directory}. Name it with --seed-directory."
        raise SeedingFailedError(message)
    items = tuple(
        _seed_item(path, kind)
        for folder, kind in ITEM_DIRECTORY_KINDS.items()
        for path in sorted((directory / ITEMS_DIRECTORY / folder).glob("*"))
        if path.is_file()
    )
    item_ids = [item.file.item_id for item in items]
    if len(set(item_ids)) != len(item_ids):
        message = "Two seed items declare the same item ID."
        raise SeedingFailedError(message)
    return ProcessSeed(items=items, corpus=_corpus_seed(directory / CORPUS_DIRECTORY))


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
    try:
        segmentation = SegmentationConfiguration.model_validate(
            json.loads(segmentation_path.read_bytes())
        )
        documents = (directory / CORPUS_DOCUMENTS_FILE).read_bytes()
    except (OSError, ValueError) as error:  # a ValidationError is a ValueError
        message = f"The seed corpus in {directory} cannot be read: {error}"
        raise SeedingFailedError(message) from error
    return CorpusSeed(name=CORPUS_NAME, documents_json_lines=documents, segmentation=segmentation)
