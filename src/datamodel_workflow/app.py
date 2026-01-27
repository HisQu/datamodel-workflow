import asyncio
import base64
import datetime
import json
from typing import Dict, Optional
import os
import sys
import logging
from pydantic import BaseModel
import requests
from dotenv import load_dotenv

from fastapi import Body, Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
import requests_cache
from . import auth
from .auth import get_current_user

from MongoDBAPI import RG_raw as rg_raw
from MongoDBAPI import annotated
from MongoDBAPI.annotated import AnnotatedRegestCreate
from MongoDBAPI import ontologies
from MongoDBAPI.database_connector import close_mongo_client, get_collection
from ner.scripts.ner_pipeline import run_ner_pipeline, PipelineResult

from rg_ontology_processor import process_file, process_omn_content, process_ttl_content
from rg_ontology_processor.generate_annotation_guidelines import generate_guidelines_from_string

from opa.generation_methods import generate_ontology_snippet, regenerate_ontology_snippet

import uuid
from datetime import datetime, timedelta, date


load_dotenv()

DB_NAME = os.getenv("MONGO_DB", "UserData")
RAW_COLLECTION_NAME = os.getenv("RG_RAW_COLLECTION", "RG_raw")
ANNOTATED_COLLECTION_NAME = os.getenv("ANNOTATION_COLLECTION", "annotations")
ONTOLOGY_COLLECTION_NAME = os.getenv("ONTOLOGIES_COLLECTION", "ontologies")

# Configure Logging (Adjust level as needed: INFO or DEBUG)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

app = FastAPI()
ALLOWED_ORIGINS = os.getenv("ALLOWED_ORIGINS", "*").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(auth.router, prefix="/auth", tags=["auth"])
app.add_event_handler(
    "startup", lambda: asyncio.create_task(auth.ensure_auth_indexes())
)

# GitHub API configuration
GITHUB_API_URL = "https://api.github.com"
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")

# Same for annotion and ontology repo
REPO_OWNER = "HisQu"
VERSION_FILE = "VERSION"
CHANGELOG_FILE = "CHANGELOG.md"

# Annotation repo info
ANNOTATION_REPO_NAME = "annotation_guidelines"
ANNOTATION_FILE_PATH = "annotation_guidelines.md"

# Ontology repo info
ONTOLOGY_REPO_NAME = "Ontology-Development"
ONTOLOGY_TTL_RAW = "files/raw/rg_ontology.ttl"
ONTOLOGY_OMN_RAW = "files/raw/rg_ontology.omn"
ONTOLOGY_TTL_PROCESSED = "files/processed/rg_ontology.ttl"
ONTOLOGY_OMN_PROCESSED = "files/processed/rg_ontology.owl" # OMN to OWL is intended

# New annotations that reside in the onto repo
ANNOTATION_GUIDELINES_PATH = "files/guidelines/rg_annotation_guidelines.md"


# This could be handy for later if we add user authentication
COMMITTER = {"name": "Patrick Stahl", "email": "patrick.stahl@uni-jena.de"}
CACHE_PATH = os.getenv("GITHUB_CACHE_PATH", "/tmp/github_cache.sqlite")
session = requests_cache.CachedSession(
    CACHE_PATH,
    expire_after=1800,
    allowable_methods=("GET, "),
    allowable_codes=(200, 203, 300, 301, 308),
    stale_if_error=True,
)


# Pydantic models for request/response validation
class RegestUpdate(BaseModel):
    header: Optional[Dict] = None
    full_text: Optional[str] = None
    subentries: Optional[Dict] = None
    ontology: Optional[Dict] = None
    competency_questions: Optional[list] = None
    annotation_guideline_delta: Optional[Dict] = None

class RegestMetadata(BaseModel):
    id: str
    type: str  # 'raw', 'annotated', or 'ontology'
    version: Optional[str] = None
    has_conflicts: bool = False
    annotation_count: int = 0
    latest_version: Optional[str] = None

class PaginatedResponse(BaseModel):
    items: list[RegestMetadata]
    total: int
    page: int
    page_size: int
    has_next: bool

class NERRequest(BaseModel):
    model: str
    guideline_version: str
    regest_ids: list[str]
    min_version: Optional[str] = None
    top_n: int = 5
    example_limit: int = 10

class NERResponse(BaseModel):
    success: bool
    message: str
    processed_count: int
    errors: list[str]
    session_id: str

class AnnotationReviewRequest(BaseModel):
    """Request to review generated annotations before accepting / rejecting them."""
    regest_id: str
    version: str

class AnnotationAcceptRequest(BaseModel):
    """Request to accept and safe the modified annotations."""
    regest_id: str
    version:str
    header_entities: list[dict]
    subentry_entities: list[dict]

class AnnotationRejectRequest(BaseModel):
    """Request to reject and delete the generated annotations."""
    regest_id: str
    version: str

class OntologyUploadRequest(BaseModel):
    """Request to upload and process ontology files."""
    ttl_content: str
    omn_content: str
    version: str
    changelog_entry: str
    commit_prefix: Optional[str] = None

class OntologyGenerateRequest(BaseModel):
    """Request to generate a new ontology."""
    regest_id: str
    version: str
    annotation_version: str 
    ontology_version: str
    user_input: str
    min_example_version: Optional[str] = "1.0.0" 
    model_name: str = "gpt5-mini"

class OntologyRegenerateRequest(BaseModel):
    """Request to regenerate and refine an existing ontology."""
    regest_id: str
    version: str
    explanation: str
    tbox: str
    abox: str
    modified_explanation: str
    modified_tbox: str
    modified_abox: str
    regest_structured_data: dict
    user_input: str
    context_examples: list
    user_id: str
    thread_id: str

class OntologyReviewRequest(BaseModel):
    """Request to review generated ontology before accepting/rejecting."""
    regest_id: str
    version: str

class OntologyRejectRequest(BaseModel):
    """Request to reject and delete the generated ontology."""
    regest_id: str
    version: str

class OntologyMergeRequest(BaseModel):
    """Request to merge generated ontology snippet into base ontology."""
    tbox: str
    ontology_version: str

class OntologyPublishToGitRequest(BaseModel):
    """Request to publish merged ontology + auto-generated guidelines to GitHub."""
    merged_ttl: str
    new_version: str
    changelog_entry: str
    version_type: str  # 'major', 'minor', 'patch'

class OntologyUpdateDBRequest(BaseModel):
    """Request to update ontology entry in database after successful GitHub push."""
    regest_id: str
    old_version: str  # The placeholder version used during generation
    new_version: str  # The published version
    annotation_version: str
    explanation: str
    tbox: str
    abox: str


# in-memory store for progress tracking
progress_store: dict[str, dict] = {}

# Helper
# ---------------------------------------------------------------
def _get_github_headers() -> dict:
    """Get common GitHub API headers."""
    return {
        "Authorization": f"token {GITHUB_TOKEN}",
        "Accept": "application/vnd.github+json",
    }

def _get_file_sha(repo_name: str, file_path:str, branch: str = "main") -> str | None:
    """Get the SHA of a file in a GitHub repository."""
    r = session.get(
        f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{repo_name}/contents/{file_path}?ref={branch}",
        headers=_get_github_headers(),
        expire_after=0,
    )
    if r.status_code == 404:
        logger.debug(f"DEBUG: File {file_path} does not exist in {branch}")
        return None
    r.raise_for_status()
    return r.json()["sha"]

def _put_github_file(repo_name: str, file_path: str, content: str, msg: str, sha: str | None = None, branch: str = "main"):
    """Put a file to a GitHub repository."""
    requests.put(
        f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{repo_name}/contents/{file_path}",
        headers=_get_github_headers(),
        json={
            "message": msg,
            "content": base64.b64encode(content.encode()).decode(),
            "branch": branch,
            **({"sha": sha} if sha else {}),
            "committer": COMMITTER,
        },
    ).raise_for_status()

def _get_github_tags(repo_name: str) -> list[dict]:
    """Get all tags from a GitHub repository."""
    url = f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{repo_name}/tags"
    response = session.get(url, headers=_get_github_headers(), expire_after=0)
    response.raise_for_status()
    tags = response.json()
    return [{"name": tag["name"], "commit": tag["commit"]["sha"]} for tag in tags]

