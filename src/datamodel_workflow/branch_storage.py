from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field
from pymongo.errors import DuplicateKeyError

from MongoDBAPI import collection_scopes, ontologies as mongo_ontologies
from MongoDBAPI.annotated import AnnotatedRegestCreate, AnnotatedRegestInDB
from MongoDBAPI.database_connector import get_collection
from MongoDBAPI.ontologies import OntologyCreate, OntologyInDB

logger = logging.getLogger(__name__)

DB_NAME = os.getenv("MONGO_DB", "UserData")
BASE_ANNOTATION_COLLECTION = os.getenv("ANNOTATION_COLLECTION", "annotations")
BASE_ONTOLOGY_COLLECTION = os.getenv("ONTOLOGIES_COLLECTION", "ontologies")
BRANCH_REGISTRY_COLLECTION = os.getenv(
    "ONTOLOGY_BRANCHES_COLLECTION", "ontology_branches"
)
MAIN_BRANCH = "main"
INITIAL_BRANCH_VERSION = "0.1.0"


class BranchValidationError(ValueError):
    pass


class BranchNotFoundError(LookupError):
    pass


class BranchAlreadyExistsError(ValueError):
    pass


class OntologyBranchInDB(BaseModel):
    branch_slug: str
    branch_name: str
    github_branch: str
    annotation_collection: str
    ontology_collection: str
    latest_version: str = INITIAL_BRANCH_VERSION
    status: str = "active"
    creator_id: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    model_config = ConfigDict(populate_by_name=True, arbitrary_types_allowed=True)


@dataclass(frozen=True)
class BranchContext:
    branch_slug: str
    github_branch: str
    annotation_collection: str
    ontology_collection: str


@dataclass
class BranchImportResult:
    source_branch: str
    target_branch: str
    target_version: str
    requested_count: int
    imported_regest_ids: list[str] = field(default_factory=list)
    skipped_existing_regest_ids: list[str] = field(default_factory=list)
    missing_regest_ids: list[str] = field(default_factory=list)
    failed_regest_ids: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def imported_count(self) -> int:
        return len(self.imported_regest_ids)

    @property
    def skipped_existing_count(self) -> int:
        return len(self.skipped_existing_regest_ids)

    @property
    def missing_count(self) -> int:
        return len(self.missing_regest_ids)

    @property
    def failed_count(self) -> int:
        return len(self.failed_regest_ids)

    def model_dump(self) -> dict[str, Any]:
        return {
            "source_branch": self.source_branch,
            "target_branch": self.target_branch,
            "target_version": self.target_version,
            "requested_count": self.requested_count,
            "imported_count": self.imported_count,
            "skipped_existing_count": self.skipped_existing_count,
            "missing_count": self.missing_count,
            "failed_count": self.failed_count,
            "imported_regest_ids": self.imported_regest_ids,
            "skipped_existing_regest_ids": self.skipped_existing_regest_ids,
            "missing_regest_ids": self.missing_regest_ids,
            "failed_regest_ids": self.failed_regest_ids,
            "errors": self.errors,
        }


def normalize_branch_slug(branch: str | None) -> str:
    slug = (branch or MAIN_BRANCH).strip().lower()
    if not slug:
        slug = MAIN_BRANCH
    validate_branch_slug(slug)
    return slug


def validate_branch_slug(branch_slug: str) -> str:
    try:
        return collection_scopes.validate_branch_slug(branch_slug)
    except ValueError as exc:
        raise BranchValidationError(
            "Branch slug must use lowercase letters, numbers, hyphen, or underscore "
            "and start with a lowercase letter or number."
        ) from exc


def collection_name_for_branch(base_collection: str, branch_slug: str) -> str:
    try:
        return collection_scopes.collection_name_for_branch(
            base_collection, branch_slug
        )
    except ValueError as exc:
        raise BranchValidationError(str(exc)) from exc


def annotation_collection_name(branch_slug: str) -> str:
    return collection_name_for_branch(BASE_ANNOTATION_COLLECTION, branch_slug)


def ontology_collection_name(branch_slug: str) -> str:
    return collection_name_for_branch(BASE_ONTOLOGY_COLLECTION, branch_slug)


