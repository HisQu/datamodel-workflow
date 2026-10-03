"""Immutable historical publication copies and their annotation links."""

from __future__ import annotations
from typing import Any
from MongoDBAPI.ontologies import OntologyCreate
from datamodel_workflow.runtime import ontology_branches as branch_storage
from ..generation_placeholders import clear_generation_placeholder_fields


def _build_published_ontology_create(
    *,
    source_ontology: Any,
    published_version: str,
    tbox: str,
    abox: str,
    annotations: list[dict[str, Any]] | None = None,
) -> OntologyCreate:
    """Copy a generated snippet into an immutable, newly published version."""
    payload = source_ontology.model_dump(
        exclude={"mongo_id", "created_at"},
        by_alias=False,
    )
    payload.update(
        {
            "version": published_version,
            "ontology_name": (
                f"Ontology for Regest {source_ontology.regest_id} v{published_version}"
            ),
            "tbox": tbox,
            "abox": abox,
            **clear_generation_placeholder_fields(),
        }
    )
    if annotations is not None:
        payload["annotations"] = annotations
    return OntologyCreate.model_validate(payload)


async def create_published_ontology_version(
    *,
    branch_context: branch_storage.BranchContext,
    source_ontology: Any,
    published_version: str,
    tbox: str,
    abox: str,
    annotations: list[dict[str, Any]] | None = None,
) -> Any | None:
    """Insert and verify a new ontology version without altering its source."""
    ontology_data = _build_published_ontology_create(
        source_ontology=source_ontology,
        published_version=published_version,
        tbox=tbox,
        abox=abox,
        annotations=annotations,
    )
    created_id = await branch_storage.add_ontology(branch_context, ontology_data)
    if not created_id:
        return None
    return await branch_storage.get_ontology_by_id_and_version(
        branch_context,
        ontology_data.regest_id,
        published_version,
    )