def _get_file_from_branch(repo_name: str, file_path: str, branch: str = "main") -> tuple[str, str]:
    """Get file content from a branch in a GitHub repository.
    
    Returns:
        Tuple of (content, commit_sha)
    """
    # Get file content directly from branch
    file_url = f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{repo_name}/contents/{file_path}?ref={branch}"
    file_response = session.get(file_url, headers=_get_github_headers(), expire_after=3600)
    logger.info(f"GET {file_url} -> from_cache={getattr(file_response, 'from_cache', False)}")
    file_response.raise_for_status()
    file_content = file_response.json()

    # GitHub API returns content as base64 encoded
    content = base64.b64decode(file_content["content"]).decode("utf-8")
    commit_sha = file_content["sha"]
    return content, commit_sha

def _get_file_from_tag(repo_name: str, file_path: str, tag: str) -> tuple[str, str]:
    """Get file content from a tag/version in a GitHub repository.
    
    Returns:
        Tuple of (content, commit_sha)
    """
    # Use the tag to get the file content
    file_url = f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{repo_name}/contents/{file_path}?ref={tag}"
    file_response = session.get(file_url, headers=_get_github_headers(), expire_after=3600)
    logger.info(f"GET {file_url} -> from_cache={getattr(file_response, 'from_cache', False)}")
    
    if file_response.status_code == 404:
        logger.error(f"File not found at {file_path} in tag {tag}")
        raise requests.RequestException(f"File {file_path} not found in tag {tag}")
    
    file_response.raise_for_status()
    file_content = file_response.json()

    # GitHub API returns content as base64 encoded
    content = base64.b64decode(file_content["content"]).decode("utf-8")
    commit_sha = file_content["sha"]
    return content, commit_sha

def _invalidate_cache_urls(repo_name: str, file_paths: list[str], tag_name: str | None = None):
    """Invalidate cache for multiple URLs."""
    try:
        for file_path in file_paths:
            session.cache.delete(
                f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{repo_name}/contents/{file_path}?ref=main"
            )
        
        if tag_name:
            ref_url = f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{repo_name}/git/refs/tags/{tag_name}"
            session.cache.delete(ref_url)
        
        # Invalidate tags list
        tags_url = f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{repo_name}/tags"
        session.cache.delete(tags_url)
        
        # Invalidate head reference
        head_url = f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{repo_name}/git/ref/heads/main"
        session.cache.delete(head_url)
    except Exception as e:
        logger.warning(f"Warning: Could not invalidate cache: {e}")

def _transform_pipeline_result_to_entities(generated_entry: dict) -> tuple[list[dict], list[dict]]:
    """
    Transform NER pipeline output to database format.
    
    Returns:
        Tuple of (header_entities, subentry_entities)
    """
    # Extract header entities
    header_entities = generated_entry.get("header", {}).get("entities", [])
    
    # Transform subentry entities from dict structure to flat list with subentry_index
    subentry_entities = []
    for subentry_key, subentry_data in generated_entry.get("subentries", {}).items():
        # Extract subentry index from key (e.g., "subentry_0" -> 0)
        subentry_index = int(subentry_key.split("_")[-1])
        entities = subentry_data.get("entities", [])
        
        # Add subentry_index to each entity
        for entity in entities:
            entity_with_index = entity.copy()
            entity_with_index["subentry_index"] = subentry_index
            subentry_entities.append(entity_with_index)
    
    return header_entities, subentry_entities

def cleanup_old_progress():
    """Remove progress entries older than 1 hour."""
    now = datetime.now()
    to_delete = [
        k for k, v in progress_store.items()
        if now - v.get("timestamp", now) > timedelta(hours=1)
    ]
    for k in to_delete:
        del progress_store[k]


def merge_ontologies(base_ttl: str, snippet_ttl: str) -> tuple[str, dict]:
    """Merge generated ontology snippet into base ontology."""
    # NOOP for now - returns base unchanged
    return base_ttl, {"merged": False, "reason": "noop stub"}


# Annotation Endpoints
# ---------------------------------------------------------------
@app.get("/api/github_annotation/tags")
async def get_github_tags(current_user=Depends(get_current_user)):
    """Get all available tags from the GitHub repository."""
    try: 
        tag_list = _get_github_tags(ONTOLOGY_REPO_NAME)
        return {"success": True, "tags": tag_list}
    except requests.RequestException as e:
        logger.error(f"Error fetching tags from GitHub: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/github_annotation/file/{tag}")