def build_branch_context(branch: str | None) -> BranchContext:
    branch_slug = normalize_branch_slug(branch)
    return BranchContext(
        branch_slug=branch_slug,
        github_branch=branch_slug,
        annotation_collection=annotation_collection_name(branch_slug),
        ontology_collection=ontology_collection_name(branch_slug),
    )


async def _registry_collection():
    """Helper to get the branch registry collection, ensuring it exists."""
    collection = await get_collection(DB_NAME, BRANCH_REGISTRY_COLLECTION)
    if collection is None:
        raise RuntimeError("Ontology branch registry collection is unavailable.")
    return collection


async def ensure_branch_registry_indexes() -> None:
    """Create indexes on `ontology_branches` including unique `branch_slug`."""
    collection = await _registry_collection()
    await collection.create_index("branch_slug", unique=True)
    await collection.create_index("status")
    await collection.create_index("created_at")


async def ensure_branch_collections(branch: str | BranchContext) -> BranchContext:
    context = (
        branch if isinstance(branch, BranchContext) else build_branch_context(branch)
    )
    await collection_scopes.ensure_branch_collections(_scope_from_context(context))
    return context


async def ensure_main_branch() -> OntologyBranchInDB:
    await ensure_branch_registry_indexes()
    context = await ensure_branch_collections(MAIN_BRANCH)
    collection = await _registry_collection()
    now = datetime.now(timezone.utc)
    payload = {
        "branch_slug": MAIN_BRANCH,
        "branch_name": "Main",
        "github_branch": MAIN_BRANCH,
        "annotation_collection": context.annotation_collection,
        "ontology_collection": context.ontology_collection,
        "latest_version": INITIAL_BRANCH_VERSION,
        "status": "active",
        "created_at": now,
        "updated_at": now,
    }
    try:
        await collection.update_one(
            {"branch_slug": MAIN_BRANCH},
            {"$setOnInsert": payload},
            upsert=True,
        )
    except DuplicateKeyError:
        pass
    doc = await collection.find_one({"branch_slug": MAIN_BRANCH})
    if not doc:
        raise RuntimeError("Could not bootstrap main ontology branch.")
    doc.pop("_id", None)
    return OntologyBranchInDB(**doc)


async def list_branches() -> list[OntologyBranchInDB]:
    await ensure_main_branch()
    collection = await _registry_collection()
    cursor = collection.find({"status": {"$ne": "deleted"}}).sort("branch_slug", 1)
    branches: list[OntologyBranchInDB] = []
    async for doc in cursor:
        doc.pop("_id", None)
        branches.append(OntologyBranchInDB(**doc))
    return branches


async def get_branch(branch: str | None) -> OntologyBranchInDB:
    """Return the branch document for the given branch slug, or raise if not found."""
    branch_slug = normalize_branch_slug(branch)
    if branch_slug == MAIN_BRANCH:
        return await ensure_main_branch()
    collection = await _registry_collection()
    doc = await collection.find_one(
        {"branch_slug": branch_slug, "status": {"$ne": "deleted"}}
    )
    if not doc:
        raise BranchNotFoundError(f"Ontology branch '{branch_slug}' does not exist.")
    doc.pop("_id", None)
    return OntologyBranchInDB(**doc)


async def resolve_branch_context(branch: str | None) -> BranchContext:
    """
    Read ontology_branches, returns github branch and collection names
    (annotation and ontology) for the given branch slug.
    """
    branch_doc = await get_branch(branch)
    return BranchContext(
        branch_slug=branch_doc.branch_slug,
        github_branch=branch_doc.github_branch,
        annotation_collection=branch_doc.annotation_collection,
        ontology_collection=branch_doc.ontology_collection,
    )


async def create_branch_record(
    *,
    branch_slug: str,
    branch_name: str | None,
    creator_id: str | None,
    latest_version: str = INITIAL_BRANCH_VERSION,
) -> OntologyBranchInDB:
    branch_slug = normalize_branch_slug(branch_slug)
    if branch_slug == MAIN_BRANCH:
        raise BranchAlreadyExistsError("'main' already exists and cannot be recreated.")

    await ensure_branch_registry_indexes()
    context = await ensure_branch_collections(branch_slug)
    collection = await _registry_collection()
    now = datetime.now(timezone.utc)
    payload = {
        "branch_slug": branch_slug,
        "branch_name": (branch_name or branch_slug).strip() or branch_slug,
        "github_branch": branch_slug,
        "annotation_collection": context.annotation_collection,
        "ontology_collection": context.ontology_collection,
        "latest_version": latest_version,
        "status": "active",
        "creator_id": creator_id,
        "created_at": now,
        "updated_at": now,
    }
    try:
        await collection.insert_one(payload)
    except DuplicateKeyError as exc:
        raise BranchAlreadyExistsError(
            f"Ontology branch '{branch_slug}' already exists."
        ) from exc
    return OntologyBranchInDB(**payload)


