from __future__ import annotations

import json
from functools import cache
from pathlib import Path
from typing import Any
from collections.abc import Iterable
from pydantic import BaseModel, ConfigDict, ValidationError
from datamodel_workflow.core.context import SourcePath, StableId


from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest


class OntologyManifestError(InvalidRequest):
    pass


class OntologyFileManifestEntry(BaseModel):
    """A configured file in the retained RG Git publication interface."""

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    id: StableId
    label: str
    filename: SourcePath
    raw_path: SourcePath
    processed_path: SourcePath
    generation_context: bool = False


MANIFEST_PATH = Path(__file__).with_name("ontology_file_manifest.json")


@cache
def ontology_file_manifest() -> tuple[OntologyFileManifestEntry, ...]:
    payload = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    raw_entries = payload.get("files")
    if not isinstance(raw_entries, list) or not raw_entries:
        raise IntegrityViolation("Ontology file manifest must define files.")

    try:
        entries = tuple(
            OntologyFileManifestEntry.model_validate(item) for item in raw_entries
        )
    except ValidationError:
        raise IntegrityViolation(
            "Ontology file manifest contains invalid file fields."
        ) from None
    _validate_manifest(entries)
    return entries


def ontology_manifest_payload() -> dict[str, Any]:
    return {"files": [entry.model_dump() for entry in ontology_file_manifest()]}


def ontology_file_ids() -> set[str]:
    return {entry.id for entry in ontology_file_manifest()}


def manifest_by_id() -> dict[str, OntologyFileManifestEntry]:
    return {entry.id: entry for entry in ontology_file_manifest()}


def generation_context_entry() -> OntologyFileManifestEntry:
    matches = [entry for entry in ontology_file_manifest() if entry.generation_context]
    if len(matches) != 1:
        raise IntegrityViolation(
            "Ontology file manifest must define exactly one generation context file."
        )
    return matches[0]


def validate_complete_file_ids(uploaded_ids: Iterable[str]) -> None:
    expected_ids = ontology_file_ids()
    ids = tuple(uploaded_ids)
    if len(ids) != len(set(ids)):
        raise OntologyManifestError(
            "Ontology file IDs must be unique.",
            code="ontology.manifest.file_ids_duplicate",
        )
    provided_ids = set(ids)
    unknown_ids = sorted(provided_ids - expected_ids)
    missing_ids = sorted(expected_ids - provided_ids)
    if unknown_ids:
        raise OntologyManifestError(
            "Unknown ontology file id(s): " + ", ".join(unknown_ids),
            code="ontology.manifest.file_ids_unknown",
        )
    if missing_ids:
        raise OntologyManifestError(
            "Missing ontology file id(s): " + ", ".join(missing_ids),
            code="ontology.manifest.file_ids_missing",
        )


def _validate_manifest(entries: tuple[OntologyFileManifestEntry, ...]) -> None:
    _require_unique("id", [entry.id for entry in entries])
    _require_unique("filename", [entry.filename for entry in entries])
    _require_unique("raw_path", [entry.raw_path for entry in entries])
    _require_unique("processed_path", [entry.processed_path for entry in entries])
    generation_contexts = [entry for entry in entries if entry.generation_context]
    if len(generation_contexts) != 1:
        raise IntegrityViolation(
            "Ontology file manifest must define exactly one generation context file."
        )


def _require_unique(label: str, values: list[str]) -> None:
    duplicates = sorted({value for value in values if values.count(value) > 1})
    if duplicates:
        raise IntegrityViolation(
            f"Ontology file manifest has duplicate {label} value(s): "
            + ", ".join(duplicates)
        )