async def get_github_file(tag, current_user=Depends(get_current_user)):
    """Get file content from a tag/version in the GitHub repository."""
    try: 
        content, commit_sha = _get_file_from_tag(ONTOLOGY_REPO_NAME, ANNOTATION_GUIDELINES_PATH, tag)
        return {
            "success": True,
            "content": content,
            "version": tag,
            "commit_sha": commit_sha,
        }

    except requests.RequestException as e:
        logger.error(f"Error fetching file from GitHub: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# Database related endpoints
# ---------------------------------------------------------------
@app.get("/api/regest/{regest_id}")
@app.get("/api/regest/{regest_id}/{version}")
@app.get("/api/regest/{regest_id}/{ontology_version}/{annotation_version}")
async def get_single_regest(
    regest_id: str,
    version: Optional[str] = None,
    ontology_version: Optional[str] = None,
    annotation_version: Optional[str] = None,
    regest_type: Optional[str] = None,
    current_user=Depends(get_current_user),
):
    """
    Get a single regest with optional version specification.
    If no version is provided, returns the latest version.
    """
    try:
        logger.info(f"Fetching regest {regest_id} with version {version} / ontology {ontology_version} / annotation {annotation_version}")
        raw_regest = await rg_raw.get_regest_raw_by_regest_id(regest_id)
        if not raw_regest:
            raise HTTPException(
                status_code=404, detail=f"Regest with id {regest_id} not found"
            )

        annotations = await annotated.get_annotated_regests_by_regest_id(regest_id)

        full_text_parts = [raw_regest.header]
        if raw_regest.subentries:
            for subentry_text in raw_regest.subentries:
                full_text_parts.append(subentry_text)
        full_text = "\n".join(full_text_parts)

        if not annotations:  # return raw
            regesta_data = {
                "full_text": full_text,
                "header": {"text": raw_regest.header, "entities": []},
                "subentries": {},
            }

            for i, subentry_text in enumerate(raw_regest.subentries):
                regesta_data["subentries"][i + 1] = {
                    "text": subentry_text,
                    "entities": [],
                }

            return {"success": True, "type": "raw", "data": regesta_data}

        if ontology_version and annotation_version:
            selected_annotation = next(
                (ann for ann in annotations if ann.version == annotation_version), None
            )
            if not selected_annotation:
                logger.info(f"Annotation version {annotation_version} not found")
                raise HTTPException(
                    status_code=404,
                    detail=f"Annotation version {annotation_version} not found for regest {regest_id}",
                )

            ont_list = await ontologies.get_ontology_by_regest_id(regest_id)
            selected_ontology = next(
                (ont for ont in ont_list if ont.version == ontology_version), None
            )
            if not selected_ontology:
                logger.info(f"Ontology version {ontology_version} not found")
                raise HTTPException(
                    status_code=404,
                    detail=f"Ontology version {ontology_version} not found for regest {regest_id}",
                )
            # print(f"Selected ontology: {selected_ontology}")

        elif version and regest_type == "annotated":
            selected_annotation = next(
                (ann for ann in annotations if ann.version == version), None
            )
            if not selected_annotation:
                raise HTTPException(
                    status_code=404,
                    detail=f"Version {version} not found for regest {regest_id}",
                )
            selected_ontology = None

        elif version and regest_type == "ontology":
            ont_list = await ontologies.get_ontology_by_regest_id(regest_id)
            selected_ontology = next(
                (ont for ont in ont_list if ont.version == version), None
            )
            if not selected_ontology:
                raise HTTPException(
                    status_code=404,
                    detail=f"Ontology version {version} not found for regest {regest_id}",
                )

            selected_annotation = None
            for ann in annotations:
                if ann.ontology and ann.ontology.ontology_collection_id == str(
                    selected_ontology.mongo_id
                ):
                    selected_annotation = ann
                    break

        else:
            # Get latest version by default
            selected_annotation = annotations[-1]
            selected_ontology = None

        regesta_data = {
            "full_text": full_text,
            "header": {
                "text": raw_regest.header,
                "entities": selected_annotation.header_entities,
            },
            "subentries": {},
            "annotation_guideline_delta": {
                "version": selected_annotation.version,
                "changes_summary": f"Annotation version {selected_annotation.version}",
            },
        }

        # Group subentry entities by index
        entities_by_subentry = {}
        for entity in selected_annotation.subentry_entities:
            idx = entity.get("subentry_index", 0)
            if idx not in entities_by_subentry:
                entities_by_subentry[idx] = []
            entities_by_subentry[idx].append(
                {"type": entity["type"], "value": entity["value"]}
            )

        for i, subentry_text in enumerate(raw_regest.subentries):
            regesta_data["subentries"][i + 1] = {
                "text": subentry_text,
                "entities": entities_by_subentry.get(i + 1, []),
            }

        entry_type = "annotated"

        # Check for linked ontology
        if (
            not selected_ontology
            and selected_annotation.ontology
            and selected_annotation.ontology.ontology_collection_id
        ):
            logger.info(f"Ontology found for regest: {regest_id}")
            selected_ontology = await ontologies.get_ontology_by_mongo_id(
                selected_annotation.ontology.ontology_collection_id
            )

        if selected_ontology:
            regesta_data["ontology"] = {
                "explanation": selected_ontology.explanation,
                "tbox": str(selected_ontology.tbox),
                "abox": str(selected_ontology.abox),
                "version": selected_ontology.version,
            }
            entry_type = "ontology"

        return {"success": True, "type": entry_type, "data": regesta_data}

    except Exception as e:
        logger.error(f"Error fetching regest {regest_id}: {e}")
        await close_mongo_client()
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/regests/metadata")
async def get_regests_metadata(
    page: int = 1,
    page_size: int = 50,
    regest_type: Optional[str] = None,  # 'raw', 'annotated', 'ontology'
    sort_by: Optional[str] = None,  # 'created_at'
    current_user=Depends(get_current_user),
):
    """Get paginated metadata for regests."""
    try:
        result = {
            "items": [],
            "total": 0,
            "page": page,
            "page_size": page_size,
            "has_next": False,
        }

        # Calculate offset
        offset = (page - 1) * page_size

        raw_collection = await get_collection(DB_NAME, RAW_COLLECTION_NAME)
        ann_collection = await get_collection(DB_NAME, ANNOTATED_COLLECTION_NAME)
        ont_collection = await get_collection(DB_NAME, ONTOLOGY_COLLECTION_NAME)

        if regest_type in (None, "raw"):

            pipeline = [
                # check if regestid exists in annotations
                {
                    "$lookup": {  # lookup is basically sql join
                        "from": ANNOTATED_COLLECTION_NAME,
                        "let": {"rid": "$id"},
                        "pipeline": [
                            {"$match": {"$expr": {"$eq": ["$regest_id", "$$rid"]}}},
                            {"$limit": 1},
                        ],
                        "as": "anns",
                    }
                },
                {"$match": {"anns": {"$size": 0}}},  # only let raw regests through
                {"$project": {"_id": 0, "id": 1}},  # only return regest id
                {"$skip": offset},
                {"$limit": page_size},
            ]

            cursor = await raw_collection.aggregate(pipeline)
            page_raw = await cursor.to_list(length=page_size)
            page_ids = [doc["id"] for doc in page_raw]

            # does the same thing as the above pipeline but counts the total number of raw regests that have no annotations
            count_cursor = await raw_collection.aggregate(
                [
                    {
                        "$lookup": {
                            "from": ANNOTATED_COLLECTION_NAME,
                            "let": {"rid": "$id"},
                            "pipeline": [
                                {"$match": {"$expr": {"$eq": ["$regest_id", "$$rid"]}}},
                                {"$limit": 1},
                            ],
                            "as": "anns",
                        }
                    },
                    {"$match": {"anns": {"$size": 0}}},
                    {"$count": "cnt"},
                ]
            )
            total_raw = await count_cursor.to_list(length=None)
            result["total"] = total_raw[0]["cnt"] if total_raw else 0
            result["has_next"] = offset + len(page_ids) < result["total"]

            for rid in page_ids:
                result["items"].append({"id": rid, "type": "raw", "version": None})

        elif regest_type == "annotated":

            pipeline = [
                # exclude ontologies
                {"$match": {"ontology.ontology_collection_id": {"$exists": False}}},
                {"$project": {"regest_id": 1, "version": 1, "created_at": 1, "_id": 0}}
            ]

            if sort_by == "created_at":
                pipeline.append({"$sort": {"created_at": -1}})
            elif sort_by == "version":
                pipeline.extend(
                    [
                        {
                            "$sort": {"regest_id": 1, "version": -1}
                        }  # Group by regest_id, then by version descending
                    ]
                )
            else:
                pipeline.append({"$sort": {"regest_id": 1, "version": -1}})

            pipeline.extend([{"$skip": offset}, {"$limit": page_size}])

            cursor = await ann_collection.aggregate(pipeline)
            page_docs = await cursor.to_list(length=page_size)

            count_pipeline = [{"$group": {"_id": "$regest_id"}}]

            # exclude regests that have an ontology since we only want annotated here
            count_pipeline = [
                {"$match": {"ontology.ontology_collection_id": {"$exists": False}}},
                {"$group": {"_id": "$regest_id"}}   
            ]
            
            count_cursor = await ann_collection.aggregate(count_pipeline)
            total_docs = await count_cursor.to_list(length=None)
            result["total"] = len(total_docs)
            result["has_next"] = offset + len(page_docs) < result["total"]

            for doc in page_docs:
                result["items"].append(
                    {
                        "id": doc["regest_id"],
                        "type": "annotated",
                        "version": doc["version"],
                    }
                )

        else:  # ontology
            pipeline = [
                {
                    "$lookup": {
                        "from": ANNOTATED_COLLECTION_NAME,
                        "let": {"ont_id": {"$toString": "$_id"}},
                        "pipeline": [
                            {
                                "$match": {
                                    "$expr": {
                                        "$eq": [
                                            "$ontology.ontology_collection_id",
                                            "$$ont_id",
                                        ]
                                    }
                                }
                            },
                            {"$project": {"version": 1, "created_at": 1, "_id": 0}},
                        ],
                        "as": "linked_annotations",
                    }
                },
                {
                    "$project": {
                        "regest_id": 1,
                        "version": 1,
                        "created_at": 1,
                        "linked_annotations": 1,
                        "_id": 0,
                    }
                },
            ]

            if sort_by == "created_at":
                pipeline.append({"$sort": {"created_at": -1}})
            elif sort_by == "version":
                pipeline.extend([{"$sort": {"regest_id": 1, "version": -1}}])
            else:
                pipeline.append({"$sort": {"regest_id": 1, "version": -1}})

            pipeline.extend([{"$skip": offset}, {"$limit": page_size}])

            cursor = await ont_collection.aggregate(pipeline)
            page_docs = await cursor.to_list(length=page_size)

            total_count = await ont_collection.count_documents({})
            result["total"] = total_count
            result["has_next"] = offset + len(page_docs) < result["total"]

            for doc in page_docs:
                result["items"].append(
                    {
                        "id": doc["regest_id"],
                        "type": "ontology",
                        "version": doc["version"],
                        "linked_annotations": doc.get("linked_annotations", []),
                    }
                )

        return result

    except Exception as e:
        logger.error(f"Error fetching regests metadata: {e}")
        await close_mongo_client()
        raise HTTPException(status_code=500, detail=str(e))


# NER
# ---------------------------------------------------------------
@app.post("/api/ner/generate")
async def run_ner_annotation(
    request: NERRequest,
):
    """Run NER pipeline to generate annotations for specified regests."""
    regest_id = request.regest_ids[0] if request.regest_ids else None

    try:
        if not regest_id:
            raise HTTPException(status_code=400, detail="No regest IDs provided for NER annotation")
        
        existing = await annotated.get_annotated_regest_by_id_and_version(regest_id, request.guideline_version)
        if existing:
            raise HTTPException(status_code=409, detail=f"Annotation for regest {regest_id} v{request.guideline_version} already exists")
          
        placeholder_id = None
        try:
            placeholder_data = AnnotatedRegestCreate(
                regest_id=regest_id,
                version=request.guideline_version,
                header_entities=[],
                subentry_entities=[],
            )
            placeholder_id = await annotated.add_annotated_regest(placeholder_data)
            if not placeholder_id:
                raise Exception("Failed to create placeholder annotation entry")
        except Exception as e:
            if placeholder_id:
                try:
                    await annotated.delete_annotated_regest(regest_id, request.guideline_version)
                except Exception: 
                    pass
            raise HTTPException(status_code=500, detail=f"Failed to create placeholder annotations: {str(e)}")

        # Fetch guideline content
        guideline_content = ""
        try:
            guideline_content, _ = _get_file_from_tag(
                ONTOLOGY_REPO_NAME,
                ANNOTATION_GUIDELINES_PATH,
                f"v{request.guideline_version}"
            )
        except Exception as e:
            try:
                await annotated.delete_annotated_regest(regest_id, request.guideline_version)
            except Exception: 
                pass
            raise HTTPException(status_code=400, detail=f"Failed to fetch guidelines: {str(e)}")

        if not guideline_content.strip():
            try:
                await annotated.delete_annotated_regest(regest_id, request.guideline_version)
            except Exception: 
                pass
            raise HTTPException(status_code=400, detail="Guidelines content is empty")
        
        session_id = str(uuid.uuid4())
        progress_store[session_id] = {
            "step": "initializing",
            "percent": 0.0,
            "timestamp": datetime.now(),
        }

        def update_progress_callback(step: str, percent: float):
            """Callback function to update progress in the store"""
            if session_id in progress_store:
                progress_store[session_id] = {
                    "step": step,
                    "percent": percent,
                    "timestamp": datetime.now(),
                }

        # actual pipeline run in background
        async def run_pipeline_background():
            try:
                result: PipelineResult = await run_ner_pipeline(
                    model=request.model,
                    guideline_version=request.guideline_version,
                    guideline_content=guideline_content,
                    regest_ids=request.regest_ids,
                    min_version=request.min_version,
                    top_n=request.top_n,
                    example_limit=request.example_limit,
                    save_to_mongodb=False,
                    progress_callback=update_progress_callback,
                )

                if result.success and result.processed_data:
                    try:
                        generated_entry = result.processed_data.get(regest_id)
                        if not generated_entry:
                            raise Exception("No generated data for regest")
                        logger.info(f"Generated entry for {regest_id}: {generated_entry}")
                        
                        header_entities, subentry_entities = _transform_pipeline_result_to_entities(generated_entry)
                        logger.info(f"Transformed header_entities: {header_entities}")
                        logger.info(f"Transformed subentry_entities: {subentry_entities}")

                        updates = {
                            "header_entities": header_entities,
                            "subentry_entities": subentry_entities,
                        }

                        success = await annotated.update_annotated_regest(
                            regest_id,
                            request.guideline_version,
                            updates
                        )

                        if not success:
                            raise Exception("Failed to update annotation entry with generated data")
                        
                        # Store final result in progress
                        progress_store[session_id] = {
                            "step": "Complete",
                            "percent": 1.0,
                            "timestamp": datetime.now(),
                            "result": {
                                "success": True,
                                "message": result.message,
                                "processed_count": len(result.processed_data),
                                "errors": result.errors,
                            }
                        }
                        
                    # Handle errors during saving generated data
                    except Exception as e:
                        try:
                            await annotated.delete_annotated_regest(regest_id, request.guideline_version)
                        except Exception: 
                            pass
                        progress_store[session_id] = {
                            "step": "Error",
                            "percent": 1.0,
                            "timestamp": datetime.now(),
                            "result": {
                                "success": False,
                                "message": str(e),
                                "processed_count": 0,
                                "errors": [str(e)],
                            }
                        }
                
                # Handle pipeline failure
                elif not result.success:
                    try:
                        await annotated.delete_annotated_regest(regest_id, request.guideline_version)
                    except Exception: 
                        pass
                    progress_store[session_id] = {
                        "step": "Error",
                        "percent": 1.0,
                        "timestamp": datetime.now(),
                        "result": {
                            "success": False,
                            "message": result.message,
                            "processed_count": 0,
                            "errors": result.errors,
                        }
                    }
                
            # Handle unexpected exceptions
            except Exception as e:
                logger.error(f"Background pipeline error: {e}")
                try:
                    await annotated.delete_annotated_regest(regest_id, request.guideline_version)
                except Exception: 
                    pass
                progress_store[session_id] = {
                    "step": "Error",
                    "percent": 1.0,
                    "timestamp": datetime.now(),
                    "result": {
                        "success": False,
                        "message": str(e),
                        "processed_count": 0,
                        "errors": [str(e)],
                    }
                }

        # Schedule background task
        asyncio.create_task(run_pipeline_background())

        # Return immediately with session ID
        return {
            "success": True,
            "message": "Pipeline started",
            "session_id": session_id,
            "processed_count": 0,
            "errors": [],
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error starting NER pipeline: {e}")
        raise HTTPException(status_code=500, detail=str(e)) 

@app.get("/api/ner/progress/{session_id}")
async def get_ner_progress(session_id: str):
    """Get current progress for a NER generation session."""
    cleanup_old_progress()
    progress = progress_store.get(session_id)
    if not progress:
        return {
            "success": False,
            "message": "Session not found or completed"
        }
    
    response = {
        "success": True,
        "step": progress["step"],
        "percent": progress["percent"]
    }
    
    # Include result if pipeline completed
    if "result" in progress:
        response["result"] = progress["result"]
    
    return response

@app.post("/api/ner/review")
async def review_ner_annotation(
    request: AnnotationReviewRequest,
    #current_user=Depends(get_current_user),
):
    """Fetch generated annotations for review before accepting/rejecting."""
    try:
        # Fetch the annotation from database
        annotation_entry = await annotated.get_annotated_regest_by_id_and_version(
            request.regest_id, 
            request.version
        )
        
        if not annotation_entry:
            raise HTTPException(
                status_code=404,
                detail=f"Annotation not found for regest_id='{request.regest_id}', version='{request.version}'"
            )
        
        # Format the response for the review dialog
        return {
            "success": True,
            "data": {
                "regest_id": annotation_entry.regest_id,
                "version": annotation_entry.version,
                "header_entities": annotation_entry.header_entities,
                "subentry_entities": annotation_entry.subentry_entities,
                "created_at": annotation_entry.created_at.isoformat(),
            }
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error reviewing NER annotation: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/ner/accept")
async def accept_ner_annotation(
    request: AnnotationAcceptRequest,
    #current_user=Depends(get_current_user),
):
    """Accept and save modified annotations to the database."""
    try:
        # Prepare updates
        updates = {
            "header_entities": request.header_entities,
            "subentry_entities": request.subentry_entities,
        }
        
        # Update the annotation in database
        success = await annotated.update_annotated_regest(
            request.regest_id,
            request.version,
            updates
        )
        
        if not success:
            raise HTTPException(
                status_code=400,
                detail=f"Failed to update annotation for regest_id='{request.regest_id}', version='{request.version}'"
            )
        
        return {
            "success": True,
            "message": f"Annotations accepted and saved for regest {request.regest_id} v{request.version}"
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error accepting NER annotation: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    
@app.post("/api/ner/reject")
async def reject_ner_annotation(
    request: AnnotationRejectRequest,
    #current_user=Depends(get_current_user),
):
    """Reject and delete generated annotations."""
    try:
        # Delete the annotation from database
        success = await annotated.delete_annotated_regest(
            request.regest_id,
            request.version
        )
        
        if not success:
            raise HTTPException(
                status_code=400,
                detail=f"Failed to delete annotation for regest_id='{request.regest_id}', version='{request.version}'"
            )
        
        return {
            "success": True,
            "message": f"Annotations rejected and deleted for regest {request.regest_id} v{request.version}"
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error rejecting NER annotation: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# Ontology versioning
# ---------------------------------------------------------------
@app.get("/api/github_ontology/tags")
async def get_ontology_tags(
    #current_user=Depends(get_current_user)
):
    """Get all available tags from the Ontology-Development repository."""
    try:
        tag_list = _get_github_tags(ONTOLOGY_REPO_NAME)
        return {"success": True, "tags": tag_list}
    except requests.RequestException as e:
        logger.error(f"Error fetching ontology tags from GitHub: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# TODO: make this into seperate endpoints to fetch individual files so we dont have to fetch all 4 every time
@app.get("/api/github_ontology/files/{tag}")
async def get_ontology_files(
    tag, 
    #current_user=Depends(get_current_user)
):
    """Get all 4 ontology files (raw TTL/OMN and processed TTL/OMN) from a tag/version."""
    try:
        files = {}
        file_paths = [
            ("ttl_raw", ONTOLOGY_TTL_RAW),
            ("omn_raw", ONTOLOGY_OMN_RAW),
            ("ttl_processed", ONTOLOGY_TTL_PROCESSED),
            ("omn_processed", ONTOLOGY_OMN_PROCESSED),
        ]
        
        for file_key, file_path in file_paths:
            try:
                content, commit_sha = _get_file_from_tag(ONTOLOGY_REPO_NAME, file_path, tag)
                files[file_key] = {
                    "content": content,
                    "path": file_path,
                    "commit_sha": commit_sha,
                }
            except requests.RequestException as e:
                logger.warning(f"Warning: Could not fetch {file_path}: {e}")
                files[file_key] = None
        
        return {
            "success": True,
            "version": tag,
            "files": files,
        }
    
    except requests.RequestException as e:
        logger.error(f"Error fetching ontology files from GitHub: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/github_ontology/upload")
async def upload_ontology_files(
    payload: OntologyUploadRequest,
    #current_user=Depends(get_current_user),
):
    """
    Upload and process ontology files (TTL and OMN).
    Processes them using uuid_to_label and pushes to the Ontology-Development repository.
    
    Args:
        payload: Contains raw TTL/OMN content, version, and changelog entry
        current_user: Authenticated user
    
    Returns:
        Success response with file paths and commit SHA
    """
    try:
        # TODO: add file validation
        prefix = payload.commit_prefix or "[RELEASE]"
        ver = payload.version

        logger.info(f"Processing ontology files for version {ver}...")
        
        logger.info(f"  Processing TTL content...")
        processed_ttl_content = process_ttl_content(payload.ttl_content)
        logger.info(f"  Processing OMN content...")
        processed_omn_content = process_omn_content(payload.omn_content)

        # Upload raw files
        logger.info(f"Uploading raw files...")
        _put_github_file(
            ONTOLOGY_REPO_NAME,
            ONTOLOGY_TTL_RAW,
            payload.ttl_content,
            f"{prefix} add raw TTL {ver}",
            _get_file_sha(ONTOLOGY_REPO_NAME, ONTOLOGY_TTL_RAW),
        )

        _put_github_file(
            ONTOLOGY_REPO_NAME,
            ONTOLOGY_OMN_RAW,
            payload.omn_content,
            f"{prefix} add raw OMN {ver}",
            _get_file_sha(ONTOLOGY_REPO_NAME, ONTOLOGY_OMN_RAW),
        )

        # Upload processed files
        logger.info(f"Uploading processed files...")
        _put_github_file(
            ONTOLOGY_REPO_NAME,
            ONTOLOGY_TTL_PROCESSED,
            processed_ttl_content,
            f"{prefix} update processed TTL to {ver}",
            _get_file_sha(ONTOLOGY_REPO_NAME, ONTOLOGY_TTL_PROCESSED),
        )

        _put_github_file(
            ONTOLOGY_REPO_NAME,
            ONTOLOGY_OMN_PROCESSED,
            processed_omn_content,
            f"{prefix} update processed OMN to {ver}",
            _get_file_sha(ONTOLOGY_REPO_NAME, ONTOLOGY_OMN_PROCESSED),
        )

        # Update version file
        logger.info(f"Updating version file...")
        _put_github_file(
            ONTOLOGY_REPO_NAME,
            VERSION_FILE,
            ver + "\n",
            f"{prefix} bump VERSION to {ver}",
            _get_file_sha(ONTOLOGY_REPO_NAME, VERSION_FILE),
        )

        # Update changelog file
        logger.info(f"Updating changelog...")
        try:
            old_changelog_content, _ = _get_file_from_branch(ONTOLOGY_REPO_NAME, CHANGELOG_FILE, "main")
        except Exception as e:
            logger.warning(f"Warning: Could not fetch existing changelog: {e}")
            old_changelog_content = ""

        today = date.today().strftime("%Y-%m-%d")
        new_entry = f"## {ver} ({today})\n{payload.changelog_entry}\n\n"
        new_changelog_content = new_entry + old_changelog_content

        _put_github_file(
            ONTOLOGY_REPO_NAME,
            CHANGELOG_FILE,
            new_changelog_content,
            f"{prefix} update changelog for {ver}",
            _get_file_sha(ONTOLOGY_REPO_NAME, CHANGELOG_FILE),
        )

        # Create tag
        logger.info(f"Creating tag v{ver}...")
        head = session.get(
            f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{ONTOLOGY_REPO_NAME}/git/ref/heads/main",
            headers=_get_github_headers(),
            expire_after=0,
        )
        head.raise_for_status()
        commit_sha = head.json()["object"]["sha"]

        tag_name = f"v{ver}"
        requests.post(
            f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{ONTOLOGY_REPO_NAME}/git/refs",
            headers=_get_github_headers(),
            json={"ref": f"refs/tags/{tag_name}", "sha": commit_sha},
        ).raise_for_status()

        # Invalidate cache
        _invalidate_cache_urls(
            ONTOLOGY_REPO_NAME,
            [
                ONTOLOGY_TTL_RAW,
                ONTOLOGY_OMN_RAW,
                ONTOLOGY_TTL_PROCESSED,
                ONTOLOGY_OMN_PROCESSED,
                VERSION_FILE,
                CHANGELOG_FILE,
            ],
            tag_name,
        )

        return {
            "success": True,
            "version": ver,
            "tag": tag_name,
            "commit": commit_sha,
            "files": {
                "raw_ttl": ONTOLOGY_TTL_RAW,
                "raw_omn": ONTOLOGY_OMN_RAW,
                "processed_ttl": ONTOLOGY_TTL_PROCESSED,
                "processed_omn": ONTOLOGY_OMN_PROCESSED,
            },
            "message": f"Ontology files successfully uploaded and processed for version {ver}",
        }

    except requests.RequestException as e:
        logger.error(f"Error uploading ontology files: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        logger.error(f"Error processing ontology files: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# Ontology generation
# ---------------------------------------------------------------
@app.post("/api/ontology/generate")
async def generate_ontology(
    request: OntologyGenerateRequest,
    # TODO: add this back and also use the correct user id
    #current_user=Depends(get_current_user),
):
    """Generate ontology snippet using AI pipeline."""
    regest_id = request.regest_id
    version = request.version
    annotation_version = request.annotation_version
    ontology_version = request.ontology_version
    #user_id = str(current_user["_id"])
    user_id = "68e179682397142944de068c"  # TODO: replace with actual user id from auth

    placeholder_id = None
    
    try:
        # Validate regest exists
        raw_regest = await rg_raw.get_regest_raw_by_regest_id(regest_id)
        if not raw_regest:
            raise HTTPException(
                status_code=404,
                detail=f"Regest with id {regest_id} not found"
            )
        
        # Validate annotation exists
        annotation = await annotated.get_annotated_regest_by_id_and_version(regest_id, annotation_version)
        if not annotation:
            raise HTTPException(
                status_code=404,
                detail=f"Annotation for regest {regest_id} v{annotation_version} not found"
            )
        
        # Check for existing ontology
        existing = await ontologies.get_ontology_by_id_and_version(regest_id, version)
        if existing:
            raise HTTPException(
                status_code=409,
                detail=f"Ontology for regest {regest_id} v{version} already exists or is being generated"
            )
        
        # Fetch Context Ontology from Git for RAG
        ttl_content = ""
        try:
            tag_to_fetch = ontology_version if ontology_version.startswith("v") else f"v{ontology_version}"
            logger.info(f"Fetching RAG context from {ONTOLOGY_REPO_NAME}/{ONTOLOGY_TTL_PROCESSED}...")
            fetched_content, _ = _get_file_from_tag(
                ONTOLOGY_REPO_NAME, 
                ONTOLOGY_TTL_PROCESSED, 
                tag_to_fetch
            )
            if fetched_content:
                ttl_content = fetched_content
                logger.debug(f"DEBUG: Successfully fetched ontology content. Length: {len(ttl_content)} chars")
            else:
                logger.debug("DEBUG: Fetched content was empty or None")
        except Exception as e:
            logger.warning(f"Warning: Could not fetch ontology for RAG context: {e}")
        
        # Create placeholder entry to lock regest
        try:
            ontology_name = f"Ontology for Regest {regest_id} v{version}"
            placeholder_data = ontologies.OntologyCreate(
                regest_id=regest_id,
                ontology_name=ontology_name,
                explanation="",
                tbox="",
                abox="",
                creator_id=user_id,
                version=version,
                annotations=[]
            )
            placeholder_id = await ontologies.add_ontology(placeholder_data)
            if not placeholder_id:
                raise Exception("Failed to create placeholder ontology entry")
        except Exception as e:
            if placeholder_id:
                try:
                    await ontologies.delete_ontology(placeholder_id)
                except Exception: 
                    pass
            raise HTTPException(
                status_code=500,
                detail=f"Failed to create placeholder ontology: {str(e)}"
            )

        session_id = str(uuid.uuid4())
        progress_store[session_id] = {
            "step": "Initializing...",
            "percent": 0.0,
            "timestamp": datetime.now(),
        }

        def update_progress_callback(step: str, percent: float):
            """Callback function to update progress in the store"""
            if session_id in progress_store:
                progress_store[session_id] = {
                    "step": step,
                    "percent": percent,
                    "timestamp": datetime.now(),
                }
        
        # Run pipeline in background
        async def run_ontology_pipeline_background():
            try:
                result = await generate_ontology_snippet(
                    data={
                        "userID": user_id,
                        "regID": regest_id,
                        "message": request.user_input,
                        "min_version": request.min_example_version,
                        "ttl_file_processed": ttl_content 
                    },
                    model_name=request.model_name,
                    progress_callback=update_progress_callback,
                )
                
                # Fallback error handling
                if "error" in result:
                    try:
                        await ontologies.delete_ontology(placeholder_id)
                    except Exception:
                        pass
                    progress_store[session_id] = {
                        "step": "Error",
                        "percent": 1.0,
                        "timestamp": datetime.now(),
                        "result": {
                            "success": False,
                            "message": result["error"],
                        }
                    }
                    return
                
                # Fallback no result handling
                if "result" not in result:
                    try:
                        await ontologies.delete_ontology(placeholder_id)
                    except Exception:
                        pass
                    progress_store[session_id] = {
                        "step": "Error",
                        "percent": 1.0,
                        "timestamp": datetime.now(),
                        "result": {
                            "success": False,
                            "message": "Ontology generation returned unexpected response format",
                        }
                    }
                    return
                
                generated_data = result["result"]
                
                # Update ontology with generated data
                try:
                    updates = {
                        "explanation": generated_data.get("explanation", ""),
                        "tbox": generated_data.get("tbox", ""),
                        "abox": generated_data.get("abox", ""),
                    }
                    
                    success = await ontologies.update_ontology(regest_id, version, updates)
                    if not success:
                        raise Exception("Failed to update ontology entry with generated data")
                    
                    progress_store[session_id] = {
                        "step": "Complete",
                        "percent": 1.0,
                        "timestamp": datetime.now(),
                        "result": {
                            "success": True,
                            "message": f"Ontology generated for regest {regest_id} v{version}",
                            "data": generated_data, 
                            "ontology_id": placeholder_id,
                        }
                    }

                # Handle save errors   
                except Exception as e:
                    try:
                        await ontologies.delete_ontology(placeholder_id)
                    except Exception:
                        pass
                    progress_store[session_id] = {
                        "step": "Error",
                        "percent": 1.0,
                        "timestamp": datetime.now(),
                        "result": {
                            "success": False,
                            "message": f"Failed to save generated ontology: {str(e)}",
                        }
                    }
                    
            except Exception as e:
                logger.error(f"Background ontology pipeline error: {e}")
                try:
                    await ontologies.delete_ontology(placeholder_id)
                except Exception:
                    pass
                progress_store[session_id] = {
                    "step": "Error",
                    "percent": 1.0,
                    "timestamp": datetime.now(),
                    "result": {
                        "success": False,
                        "message": str(e),
                    }
                }

        asyncio.create_task(run_ontology_pipeline_background())

        # Return immediately with session ID
        return {
            "success": True,
            "message": "Ontology generation started",
            "session_id": session_id,
            "ontology_id": placeholder_id,
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error starting ontology generation: {e}")
        if placeholder_id:
            try:
                await ontologies.delete_ontology(placeholder_id)
            except Exception: 
                pass
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/ontology/progress/{session_id}")
async def get_ontology_progress(session_id: str):
    """Get current progress for an ontology generation session."""
    cleanup_old_progress()
    progress = progress_store.get(session_id)
    if not progress:
        return {
            "success": False,
            "message": "Session not found or expired"
        }
    
    response = {
        "success": True,
        "step": progress["step"],
        "percent": progress["percent"]
    }
    
    # Include result if pipeline completed
    if "result" in progress:
        response["result"] = progress["result"]
    
    return response

@app.post("/api/ontology/generate_test")
async def generate_ontology_test(
    request: OntologyGenerateRequest,
):
    """
    Test endpoint that generates a dummy ontology without calling the AI pipeline.
    Useful for efficient testing of the frontend and database operations.
    Uses session tracking like the real /generate endpoint.
    """
    regest_id = request.regest_id
    version = request.version
    annotation_version = request.annotation_version
    user_id = "68b4463c2e6b172715465c65"  # Test user ID

    placeholder_id = None
    
    try:
        # Validate regest exists
        raw_regest = await rg_raw.get_regest_raw_by_regest_id(regest_id)
        if not raw_regest:
            raise HTTPException(
                status_code=404,
                detail=f"Regest with id {regest_id} not found"
            )
        
        # Validate annotation exists
        annotation = await annotated.get_annotated_regest_by_id_and_version(regest_id, annotation_version)
        if not annotation:
            raise HTTPException(
                status_code=404,
                detail=f"Annotation for regest {regest_id} v{annotation_version} not found"
            )
        
        # Check for existing ontology
        existing = await ontologies.get_ontology_by_id_and_version(regest_id, version)
        if existing:
            raise HTTPException(
                status_code=409,
                detail=f"Ontology for regest {regest_id} v{version} already exists"
            )
        
        # Create placeholder entry to lock regest
        try:
            ontology_name = f"Test Ontology for Regest {regest_id} v{version}"
            placeholder_data = ontologies.OntologyCreate(
                regest_id=regest_id,
                ontology_name=ontology_name,
                explanation="",
                tbox="",
                abox="",
                creator_id=user_id,
                version=version,
                annotations=[]
            )
            placeholder_id = await ontologies.add_ontology(placeholder_data)
            if not placeholder_id:
                raise Exception("Failed to create placeholder ontology entry")
        except Exception as e:
            if placeholder_id:
                try:
                    await ontologies.delete_ontology(placeholder_id)
                except Exception: 
                    pass
            raise HTTPException(
                status_code=500,
                detail=f"Failed to create placeholder ontology: {str(e)}"
            )

        session_id = str(uuid.uuid4())
        progress_store[session_id] = {
            "step": "Initializing...",
            "percent": 0.0,
            "timestamp": datetime.now(),
        }

        def update_progress_callback(step: str, percent: float):
            """Callback function to update progress in the store"""
            if session_id in progress_store:
                progress_store[session_id] = {
                    "step": step,
                    "percent": percent,
                    "timestamp": datetime.now(),
                }
        
        async def run_test_ontology_background():
            try:
                update_progress_callback("Loading test data...", 0.2)
                
                # Simulate some work
                await asyncio.sleep(0.5)
                
                update_progress_callback("Generating dummy ontology...", 0.5)
                
                dummy_explanation = f"Test ontology explanation for regest {regest_id}"
                dummy_tbox = """
        @prefix : <http://example.org/test#> .
        @prefix owl: <http://www.w3.org/2002/07/owl#> .
        @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
        
        :TestEntity a owl:Class ;
            rdfs:label "Test Entity" ;
            rdfs:comment "A test entity for ontology generation" .
            
        :hasProperty a owl:ObjectProperty ;
            rdfs:domain :TestEntity ;
            rdfs:range :TestValue .
        """
                
                dummy_abox = """
        @prefix : <http://example.org/test#> .
        
        :instance1 a :TestEntity ;
            :hasProperty :value1 .
        """
                
                update_progress_callback("Saving to database...", 0.75)
                
                # Update ontology with dummy data
                try:
                    updates = {
                        "explanation": dummy_explanation,
                        "tbox": dummy_tbox,
                        "abox": dummy_abox,
                        "annotations": [{"annotations_collection_id": annotation.mongo_id}],
                    }
                    
                    success = await ontologies.update_ontology(regest_id, version, updates)
                    if not success:
                        raise Exception("Failed to update ontology entry with dummy data")
                    
                    # Get updated ontology entry
                    ontology_entry = await ontologies.get_ontology_by_id_and_version(
                        regest_id,
                        version
                    )

                    update_progress_callback("Linking to annotation...", 0.9)
                    
                    # Create bidirectional link in annotation entry
                    annotation_updates = {
                        "ontology": {"ontology_collection_id": ontology_entry.mongo_id}
                    }
                    annotation_updated_success = await annotated.update_annotated_regest(
                        regest_id,
                        annotation_version,
                        annotation_updates
                    )

                    if not annotation_updated_success:
                        raise Exception("Failed to link ontology in annotation entry")
                    
                    # Store final result in progress
                    progress_store[session_id] = {
                        "step": "Complete",
                        "percent": 1.0,
                        "timestamp": datetime.now(),
                        "result": {
                            "success": True,
                            "message": f"Test ontology generated for regest {regest_id} v{version}",
                            "data": {
                                "explanation": dummy_explanation,
                                "tbox": dummy_tbox,
                                "abox": dummy_abox,
                            },
                            "ontology_id": placeholder_id,
                        }
                    }
                
                # Handle save errors   
                except Exception as e:
                    try:
                        await ontologies.delete_ontology(placeholder_id)
                    except Exception:
                        pass
                    progress_store[session_id] = {
                        "step": "Error",
                        "percent": 1.0,
                        "timestamp": datetime.now(),
                        "result": {
                            "success": False,
                            "message": f"Failed to save test ontology: {str(e)}",
                        }
                    }
                    
            except Exception as e:
                print(f"Background test ontology error: {e}", file=sys.stderr)
                try:
                    await ontologies.delete_ontology(placeholder_id)
                except Exception:
                    pass
                progress_store[session_id] = {
                    "step": "Error",
                    "percent": 1.0,
                    "timestamp": datetime.now(),
                    "result": {
                        "success": False,
                        "message": str(e),
                    }
                }

        asyncio.create_task(run_test_ontology_background())

        # Return immediately with session ID
        return {
            "success": True,
            "message": "Test ontology generation started",
            "session_id": session_id,
            "ontology_id": placeholder_id,
        }
    
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error starting test ontology generation: {e}", file=sys.stderr)
        if placeholder_id:
            try:
                await ontologies.delete_ontology(placeholder_id)
            except Exception: 
                pass
        raise HTTPException(status_code=500, detail=str(e))
    

@app.post("/api/ontology/review")
async def review_ontology(
    request: OntologyReviewRequest,
    #current_user=Depends(get_current_user),
):
    """Fetch generated ontology for review before accepting/rejecting."""
    try:
        # Fetch the ontology from database
        ontology_entry = await ontologies.get_ontology_by_id_and_version(
            request.regest_id,
            request.version
        )
        
        if not ontology_entry:
            raise HTTPException(
                status_code=404,
                detail=f"Ontology not found for regest_id='{request.regest_id}', version='{request.version}'"
            )
        
        # Format the response for the review dialog
        return {
            "success": True,
            "data": {
                "regest_id": ontology_entry.regest_id,
                "version": ontology_entry.version,
                "explanation": ontology_entry.explanation,
                "tbox": ontology_entry.tbox,
                "abox": ontology_entry.abox,
            }
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error reviewing ontology: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/ontology/reject")
async def reject_ontology(
    request: OntologyRejectRequest,
    #current_user=Depends(get_current_user),
):
    """Reject and delete generated ontology."""
    try:
        # Get ontology to find its mongo_id
        ontology = await ontologies.get_ontology_by_id_and_version(
            request.regest_id,
            request.version
        )
        
        if not ontology:
            raise HTTPException(
                status_code=404,
                detail=f"Ontology not found for regest_id='{request.regest_id}', version='{request.version}'"
            )
        
        # Delete the ontology from database
        success = await ontologies.delete_ontology(ontology.mongo_id)
        
        if not success:
            raise HTTPException(
                status_code=400,
                detail=f"Failed to delete ontology for regest_id='{request.regest_id}', version='{request.version}'"
            )
        
        return {
            "success": True,
            "message": f"Ontology rejected and deleted for regest {request.regest_id} v{request.version}"
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error rejecting ontology: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    
@app.post("/api/ontology/merge")
async def merge_ontology(
    request: OntologyMergeRequest,
    #current_user=Depends(get_current_user),
):
    """
    Merge the generated ontology snippet into the base ontology.
    
    Returns:
        - merged_ttl: The merged ontology in TTL format
        - merge_metadata: Information about the merge operation
        - current_version: Current version from GitHub (for version bump calculation)
    """
    try:
        # Fetch current base ontology from GitHub (processed TTL from main branch)
        try:
            tag_to_fetch = request.ontology_version if request.ontology_version.startswith('v') else f"v{request.ontology_version}"
            base_ttl_content, _ = _get_file_from_branch(
                ONTOLOGY_REPO_NAME,
                ONTOLOGY_TTL_PROCESSED,
                tag_to_fetch
            )
        except Exception as e:
            logger.error(f"Failed to fetch base ontology from GitHub: {e}")
            raise HTTPException(
                status_code=500,
                detail=f"Failed to fetch base ontology from GitHub: {str(e)}"
            )

        # Merge the generated snippet into the base ontology
        merged_ttl, merge_metadata = merge_ontologies(base_ttl_content, request.tbox)
        logger.info(f"Ontology merge completed: {merge_metadata}")

        # Fetch current version from the latest GitHub tag (not the VERSION file on main)
        try:
            tags = _get_github_tags(ONTOLOGY_REPO_NAME)
            current_version = tags[0]["name"].lstrip('v') if tags else "1.0.0"
        except Exception as e:
            logger.warning(f"Could not fetch current version from tags: {e}")
            current_version = "1.0.0"

        return {
            "success": True,
            "message": "Ontology merged successfully",
            "merged_ttl": merged_ttl,
            "merge_metadata": merge_metadata,
            "current_version": current_version,
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error merging ontology: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    
@app.post("/api/ontology/publish_to_git_debug")
async def publish_ontology_to_git_debug(
    request: OntologyPublishToGitRequest,
    #current_user=Depends(get_current_user),
):
    """
    DEBUG endpoint: Simulates publish_to_git but writes all files to a local debug directory instead.
    Files are written to the project root under ./ontology_publish_debug/
    """
    import json
    from pathlib import Path
    
    try:
        ver = request.new_version
        prefix = f"[{request.version_type.upper()}]"
        
        logger.info(f"DEBUG: Simulating publish of ontology version {ver}...")

        # Process the merged TTL content
        logger.info("DEBUG: Processing merged TTL content...")
        processed_ttl_content = process_ttl_content(request.merged_ttl)

        # Generate annotation guidelines from processed TTL
        logger.info("DEBUG: Generating annotation guidelines from ontology...")
        try:
            guidelines_content = generate_guidelines_from_string(processed_ttl_content, ver)
        except Exception as e:
            logger.error(f"DEBUG: Failed to generate guidelines: {e}")
            raise HTTPException(
                status_code=500,
                detail=f"Failed to generate annotation guidelines: {str(e)}"
            )

        # Prepare changelog content
        today = date.today().strftime("%Y-%m-%d")
        new_changelog_entry = f"## {ver} ({today})\n{request.changelog_entry}\n\n"

        # Create debug output directory in project root
        # Get the project root (parent of src directory)
        project_root = Path(__file__).parent.parent.parent
        debug_dir = project_root / "ontology_publish_debug"
        debug_dir.mkdir(parents=True, exist_ok=True)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        session_dir = debug_dir / f"publish_{ver}_{timestamp}"
        session_dir.mkdir(parents=True, exist_ok=True)

        # Store file contents for response
        files_content = {}
        files_written = {}

        # Processed TTL
        ttl_path = session_dir / "rg_ontology_processed.ttl"
        ttl_path.write_text(processed_ttl_content, encoding="utf-8")
        files_written["processed_ttl"] = str(ttl_path)
        files_content["processed_ttl"] = {
            "filename": "rg_ontology_processed.ttl",
            "lines": len(processed_ttl_content.split('\n')),
            "content": processed_ttl_content
        }

        # Generated guidelines
        guidelines_path = session_dir / "rg_annotation_guidelines.md"
        guidelines_path.write_text(guidelines_content, encoding="utf-8")
        files_written["guidelines"] = str(guidelines_path)
        files_content["guidelines"] = {
            "filename": "rg_annotation_guidelines.md",
            "lines": len(guidelines_content.split('\n')),
            "content": guidelines_content
        }

        # VERSION file
        version_path = session_dir / "VERSION"
        version_path.write_text(ver + "\n", encoding="utf-8")
        files_written["version_file"] = str(version_path)
        files_content["version_file"] = {
            "filename": "VERSION",
            "lines": 1,
            "content": ver + "\n"
        }

        # CHANGELOG entry (just the new entry, not the full changelog)
        changelog_path = session_dir / "CHANGELOG_ENTRY.md"
        changelog_path.write_text(new_changelog_entry, encoding="utf-8")
        files_written["changelog_entry"] = str(changelog_path)
        files_content["changelog_entry"] = {
            "filename": "CHANGELOG_ENTRY.md",
            "lines": len(new_changelog_entry.split('\n')),
            "content": new_changelog_entry
        }

        # Write a summary JSON with metadata
        summary = {
            "timestamp": timestamp,
            "version": ver,
            "version_type": request.version_type,
            "tag_name": f"v{ver}",
            "commit_messages": {
                "processed_ttl": f"{prefix} update processed TTL to {ver}",
                "guidelines": f"{prefix} auto-generate guidelines for {ver}",
                "version_file": f"{prefix} bump VERSION to {ver}",
                "changelog": f"{prefix} update changelog for {ver}",
            },
            "github_paths": {
                "processed_ttl": ONTOLOGY_TTL_PROCESSED,
                "guidelines": ANNOTATION_GUIDELINES_PATH,
                "version_file": VERSION_FILE,
                "changelog": CHANGELOG_FILE,
            },
            "file_sizes": {
                "processed_ttl_chars": len(processed_ttl_content),
                "guidelines_chars": len(guidelines_content),
                "guidelines_lines": guidelines_content.count('\n'),
            },
            "files_written": files_written,
        }

        summary_path = session_dir / "publish_summary.json"
        summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

        logger.info(f"DEBUG: All files written to {session_dir}")

        return {
            "success": True,
            "debug": True,
            "version": ver,
            "tag": f"v{ver}",
            "output_directory": str(session_dir),
            "files_written": files_written,
            "summary_file": str(summary_path),
            "files_content": files_content,
            "file_stats": {
                "processed_ttl_chars": len(processed_ttl_content),
                "guidelines_chars": len(guidelines_content),
                "guidelines_lines": guidelines_content.count('\n'),
            },
            "message": f"DEBUG: Ontology publish simulated. Files written to {session_dir}",
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"DEBUG: Error simulating ontology publish: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))
    
@app.post("/api/ontology/publish_to_git")
async def publish_ontology_to_git(
    request: OntologyPublishToGitRequest,
    #current_user=Depends(get_current_user),
):
    """
    Publish the merged ontology and auto-generated guidelines to GitHub only.
    """
    try:
        ver = request.new_version
        prefix = f"[{request.version_type.upper()}]"
        
        logger.info(f"Publishing ontology version {ver} to GitHub...")

        # Process the merged TTL content
        logger.info("Processing merged TTL content...")
        processed_ttl_content = process_ttl_content(request.merged_ttl)

        # Generate annotation guidelines from processed TTL
        logger.info("Generating annotation guidelines from ontology...")
        try:
            guidelines_content = generate_guidelines_from_string(processed_ttl_content, ver)
        except Exception as e:
            logger.error(f"Failed to generate guidelines: {e}")
            raise HTTPException(
                status_code=500,
                detail=f"Failed to generate annotation guidelines: {str(e)}"
            )
        
        # Upload processed TTL file
        logger.info("Uploading processed TTL...")
        _put_github_file(
            ONTOLOGY_REPO_NAME,
            ONTOLOGY_TTL_PROCESSED,
            processed_ttl_content,
            f"{prefix} update processed TTL to {ver}",
            _get_file_sha(ONTOLOGY_REPO_NAME, ONTOLOGY_TTL_PROCESSED),
        )

        # Upload generated annotation guidelines
        logger.info("Uploading annotation guidelines...")
        _put_github_file(
            ONTOLOGY_REPO_NAME,
            ANNOTATION_GUIDELINES_PATH,
            guidelines_content,
            f"{prefix} auto-generate guidelines for {ver}",
            _get_file_sha(ONTOLOGY_REPO_NAME, ANNOTATION_GUIDELINES_PATH),
        )

        # Update VERSION file
        logger.info("Updating VERSION file...")
        _put_github_file(
            ONTOLOGY_REPO_NAME,
            VERSION_FILE,
            ver + "\n",
            f"{prefix} bump VERSION to {ver}",
            _get_file_sha(ONTOLOGY_REPO_NAME, VERSION_FILE),
        )

        # Update CHANGELOG
        logger.info("Updating CHANGELOG...")
        try:
            old_changelog_content, _ = _get_file_from_branch(
                ONTOLOGY_REPO_NAME, CHANGELOG_FILE, "main"
            )
        except Exception as e:
            logger.warning(f"Could not fetch existing changelog: {e}")
            old_changelog_content = ""

        today = date.today().strftime("%Y-%m-%d")
        new_entry = f"## {ver} ({today})\n{request.changelog_entry}\n\n"
        new_changelog_content = new_entry + old_changelog_content

        _put_github_file(
            ONTOLOGY_REPO_NAME,
            CHANGELOG_FILE,
            new_changelog_content,
            f"{prefix} update changelog for {ver}",
            _get_file_sha(ONTOLOGY_REPO_NAME, CHANGELOG_FILE),
        )

        # Create tag
        logger.info(f"Creating tag v{ver}...")
        head = session.get(
            f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{ONTOLOGY_REPO_NAME}/git/ref/heads/main",
            headers=_get_github_headers(),
            expire_after=0,
        )
        head.raise_for_status()
        commit_sha = head.json()["object"]["sha"]

        tag_name = f"v{ver}"
        requests.post(
            f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{ONTOLOGY_REPO_NAME}/git/refs",
            headers=_get_github_headers(),
            json={"ref": f"refs/tags/{tag_name}", "sha": commit_sha},
        ).raise_for_status()

        # Invalidate cache
        _invalidate_cache_urls(
            ONTOLOGY_REPO_NAME,
            [
                ONTOLOGY_TTL_PROCESSED,
                ANNOTATION_GUIDELINES_PATH,
                VERSION_FILE,
                CHANGELOG_FILE,
            ],
            tag_name,
        )

        logger.info(f"Successfully published ontology version {ver} to GitHub")

        return {
            "success": True,
            "version": ver,
            "tag": tag_name,
            "commit": commit_sha,
            "files": {
                "processed_ttl": ONTOLOGY_TTL_PROCESSED,
                "guidelines": ANNOTATION_GUIDELINES_PATH,
            },
            "message": f"Ontology and guidelines successfully published to GitHub for version {ver}",
        }

    except requests.RequestException as e:
        logger.error(f"GitHub API error during publish: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error publishing ontology to GitHub: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/ontology/update_db")
async def update_ontology_db(
    request: OntologyUpdateDBRequest,
    #current_user=Depends(get_current_user),
):
    """
    Update ontology entry in database with final version and data.
    Should be called after successful GitHub publish.
    """
    try:
        logger.info(f"Updating database entry for {request.regest_id} from v{request.old_version} to v{request.new_version}...")
        
        # Get annotation for linking
        annotation = await annotated.get_annotated_regest_by_id_and_version(
            request.regest_id,
            request.annotation_version
        )
        
        if not annotation:
            logger.warning(f"Annotation not found for linking: {request.regest_id} v{request.annotation_version}")
        
        # Update ontology with all final data including new version
        ontology_updates = {
            "version": request.new_version,
            "explanation": request.explanation,
            "tbox": request.tbox,
            "abox": request.abox,
        }
        
        if annotation:
            ontology_updates["annotations"] = [{"annotations_collection_id": annotation.mongo_id}]
        
        ontology_updated = await ontologies.update_ontology(
            request.regest_id,
            request.old_version,
            ontology_updates
        )
        
        if not ontology_updated:
            raise HTTPException(
                status_code=400,
                detail=f"Failed to update ontology in database for {request.regest_id}"
            )
        
        # Create bidirectional link in annotation entry
        if annotation:
            ontology_entry = await ontologies.get_ontology_by_id_and_version(
                request.regest_id,
                request.new_version
            )
            if ontology_entry:
                annotation_updates = {
                    "ontology": {"ontology_collection_id": ontology_entry.mongo_id}
                }
                await annotated.update_annotated_regest(
                    request.regest_id,
                    request.annotation_version,
                    annotation_updates
                )

        logger.info(f"Successfully updated database for ontology {request.regest_id} v{request.new_version}")

        return {
            "success": True,
            "regest_id": request.regest_id,
            "version": request.new_version,
            "message": f"Database updated successfully for ontology version {request.new_version}",
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating ontology in database: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    
if __name__ == "__main__":

    if not GITHUB_TOKEN:
        print(
            "Warning: GITHUB_TOKEN is not set. GitHub API calls will not work.",
            file=sys.stderr,
        )

    uvicorn.run(app, host="0.0.0.0", port=8000)


    # # Get a single regest without version
    # curl -X GET "http://localhost:8000/api/regest/10300057" | jq

    # Get metadata
    # curl http://localhost:8000/api/regests/metadata?page=292 | jq

    # Annotated regest
    # curl -X GET "http://localhost:8000/api/regest/10300630" | jq

    # NER
    # curl -X POST "http://localhost:8000/api/ner/generate"   -H "Content-Type: application/json"   -d '{
    # "model": "gpt-4o",
    # "guideline_version": "0.12.1",
    # "regest_ids": ["10301011"],
    # "top_n": 3,
    # "example_limit": 5
    # }'