async def update_branch_latest_version(branch: str, version: str) -> None:
    branch_slug = normalize_branch_slug(branch)
    collection = await _registry_collection()
    await collection.update_one(
        {"branch_slug": branch_slug},
        {
            "$set": {
                "latest_version": version,
                "updated_at": datetime.now(timezone.utc),
            }
        },
    )


def _semantic_version_key(version: str) -> tuple[int, ...]:
    normalized = str(version or "").strip().removeprefix("v")
    parts = normalized.split(".")
    try:
        return tuple(int(part) for part in parts)
    except ValueError as exc:
        raise BranchValidationError(
            f"Version '{version}' is not a valid semantic version."
        ) from exc


def _latest_annotation_by_semver(
    annotations: list[AnnotatedRegestInDB],
) -> AnnotatedRegestInDB:
    """Pick the newes annotation version per semver"""
    return max(
        annotations, key=lambda annotation: _semantic_version_key(annotation.version)
    )


async def list_annotated_regest_ids(context: BranchContext) -> list[str]:
    collection = await get_collection(DB_NAME, context.annotation_collection)
    if collection is None:
        raise RuntimeError(
            f"Annotation collection '{context.annotation_collection}' is unavailable."
        )
    ids = await collection.distinct("regest_id")
    return sorted({str(regest_id) for regest_id in ids if regest_id})


def _build_ontology_import_payload(
    source: OntologyInDB,
    *,
    target_version: str,
    creator_id: str,
) -> OntologyCreate:
    """
    Strip mongoid and created_at, change the version to that of the target
    ontology branch, and set the creator_id to the user performing the import.
    """
    payload = source.model_dump(
        exclude={"mongo_id", "created_at"},
        by_alias=False,
    )
    payload["version"] = target_version
    payload["creator_id"] = creator_id
    payload["annotations"] = []
    return OntologyCreate.model_validate(payload)


def _build_annotation_import_payload(
    source: AnnotatedRegestInDB,
    *,
    target_version: str,
    annotator_id: str,
    ontology_id: str | None,
) -> AnnotatedRegestCreate:
    """
    Strip mongoid and created_at, change the version to that of the target
    ontology branch, and set the annotator_id to the user performing the import.
    """
    payload = source.model_dump(
        exclude={"mongo_id", "created_at"},
        by_alias=False,
    )
    payload["version"] = target_version
    payload["annotator_id"] = annotator_id
    payload["ontology"] = (
        {"ontology_collection_id": ontology_id} if ontology_id else None
    )
    return AnnotatedRegestCreate.model_validate(payload)


