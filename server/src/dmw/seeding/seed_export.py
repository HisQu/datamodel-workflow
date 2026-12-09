"""Export merged project items into a seed folder (`dmw-seed-export`).

Processes are authored inside DMW: an agent in a Thread proposes them as a change set, and
a curator reviews and merges it. Exporting writes those items, at one model version, into
a seed folder in the layout `dmw-seed-processes` loads (`process_seed.py`), so a process
made in one project becomes a reusable seed.

- **Exact bytes.** Each file is the item version's stored file, and its Git blob must equal
  the version, so every pin between exported items resolves when the seed is loaded again.
- **Provenance.** `provenance.json` beside `items/` records, per item, the version exported,
  the model version it came from, and the merged change set that brought that version with
  the Thread and Workflow the change set names (processes.md P-13).
- **Selection.** `all`, `kind:<kind>`, `id:<item id>`, or `with-dependencies:<item id>`: the
  item and every item its files name by ID, pinned or floating, transitively.
- **History** (`with_history`). Every merged change set that brought an earlier version of
  an exported item, restricted to the exported items, into `<history>/<commit>.json`, the
  folder `seed.json` names (`history/` by default; `change_set_history.py`): the seed
  replays it before `items/`, so pins to earlier versions (saved runs) resolve. A change
  set the seed's history already holds under its replay title (replayed on the exporting
  server under a new ID) is not written again, nor are the loader's own change sets for this
  seed (`Seed <name>: …`): loading the seed makes them again from its folders.
- **Library pins.** A project seed that names libraries gets its bindings artifact without
  them (`"libraries": {}`), and never in its history: a pin names a project on the
  exporting server, and the loader pins each library it loads (PG-5).

A file already in the seed for the same item ID is replaced under its own name, in
whichever item folder `seed.json` names it is in; a new item gets a file named after it in
the first item folder (`items/` without a `seed.json`).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw.content.public.process import BINDINGS_SCHEMA, ArtifactContent, ToolContent
from dmw.content.public.project import ITEM_KIND_LAYOUTS, ProjectItemKind, read_item_file
from dmw.content.public.versioning import canonical_json_bytes
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId
from dmw.kernel.json_forms import readable_json_bytes
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.seeding.change_set_history import (
    HISTORY_SUFFIX,
    export_history,
    history_bytes,
    read_history_folder,
    recorded_ids,
    recorded_titles,
)
from dmw.seeding.failures import SeedingFailedError
from dmw.seeding.loader_change_sets import change_set_title
from dmw.seeding.process_seed import (
    HISTORY_DIRECTORY,
    ITEM_DIRECTORY_KINDS,
    SEED_MANIFEST_FILE,
    git_blob_id,
    read_seed_manifest,
)
from dmw.seeding.seed_run_files import saved_run_heads

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence

    from pydantic import JsonValue

    from dmw.seeding.api_client import DmwApiClient, ItemEntry, ItemVersionOrigin
    from dmw.seeding.process_seed import SeedManifest

PROVENANCE_FILE: Final = "provenance.json"
PROVENANCE_FORMAT: Final = "dmw-seed-provenance/1"
ITEM_ID_PATTERN: Final = re.compile(
    r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[89ab][0-9a-f]{3}-[0-9a-f]{12}"
)
"""An item ID anywhere in a file: how a file names the items it pins or reads."""
_FOLDER_OF_KIND: Final = {kind: folder for folder, kind in ITEM_DIRECTORY_KINDS.items()}
_MAXIMUM_SLUG_LENGTH: Final = 60


@dataclass(frozen=True, slots=True)
class ItemSelection:
    """Which items to export; terms are joined by commas and add up."""

    everything: bool
    kinds: frozenset[ProjectItemKind]
    item_ids: frozenset[str]
    with_dependencies: frozenset[str]

    @classmethod
    def parse(cls, text: str) -> ItemSelection:
        everything = False
        kinds: set[ProjectItemKind] = set()
        item_ids: set[str] = set()
        with_dependencies: set[str] = set()
        for term in (part.strip() for part in text.split(",")):
            name, _, value = term.partition(":")
            if term == "all":
                everything = True
            elif name == "kind" and value in ProjectItemKind:
                kinds.add(ProjectItemKind(value))
            elif name in {"id", "with-dependencies"} and _is_item_id(value):
                (item_ids if name == "id" else with_dependencies).add(value)
            else:
                message = (
                    f"{term!r} selects no items: use all, kind:<kind>, id:<item id> or "
                    "with-dependencies:<item id>, joined by commas."
                )
                raise SeedingFailedError(message)
        return cls(everything, frozenset(kinds), frozenset(item_ids), frozenset(with_dependencies))

    def selects_kind(self, kind: str) -> bool:
        """Whether every item of the kind is selected, as `all` or `kind:<kind>`."""
        return self.everything or kind in {selected.value for selected in self.kinds}


@dataclass(frozen=True, slots=True)
class ExportedItem:
    entry: ItemEntry
    path: Path
    """Relative to the seed folder."""
    made_by: str
    """Where the version came from, in words, for the report."""


@dataclass(frozen=True, slots=True)
class ExportReport:
    model_version: str
    items: tuple[ExportedItem, ...]
    history: Path | None = None
    """The history file written, relative to the seed folder."""


def export_items(  # noqa: PLR0913 - the source, the selection, then where and how
    api: DmwApiClient,
    *,
    project_name: str,
    selection: ItemSelection,
    seed_directory: Path,
    version: str | None = None,
    with_history: bool = False,
) -> ExportReport:
    """Write the selected items of the project's model version (the latest if `version` is
    `None`) into `seed_directory`, with their provenance, and their history if asked."""
    project_id = api.library_named(project_name).id
    latest = CollectionVersionRef.parse(api.project_content(project_id).latest_version)
    commit = version or str(latest.commit)
    entries = {entry.item_id: entry for entry in api.items(project_id, commit)}
    files: dict[str, bytes] = {}

    def file_of(item_id: str) -> bytes:
        if item_id not in files:
            entry = entries[item_id]
            content = api.item_file(entry.reference)
            if git_blob_id(content) != str(VersionRef.parse(entry.reference).version):
                message = f"The file of {entry.reference} is not the version it names."
                raise SeedingFailedError(message)
            files[item_id] = content
        return files[item_id]

    chosen = _selected(entries, selection, file_of)
    exported: list[ExportedItem] = []
    origins: dict[str, list[ItemVersionOrigin]] = {}
    provenance = _read_provenance(seed_directory)
    manifest = read_seed_manifest(seed_directory)
    seed_files = _SeedFiles(seed_directory, manifest.items)
    unpinned: set[str] = set()
    for item_id in sorted(chosen, key=lambda chosen_id: (entries[chosen_id].kind, chosen_id)):
        entry = entries[item_id]
        content = file_of(item_id)
        if manifest.libraries and entry.kind == ProjectItemKind.ARTIFACT and _is_bindings(content):
            content = _without_library_pins(content)
            unpinned.add(item_id)
        path = seed_files.path_for(entry, content)
        (seed_directory / path).parent.mkdir(parents=True, exist_ok=True)
        (seed_directory / path).write_bytes(content)
        origins[item_id] = api.item_origins(project_id, item_id, commit)
        origin = _origin_of(origins[item_id], entry.reference)
        provenance[item_id] = _provenance_entry(entry, path, project_name, commit, origin)
        exported.append(ExportedItem(entry, path, _made_by_text(origin)))
    _write_provenance(seed_directory, provenance)
    history = None
    if with_history:
        history = _write_history(
            api,
            seed_directory,
            manifest,
            project_id=project_id,
            project_name=project_name,
            commit=commit,
            origins=origins,
            keeps=lambda kind, item_id: (
                item_id not in unpinned and (item_id in chosen or selection.selects_kind(kind))
            ),
        )
    if history is not None and manifest.history is None:
        manifest = manifest.model_copy(update={"history": HISTORY_DIRECTORY})
    (seed_directory / SEED_MANIFEST_FILE).write_bytes(
        readable_json_bytes(
            manifest.model_dump(mode="json", exclude_defaults=True) | {"format": manifest.format}
        )
    )
    return ExportReport(
        model_version=f"{latest.collection_id}@{commit}", items=tuple(exported), history=history
    )


def _write_history(  # noqa: PLR0913 - the source, then what was exported
    api: DmwApiClient,
    seed_directory: Path,
    manifest: SeedManifest,
    *,
    project_id: str,
    project_name: str,
    commit: str,
    origins: Mapping[str, Sequence[ItemVersionOrigin]],
    keeps: Callable[[str, str], bool],
) -> Path | None:
    """The history file written, relative to the seed; `None` if nothing is new."""
    history_directory = manifest.history or HISTORY_DIRECTORY
    folder = seed_directory / history_directory
    earlier = read_history_folder(folder) if folder.is_dir() else ()
    history = export_history(
        api,
        project_id=project_id,
        project_name=project_name,
        model_version=commit,
        origins=origins,
        keeps=keeps,
        recorded_before=recorded_ids(earlier),
        recorded_titles=recorded_titles(earlier),
        loader_title_prefix=change_set_title(seed_directory.resolve().name, ""),
        heads=saved_run_heads(seed_directory, manifest),
    )
    if not history.change_sets:
        return None
    # Histories replay in file-name order, so each new file is numbered after the others.
    number = len(list(folder.glob(f"*{HISTORY_SUFFIX}"))) + 1 if folder.is_dir() else 1
    path = Path(history_directory) / f"{number:02d}-{commit[:12]}{HISTORY_SUFFIX}"
    folder.mkdir(parents=True, exist_ok=True)
    (seed_directory / path).write_bytes(history_bytes(history))
    return path


def _is_bindings(content: bytes) -> bool:
    item = read_item_file(content).content
    return isinstance(item, ArtifactContent) and item.schema_name == BINDINGS_SCHEMA


def _without_library_pins(content: bytes) -> bytes:
    stored = json.loads(content)
    stored["content"]["libraries"] = {}
    return canonical_json_bytes(stored)


def _is_item_id(text: str) -> bool:
    try:
        ItemId.parse(text)
    except DmwError:
        return False
    return True


def _selected(
    entries: Mapping[str, ItemEntry], selection: ItemSelection, file_of: Callable[[str], bytes]
) -> set[str]:
    missing = (selection.item_ids | selection.with_dependencies) - entries.keys()
    if missing:
        message = f"The model version holds no item {', '.join(sorted(missing))}."
        raise SeedingFailedError(message)
    chosen = {
        item_id
        for item_id, entry in entries.items()
        if selection.everything or ProjectItemKind(entry.kind) in selection.kinds
    }
    chosen |= selection.item_ids
    visited: set[str] = set()
    pending = list(selection.with_dependencies)
    while pending:
        item_id = pending.pop()
        if item_id in visited:
            continue
        visited.add(item_id)
        named = set(ITEM_ID_PATTERN.findall(file_of(item_id).decode("utf-8", "replace")))
        pending.extend((named & entries.keys()) - visited)
    return chosen | visited


@dataclass(slots=True)
class _SeedFiles:
    """The seed's item files, read once per kind: which file holds which item, in any of
    the item folders `seed.json` names, and which names the first folder, where new items
    go, has taken."""

    seed_directory: Path
    item_folders: tuple[str, ...]
    _folders: dict[ProjectItemKind, tuple[dict[str, Path], set[str]]] = field(default_factory=dict)

    def path_for(self, entry: ItemEntry, content: bytes) -> Path:
        """The file already holding this item, or a new one named after it."""
        kind = ProjectItemKind(entry.kind)
        holders, taken = self._folder(kind)
        if entry.item_id in holders:
            return holders[entry.item_id]
        stem = re.sub(r"[^a-z0-9]+", "-", entry.name.lower())[:_MAXIMUM_SLUG_LENGTH].strip("-")
        stem = stem or entry.item_id
        item_content = read_item_file(content).content
        suffix = (
            item_content.file_suffix
            if isinstance(item_content, ArtifactContent | ToolContent)
            else ITEM_KIND_LAYOUTS[kind].suffix
        )
        name, number = f"{stem}{suffix}", 2
        while name in taken:
            name, number = f"{stem}-{number}{suffix}", number + 1
        taken.add(name)
        path = Path(self.item_folders[0]) / _FOLDER_OF_KIND[kind] / name
        holders[entry.item_id] = path
        return path

    def _folder(self, kind: ProjectItemKind) -> tuple[dict[str, Path], set[str]]:
        if kind not in self._folders:
            holders: dict[str, Path] = {}
            taken: set[str] = set()
            for position, item_folder in enumerate(self.item_folders):
                folder = self.seed_directory / item_folder / _FOLDER_OF_KIND[kind]
                for existing in sorted(folder.glob("*")) if folder.is_dir() else ():
                    if position == 0:
                        taken.add(existing.name)
                    try:
                        item_id = str(read_item_file(existing.read_bytes()).item_id)
                    except DmwError:
                        continue
                    holders.setdefault(item_id, existing.relative_to(self.seed_directory))
            self._folders[kind] = (holders, taken)
        return self._folders[kind]


def _origin_of(origins: Sequence[ItemVersionOrigin], reference: str) -> ItemVersionOrigin | None:
    return next((origin for origin in origins if origin.reference == reference), None)


def _provenance_entry(
    entry: ItemEntry,
    path: Path,
    project_name: str,
    commit: str,
    origin: ItemVersionOrigin | None,
) -> JsonValue:
    made_by = None if origin is None else origin.made_by
    return {
        "kind": entry.kind,
        "name": entry.name,
        "file": path.as_posix(),
        "reference": entry.reference,
        "exported_from": {"project": project_name, "model_version": commit},
        "introduced_in": None if origin is None else origin.introduced_in,
        "made_by": None if made_by is None else made_by.model_dump(mode="json"),
    }


def _made_by_text(origin: ItemVersionOrigin | None) -> str:
    if origin is None or origin.made_by is None:
        return "not merged from a change set"
    made_by = origin.made_by
    if made_by.thread is None:
        return f"change set {made_by.change_set_id}, made by a person"
    return f"change set {made_by.change_set_id} from Thread {made_by.thread}"


def _read_provenance(seed_directory: Path) -> dict[str, JsonValue]:
    path = seed_directory / PROVENANCE_FILE
    if not path.is_file():
        return {}
    document = json.loads(path.read_bytes())
    if not isinstance(document, dict) or document.get("format") != PROVENANCE_FORMAT:
        message = f"{path} is not a {PROVENANCE_FORMAT} file."
        raise SeedingFailedError(message)
    items = document.get("items")
    return dict(items) if isinstance(items, dict) else {}


def _write_provenance(seed_directory: Path, items: Mapping[str, JsonValue]) -> None:
    document: JsonValue = {"format": PROVENANCE_FORMAT, "items": dict(items)}
    seed_directory.mkdir(parents=True, exist_ok=True)
    (seed_directory / PROVENANCE_FILE).write_bytes(readable_json_bytes(document))
