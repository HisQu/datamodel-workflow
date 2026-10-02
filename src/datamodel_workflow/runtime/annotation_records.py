"""Draft copies and deletion of annotations with their linked ontologies."""

from typing import Any

from MongoDBAPI.annotated import AnnotatedRegestCreate
from MongoDBAPI.database_connector import get_collection

from datamodel_workflow.runtime import ontology_branches as branch_storage
from datamodel_workflow.generation_placeholders import generation_placeholder_fields


async def copy_draft(
    context: branch_storage.BranchContext,
    source_annotation: Any,
    target_version: str,
    header_entities: list[dict[str, Any]],
    subentry_entities: list[dict[str, Any]],
) -> str | None:
    draft = AnnotatedRegestCreate(
        regest_id=source_annotation.regest_id,
        version=target_version,
        header_entities=header_entities,
        subentry_entities=subentry_entities,
        dependency=getattr(source_annotation, "dependency", None),
        **generation_placeholder_fields(),
    )
    return await branch_storage.add_annotated_regest(context, draft)


async def delete_linked_ontologies(
    context: branch_storage.BranchContext, annotation_id: str
) -> str | None:
    """Delete linked ontologies in order; return the first deletion that failed."""
    collection = await get_collection(
        branch_storage.DB_NAME, context.ontology_collection
    )
    linked = await collection.find(
        {"annotations": {"$elemMatch": {"annotations_collection_id": annotation_id}}}
    ).to_list(length=None)
    for ontology in linked:
        ontology_id = str(ontology["_id"])
        if not await branch_storage.delete_ontology(context, ontology_id):
            return ontology_id
    return None