async def import_latest_branch_examples(
    *,
    source_branch: str,
    target_branch: str,
    regest_ids: list[str] | None,
    creator_id: str,
    annotator_id: str,
) -> BranchImportResult:
    """
    Import the latest version of the selected annotated regests from source_branch
    into target_branch, populating a list of imported, skipped, missing and failed
    regest ids in the result.
    """
    source_slug = normalize_branch_slug(source_branch)
    target_slug = normalize_branch_slug(target_branch)
    if source_slug == target_slug:
        raise BranchValidationError("Source and target branch must be different.")

    # Get correct collectionnames for specified branches and get the latest version
    source_context = await resolve_branch_context(source_slug)
    target_branch_doc = await get_branch(target_slug)
    target_context = await resolve_branch_context(target_slug)
    target_version = target_branch_doc.latest_version

    requested_ids = (
        list(dict.fromkeys(regest_ids))
        if regest_ids is not None
        else await list_annotated_regest_ids(source_context)
    )

    # Intialize result summary; gets populated further down
    result = BranchImportResult(
        source_branch=source_context.branch_slug,
        target_branch=target_context.branch_slug,
        target_version=target_version,
        requested_count=len(requested_ids),
    )

    # For each regest import it if it exists in the source branch and doesn't already exist in the target branch
    for regest_id in requested_ids:
        try:
            source_annotations = await get_annotated_regests_by_regest_id(
                source_context, regest_id
            )
            if not source_annotations:
                result.missing_regest_ids.append(regest_id)
                continue

            target_annotation = await get_annotated_regest_by_id_and_version(
                target_context, regest_id, target_version
            )
            target_ontology = await get_ontology_by_id_and_version(
                target_context, regest_id, target_version
            )
            if target_annotation or target_ontology:
                result.skipped_existing_regest_ids.append(regest_id)
                continue

            # Get only the latest annotation (as if we fetch all the mapping to the new
            # version would not be possible) and also get the linked ontology if it exists
            source_annotation = _latest_annotation_by_semver(source_annotations)
            source_ontology: OntologyInDB | None = None
            if (
                source_annotation.ontology
                and source_annotation.ontology.ontology_collection_id
            ):
                source_ontology = await get_ontology_by_mongo_id(
                    source_context,
                    source_annotation.ontology.ontology_collection_id,
                )

            # Clean the entries of their collection specific fields,
            #  add the new ones and add them to the target branch
            new_ontology_id: str | None = None
            if source_ontology:
                ontology_payload = _build_ontology_import_payload(
                    source_ontology,
                    target_version=target_version,
                    creator_id=creator_id,
                )
                new_ontology_id = await add_ontology(target_context, ontology_payload)
                if not new_ontology_id:
                    raise RuntimeError("Could not create ontology copy.")

            annotation_payload = _build_annotation_import_payload(
                source_annotation,
                target_version=target_version,
                annotator_id=annotator_id,
                ontology_id=new_ontology_id,
            )
            new_annotation_id = await add_annotated_regest(
                target_context, annotation_payload
            )

            # Cleanup on fail, should never happen, but just in case
            if not new_annotation_id:
                if new_ontology_id:
                    await delete_ontology(target_context, new_ontology_id)
                raise RuntimeError("Could not create annotation copy.")

            # Cleanup on linking, should also never happen
            if new_ontology_id:
                link_error: str | None = None
                try:
                    linked = await update_ontology(
                        target_context,
                        regest_id,
                        target_version,
                        {
                            "annotations": [
                                {"annotations_collection_id": new_annotation_id}
                            ]
                        },
                    )
                except Exception as exc:
                    linked = False
                    logger.exception(
                        "Could not link imported ontology %s back to annotation %s.",
                        new_ontology_id,
                        new_annotation_id,
                    )
                    link_error = str(exc)
                if not linked:
                    message = (
                        f"Imported {regest_id}, but could not link ontology back "
                        "to annotation."
                    )
                    if link_error:
                        message = f"{message} {link_error}"
                    result.errors.append(message)

            result.imported_regest_ids.append(regest_id)
        except Exception as exc:
            logger.exception(
                "Failed to import regest %s from branch %s into branch %s.",
                regest_id,
                source_slug,
                target_slug,
            )
            result.failed_regest_ids.append(regest_id)
            result.errors.append(f"{regest_id}: {exc}")

    return result


def _scope_from_context(
    context: BranchContext,
) -> collection_scopes.AnnotationOntologyScope:
    return collection_scopes.AnnotationOntologyScope(
        db_name=DB_NAME,
        annotation_collection_name=context.annotation_collection,
        ontology_collection_name=context.ontology_collection,
        branch_slug=context.branch_slug,
    )


def _repository(
    context: BranchContext,
) -> collection_scopes.AnnotationOntologyRepository:
    return collection_scopes.create_annotation_ontology_repository(
        _scope_from_context(context)
    )


async def add_annotated_regest(
    context: BranchContext, annotation_data: AnnotatedRegestCreate
) -> Optional[str]:
    return await _repository(context).annotations.add_annotated_regest(annotation_data)


async def get_annotated_regest_by_id_and_version(
    context: BranchContext, regest_id: str, version: str
) -> Optional[AnnotatedRegestInDB]:
    return await _repository(context).annotations.get_by_regest_id_and_version(
        regest_id, version
    )


