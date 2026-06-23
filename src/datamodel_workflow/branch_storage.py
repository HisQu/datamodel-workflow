from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field
from pymongo.errors import DuplicateKeyError

from MongoDBAPI.annotated import AnnotatedRegestCreate, AnnotatedRegestInDB
from MongoDBAPI import collection_scopes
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
