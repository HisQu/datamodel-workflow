from __future__ import annotations

import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any, Iterable


class OntologyManifestError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class OntologyFileManifestEntry:
    id: str
    label: str
    filename: str
    raw_path: str
    processed_path: str
    editable: bool = True
    merge_target: bool = False
    generation_context: bool = False

    def model_dump(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "label": self.label,
            "filename": self.filename,
            "raw_path": self.raw_path,
            "processed_path": self.processed_path,
            "editable": self.editable,
            "merge_target": self.merge_target,
            "generation_context": self.generation_context,
        }


MANIFEST_PATH = Path(__file__).with_name("ontology_file_manifest.json")


@cache
def ontology_file_manifest() -> tuple[OntologyFileManifestEntry, ...]:
    payload = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    raw_entries = payload.get("files")
    if not isinstance(raw_entries, list) or not raw_entries:
        raise OntologyManifestError("Ontology file manifest must define files.")

    entries = tuple(
        OntologyFileManifestEntry(
            id=str(item["id"]),
            label=str(item["label"]),
            filename=str(item["filename"]),
            raw_path=str(item["raw_path"]),
            processed_path=str(item["processed_path"]),
            editable=bool(item.get("editable", True)),
            merge_target=bool(item.get("merge_target", False)),
            generation_context=bool(item.get("generation_context", False)),
        )
        for item in raw_entries
    )
    _validate_manifest(entries)
    return entries


def ontology_manifest_payload() -> dict[str, Any]:
    return {"files": [entry.model_dump() for entry in ontology_file_manifest()]}


def ontology_file_ids() -> set[str]:
    return {entry.id for entry in ontology_file_manifest()}


def ontology_cache_paths() -> list[str]:
    paths: list[str] = []
    for entry in ontology_file_manifest():
        paths.extend([entry.raw_path, entry.processed_path])
    return paths


def manifest_by_id() -> dict[str, OntologyFileManifestEntry]:
    return {entry.id: entry for entry in ontology_file_manifest()}


def manifest_by_filename() -> dict[str, OntologyFileManifestEntry]:
    return {entry.filename: entry for entry in ontology_file_manifest()}


def generation_context_entry() -> OntologyFileManifestEntry:
    matches = [entry for entry in ontology_file_manifest() if entry.generation_context]
    if len(matches) != 1:
        raise OntologyManifestError(
            "Ontology file manifest must define exactly one generation context file."
        )
    return matches[0]


def validate_complete_file_ids(uploaded_ids: Iterable[str]) -> None:
    expected_ids = ontology_file_ids()
    provided_ids = set(uploaded_ids)
    unknown_ids = sorted(provided_ids - expected_ids)
    missing_ids = sorted(expected_ids - provided_ids)
    if unknown_ids:
        raise OntologyManifestError(
            "Unknown ontology file id(s): " + ", ".join(unknown_ids)
        )
    if missing_ids:
        raise OntologyManifestError(
            "Missing ontology file id(s): " + ", ".join(missing_ids)
        )


def _validate_manifest(entries: tuple[OntologyFileManifestEntry, ...]) -> None:
    _require_unique("id", [entry.id for entry in entries])
    _require_unique("filename", [entry.filename for entry in entries])
    _require_unique("raw_path", [entry.raw_path for entry in entries])
    _require_unique("processed_path", [entry.processed_path for entry in entries])
    merge_targets = [entry for entry in entries if entry.merge_target]
    if len(merge_targets) != 1:
        raise OntologyManifestError(
            "Ontology file manifest must define exactly one default merge target."
        )
    generation_contexts = [entry for entry in entries if entry.generation_context]
    if len(generation_contexts) != 1:
        raise OntologyManifestError(
            "Ontology file manifest must define exactly one generation context file."
        )


def _require_unique(label: str, values: list[str]) -> None:
    duplicates = sorted({value for value in values if values.count(value) > 1})
    if duplicates:
        raise OntologyManifestError(
            f"Ontology file manifest has duplicate {label} value(s): "
            + ", ".join(duplicates)
        )