async def get_annotated_regests_by_regest_id(
    context: BranchContext, regest_id: str
) -> list[AnnotatedRegestInDB]:
    return await _repository(context).annotations.get_by_regest_id(regest_id)


async def get_annotated_regest_by_mongo_id(
    context: BranchContext, mongo_id: str
) -> Optional[AnnotatedRegestInDB]:
    return await _repository(context).annotations.get_by_mongo_id(mongo_id)


async def update_annotated_regest(
    context: BranchContext, regest_id: str, version: str, updates: dict[str, Any]
) -> bool:
    return await _repository(context).annotations.update(regest_id, version, updates)


async def delete_annotated_regest(
    context: BranchContext, regest_id: str, version: str
) -> bool:
    return await _repository(context).annotations.delete(regest_id, version)


async def delete_annotated_regest_by_mongo_id(
    context: BranchContext, mongo_id: str
) -> bool:
    return await _repository(context).annotations.delete_by_mongo_id(mongo_id)


async def add_ontology(
    context: BranchContext, ontology_data: OntologyCreate
) -> Optional[str]:
    return await _repository(context).ontologies.add_ontology(ontology_data)


async def get_ontology_by_id_and_version(
    context: BranchContext, regest_id: str, version: str
) -> Optional[OntologyInDB]:
    return await _repository(context).ontologies.get_by_regest_id_and_version(
        regest_id, version
    )


async def get_ontology_by_regest_id(
    context: BranchContext, regest_id: str
) -> list[OntologyInDB]:
    return await _repository(context).ontologies.get_by_regest_id(regest_id)


async def get_ontology_by_mongo_id(
    context: BranchContext, mongo_id: str
) -> Optional[OntologyInDB]:
    return await _repository(context).ontologies.get_by_mongo_id(mongo_id)


async def update_ontology(
    context: BranchContext, regest_id: str, version: str, updates: dict[str, Any]
) -> bool:
    return await _repository(context).ontologies.update(regest_id, version, updates)


async def delete_ontology(context: BranchContext, mongo_id: str) -> bool:
    return await _repository(context).ontologies.delete(mongo_id)


async def get_ontology_by_fulltext(
    context: BranchContext,
    query: dict,
    page: int,
    page_size: int,
    scoring_option: str = "constant",
) -> Optional[list[dict[str, Any]]]:
    return await mongo_ontologies.get_ontology_by_fulltext(
        context, query, page, page_size, scoring_option=scoring_option
    )


async def count_ontology_by_fulltext(
    context: BranchContext, query: dict
) -> Optional[int]:
    return await mongo_ontologies.count_ontology_by_fulltext(
        context, query,
    )


async def get_ontologies_with_annotations(
    context: BranchContext,
    query: dict,
    header_annotation_labels: list[str],
    subentry_annotation_labels: list[str],
    page: int,
    page_size: int,
    scoring_option: str = "constant",
) -> tuple[list[dict[str, Any]], int]:
    return await mongo_ontologies.get_ontologies_with_annotations(
        context,
        query,
        header_annotation_labels,
        subentry_annotation_labels,
        page=page,
        page_size=page_size,
        scoring_option=scoring_option,
    )


async def get_regests_with_annotations(
    context: BranchContext,
    query: dict | None,
    header_annotation_labels: list[str],
    subentry_annotation_labels: list[str],
    page: int,
    page_size: int,
    scoring_option: str = "constant",
) -> tuple[list[dict[str, Any]], int]:
    return await mongo_ontologies.get_regests_with_annotations(
        context,
        query,
        header_annotation_labels,
        subentry_annotation_labels,
        page=page,
        page_size=page_size,
        scoring_option=scoring_option,
    )


async def get_regests_with_specific_annotations(
    context: BranchContext,
    query: dict | None,
    header_labels: list[str],
    header_values: list[str],
    subentry_labels: list[str],
    subentry_values: list[str],
    page: int,
    page_size: int,
    scoring_option: str = "constant",
) -> tuple[list[dict[str, Any]], int]:
    return await mongo_ontologies.specific_annotation_search(
        context,
        query,
        header_labels,
        header_values,
        subentry_labels,
        subentry_values,
        page,
        page_size,
        scoring_option,
    )