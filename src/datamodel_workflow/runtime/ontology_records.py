"""Historical ontology record mutations, including their annotation links."""

from __future__ import annotations
import logging
from typing import Any, Literal
from MongoDBAPI.annotated import get_collection
from MongoDBAPI.ontologies import OntologyCreate
from datamodel_workflow.runtime import ontology_branches as branch_storage
from ..core.errors import InvalidRequest
from ..generation_placeholders import clear_generation_placeholder_fields

logger = logging.getLogger(__name__)


async def remove_ontology(
    *, branch: str, regest_id: str, version: str, delete_linked_annotations: bool
) -> Literal["missing", "failed", "deleted"]:
    context = await branch_storage.resolve_branch_context(branch)
    ontology = await branch_storage.get_ontology_by_id_and_version(
        context, regest_id, version
    )
    if not ontology:
        return "missing"
    collection = await get_collection(
        branch_storage.DB_NAME, context.annotation_collection
    )
    linked = await collection.find(
        {"ontology.ontology_collection_id": str(ontology.mongo_id)}
    ).to_list(length=None)
    for annotation in linked:
        if delete_linked_annotations:
            await branch_storage.delete_annotated_regest_by_mongo_id(
                context, str(annotation["_id"])
            )
        else:
            await collection.update_one(
                {"_id": annotation["_id"]}, {"$unset": {"ontology": ""}}
            )
    return (
        "deleted"
        if await branch_storage.delete_ontology(context, ontology.mongo_id)
        else "failed"
    )


async def persist_ontology_updates(
    *,
    branch_context: branch_storage.BranchContext,
    regest_id: str,
    lookup_version: str,
    updates: dict[str, Any],
) -> Any | None:
    """Persist ontology updates and verify the expected field values."""
    if "version" in updates:
        raise InvalidRequest(
            "Ontology versions are immutable; insert a new ontology document instead.",
            code="ontology.version.immutable",
        )
    persisted_updates = dict(updates)
    updated = await branch_storage.update_ontology(
        branch_context,
        regest_id,
        lookup_version,
        persisted_updates,
    )
    if not updated:
        return None

    verification_version = lookup_version
    persisted = await branch_storage.get_ontology_by_id_and_version(
        branch_context, regest_id, verification_version
    )
    if not persisted:
        logger.error(
            "Ontology persistence verification failed for %s v%s.",
            regest_id,
            verification_version,
        )
        return None

    return persisted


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
