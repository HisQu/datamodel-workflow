import asyncio
import base64
import concurrent.futures
import json
import random
from typing import Any, Awaitable, Callable, Dict, Optional
import os
import sys
import logging
from types import SimpleNamespace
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
from .progress_sessions import (
    create_progress_session,
    ensure_progress_indexes,
    finalize_progress,
    get_progress,
    update_progress,
)
from .ontology_contracts import (
    OntologyGeneratedData,
    OntologyGenerateStartResponse,
    OntologyGenerationTerminalResult,
    OntologyProgressResponse,
    build_ontology_generation_request_data,
    normalize_ontology_generation_payload,
)
from .api_models import (
    AnnotationAcceptRequest,
    AnnotationRejectRequest,
    AnnotationReviewRequest,
    NERRequest,
    PaginatedResponse,
    OntologyAcceptRequest,
    OntologyGenerateRequest,
    OntologyMergeRequest,
    OntologyPublishToGitRequest,
    OntologyRejectRequest,
    OntologyRegenerateRequest,
    OntologyReviewRequest,
    OntologyTboxDiffRequest,
    OntologyUpdateDBRequest,
    OntologyUploadRequest,
    RegestMetadata,
    RegestUpdate,
)
from .annotation_entities import (
    normalize_subentry_entities as _normalize_subentry_entities,
    transform_pipeline_result_to_entities as _transform_pipeline_result_to_entities,
)
from .ontology_helpers import (
    CONTEXT_MODE_FULL_ONTOLOGY,
    CONTEXT_MODE_RAG,
    OPA_FULL_ONTOLOGY_MAX_CHARS,
    _build_tbox_diff,
    _ensure_opa_full_ontology_char_limit,
    _estimate_token_count,
    _resolve_context_mode_policy,
    merge_ontologies,
)

from rg_ontology_processor import process_ttl_content
from rg_ontology_processor.generate_annotation_guidelines import generate_guidelines_from_string

import opa.generation_methods as opa_generation_methods
from opa.generation_methods import generate_ontology_snippet, regenerate_ontology_snippet
from gta.AssistantAPI.assistant_api import AssistantAPIClient

import uuid
from datetime import datetime, date


load_dotenv()

try:
    from pymongo.errors import (
        AutoReconnect,
        ConnectionFailure,
        NetworkTimeout,
        ServerSelectionTimeoutError,
    )

    TRANSIENT_MONGO_WRITE_ERRORS = (
        AutoReconnect,
        ConnectionFailure,
        NetworkTimeout,
        ServerSelectionTimeoutError,
    )
except Exception:  # pragma: no cover
    TRANSIENT_MONGO_WRITE_ERRORS = tuple()

# Temporary compatibility shim:
# Some GTA versions return a dict for Gemini runs, while OPA currently expects
# an object exposing ".status". Normalize dict runs to SimpleNamespace so both
# access styles continue to work.
_original_wait_for_run_completion = AssistantAPIClient.wait_for_run_completion


async def _wait_for_run_completion_compat(self):
    run_obj = await _original_wait_for_run_completion(self)
    if isinstance(run_obj, dict):
        return SimpleNamespace(**run_obj)
    return run_obj


AssistantAPIClient.wait_for_run_completion = _wait_for_run_completion_compat


# Temporary resilience shim:
# OPA currently treats thread-message persistence failures as fatal for generation,
# even when Stage 1+2 generation succeeded. We degrade these specific errors to
# non-fatal "ok" so ontology generation can complete while MongoDB thread logging
# is temporarily impaired.
_original_opa_add_message_to_thread = opa_generation_methods.add_message_to_thread


async def _opa_add_message_to_thread_resilient(
    thread_id, message, user_id, agent
):
    max_attempts = 3
    base_delay_seconds = 0.2
    last_result = None

    for attempt in range(1, max_attempts + 1):
        try:
            result = await _original_opa_add_message_to_thread(
                thread_id=thread_id,
                message=message,
                user_id=user_id,
                agent=agent,
            )
        except Exception as exc:
            error_message = str(exc)
            is_transient_mongo_error = isinstance(exc, TRANSIENT_MONGO_WRITE_ERRORS) or (
                "connection pool paused" in error_message.lower()
                or "autoreconnect" in error_message.lower()
            )

            if not is_transient_mongo_error:
                raise

            if attempt < max_attempts:
                delay = base_delay_seconds * attempt
                logger.warning(
                    "Transient OPA thread logging exception in thread '%s' (agent=%s), retry %s/%s in %.1fs: %s",
                    thread_id,
                    agent,
                    attempt,
                    max_attempts,
                    delay,
                    error_message,
                )
                await asyncio.sleep(delay)
                continue

            logger.warning(
                "Non-fatal OPA thread logging exception ignored for thread '%s' (agent=%s) after %s attempts: %s",
                thread_id,
                agent,
                max_attempts,
                error_message,
            )
            return {"status": "ok", "message": "Thread logging temporarily unavailable."}

        last_result = result

        if not (isinstance(result, dict) and result.get("status") == "error"):
            return result

        error_message = str(result.get("message", ""))
        if not error_message.startswith("Error adding message to thread"):
            return result

        if attempt < max_attempts:
            delay = base_delay_seconds * attempt
            logger.warning(
                "Transient OPA thread logging failure in thread '%s' (agent=%s), retry %s/%s in %.1fs: %s",
                thread_id,
                agent,
                attempt,
                max_attempts,
                delay,
                error_message,
            )
            await asyncio.sleep(delay)
            continue

        logger.warning(
            "Non-fatal OPA thread logging failure ignored for thread '%s' (agent=%s) after %s attempts: %s",
            thread_id,
            agent,
            max_attempts,
            error_message,
        )
        return {"status": "ok", "message": "Thread logging temporarily unavailable."}

    return last_result


opa_generation_methods.add_message_to_thread = _opa_add_message_to_thread_resilient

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


@app.on_event("startup")
async def _ensure_startup_indexes():
    await auth.ensure_auth_indexes()
    await ensure_progress_indexes()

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
ONTOLOGY_TTL_PROCESSED = "files/processed/rg_ontology.ttl"

# New annotations that reside in the onto repo
ANNOTATION_GUIDELINES_PATH = "files/guidelines/rg_annotation_guidelines.md"

DEFAULT_ONTOLOGY_UNAVAILABLE_MAX_ATTEMPTS = 3
DEFAULT_ONTOLOGY_UNAVAILABLE_BASE_DELAY_SECONDS = 2.0

try:
    ONTOLOGY_UNAVAILABLE_MAX_ATTEMPTS = max(
        1,
        int(
            os.getenv(
                "ONTOLOGY_UNAVAILABLE_MAX_ATTEMPTS",
                str(DEFAULT_ONTOLOGY_UNAVAILABLE_MAX_ATTEMPTS),
            )
        ),
    )
except ValueError:
    ONTOLOGY_UNAVAILABLE_MAX_ATTEMPTS = DEFAULT_ONTOLOGY_UNAVAILABLE_MAX_ATTEMPTS

try:
    ONTOLOGY_UNAVAILABLE_BASE_DELAY_SECONDS = max(
        0.0,
        float(
            os.getenv(
                "ONTOLOGY_UNAVAILABLE_BASE_DELAY_SECONDS",
                str(DEFAULT_ONTOLOGY_UNAVAILABLE_BASE_DELAY_SECONDS),
            )
        ),
    )
except ValueError:
    ONTOLOGY_UNAVAILABLE_BASE_DELAY_SECONDS = DEFAULT_ONTOLOGY_UNAVAILABLE_BASE_DELAY_SECONDS

# Keep OPA's own runtime guardrail in sync with the parsed startup value.
os.environ["OPA_FULL_ONTOLOGY_MAX_CHARS"] = str(OPA_FULL_ONTOLOGY_MAX_CHARS)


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


def _attach_progress_future_logging(
    future: asyncio.Future | concurrent.futures.Future,
    *,
    session_id: str,
) -> None:
    """Log unobserved progress-update failures from fire-and-forget scheduling."""
    def _on_done(done_future):
        try:
            done_future.result()
        except Exception:
            logger.exception(
                "Progress update failed for session '%s'",
                session_id,
            )

    future.add_done_callback(_on_done)


def _schedule_progress_update(
    *,
    session_id: str,
    owner_user_id: str,
    step: str,
    percent: float,
    target_loop: Optional[asyncio.AbstractEventLoop] = None,
) -> None:
    """Fire-and-forget progress update from synchronous callbacks."""
    try:
        loop = asyncio.get_running_loop()
        task = loop.create_task(
            update_progress(
                session_id=session_id,
                owner_user_id=owner_user_id,
                step=step,
                percent=percent,
            )
        )
        _attach_progress_future_logging(task, session_id=session_id)
    except RuntimeError:
        if target_loop and target_loop.is_running():
            thread_future = asyncio.run_coroutine_threadsafe(
                update_progress(
                    session_id=session_id,
                    owner_user_id=owner_user_id,
                    step=step,
                    percent=percent,
                ),
                target_loop,
            )
            _attach_progress_future_logging(thread_future, session_id=session_id)
            return
        logger.warning(
            "Skipping progress update for session '%s': no running event loop",
            session_id,
        )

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
        expire_after=60,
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
    response = session.get(url, headers=_get_github_headers(), expire_after=60)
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
    file_response = session.get(file_url, headers=_get_github_headers(), expire_after=60)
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
    file_response = session.get(file_url, headers=_get_github_headers(), expire_after=60)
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

def _is_transient_generation_unavailable_error(message: Optional[str]) -> bool:
    if not message:
        return False

    lowered = message.lower()
    transient_markers = (
        "503",
        "unavailable",
        "service unavailable",
        "high demand",
        "resource exhausted",
        "try again later",
        "temporarily unavailable",
        "backend error",
    )
    return any(marker in lowered for marker in transient_markers)


async def _run_generate_ontology_with_unavailable_retries(
    *,
    request_data: Dict[str, Any],
    model_name: str,
    progress_callback: Optional[Callable[[str, float], None]] = None,
    max_attempts: int = ONTOLOGY_UNAVAILABLE_MAX_ATTEMPTS,
    base_delay_seconds: float = ONTOLOGY_UNAVAILABLE_BASE_DELAY_SECONDS,
    generator: Callable[..., Awaitable[Any]] = generate_ontology_snippet,
) -> tuple[Optional[dict], Optional[str]]:
    attempts = max(1, max_attempts)

    for attempt in range(1, attempts + 1):
        try:
            raw_result = await generator(
                data=request_data,
                model_name=model_name,
                progress_callback=progress_callback,
            )
            generated_data, pipeline_error = normalize_ontology_generation_payload(raw_result)
            if not pipeline_error:
                return generated_data.model_dump() if generated_data else None, None

            if _is_transient_generation_unavailable_error(pipeline_error) and attempt < attempts:
                delay = base_delay_seconds * attempt
                logger.warning(
                    "Transient ontology generation unavailability, retry %s/%s in %.1fs: %s",
                    attempt,
                    attempts,
                    delay,
                    pipeline_error,
                )
                if progress_callback:
                    progress_callback(
                        f"Model temporarily unavailable, retrying (attempt {attempt + 1}/{attempts})",
                        55.0,
                    )
                await asyncio.sleep(delay)
                continue

            return None, pipeline_error
        except Exception as exc:
            error_message = str(exc)
            if _is_transient_generation_unavailable_error(error_message) and attempt < attempts:
                delay = base_delay_seconds * attempt
                logger.warning(
                    "Transient ontology generation exception, retry %s/%s in %.1fs: %s",
                    attempt,
                    attempts,
                    delay,
                    error_message,
                )
                if progress_callback:
                    progress_callback(
                        f"Model temporarily unavailable, retrying (attempt {attempt + 1}/{attempts})",
                        55.0,
                    )
                await asyncio.sleep(delay)
                continue
            return None, error_message

    return None, "Ontology generation failed after retries."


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

        # Normalize to 1-based indices for API payload keyed as "1..n"
        normalized_subentry_entities = _normalize_subentry_entities(
            selected_annotation.subentry_entities,
            target_base=1,
            total_subentries=len(raw_regest.subentries),
        )

        # Group subentry entities by index
        entities_by_subentry = {}
        for entity in normalized_subentry_entities:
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

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching regest {regest_id}: {e}")
        await close_mongo_client()
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/regests/random")
@app.get("/api/regest/random")
async def get_random_regest(
    seed: Optional[int] = None,
    current_user=Depends(get_current_user),
):
    """Pick a random regest id from the full RG_raw collection and return raw payload."""
    try:
        raw_collection = await get_collection(DB_NAME, RAW_COLLECTION_NAME)
        if raw_collection is None:
            raise HTTPException(status_code=500, detail="Raw regest collection unavailable.")

        total_regests = await raw_collection.count_documents({})
        if total_regests <= 0:
            raise HTTPException(status_code=404, detail="No regests available.")

        if seed is None:
            seed = random.SystemRandom().randrange(0, 2**31 - 1)

        random_index = seed % total_regests
        cursor = raw_collection.find({}, {"id": 1, "_id": 0}).sort("id", 1).skip(random_index).limit(1)
        docs = await cursor.to_list(length=1)
        if not docs:
            raise HTTPException(status_code=404, detail="Could not select random regest.")

        regest_id = docs[0]["id"]
        raw_regest = await rg_raw.get_regest_raw_by_regest_id(regest_id)
        if not raw_regest:
            raise HTTPException(status_code=404, detail=f"Regest with id {regest_id} not found.")

        full_text_parts = [raw_regest.header]
        if raw_regest.subentries:
            for subentry_text in raw_regest.subentries:
                full_text_parts.append(subentry_text)
        full_text = "\n".join(full_text_parts)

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

        return {
            "success": True,
            "id": regest_id,
            "ordinal_index": random_index + 1,
            "total_regests": total_regests,
            "seed": seed,
            "type": "raw",
            "data": regesta_data,
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error selecting random regest: {e}")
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
    current_user=Depends(get_current_user),
):
    """Run NER pipeline to generate annotations for specified regests."""
    regest_id = request.regest_ids[0] if request.regest_ids else None
    owner_user_id = str(current_user["_id"])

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
        await create_progress_session(
            session_id=session_id,
            kind="ner",
            owner_user_id=owner_user_id,
            step="initializing",
            percent=0.0,
        )

        progress_loop = asyncio.get_running_loop()

        def update_progress_callback(step: str, percent: float):
            """Callback function to update progress asynchronously."""
            _schedule_progress_update(
                session_id=session_id,
                owner_user_id=owner_user_id,
                step=step,
                percent=percent,
                target_loop=progress_loop,
            )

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
                        await finalize_progress(
                            session_id=session_id,
                            owner_user_id=owner_user_id,
                            step="Complete",
                            percent=1.0,
                            result={
                                "success": True,
                                "message": result.message,
                                "processed_count": len(result.processed_data),
                                "errors": result.errors,
                            },
                        )
                        
                    # Handle errors during saving generated data
                    except Exception as e:
                        try:
                            await annotated.delete_annotated_regest(regest_id, request.guideline_version)
                        except Exception: 
                            pass
                        await finalize_progress(
                            session_id=session_id,
                            owner_user_id=owner_user_id,
                            step="Error",
                            percent=1.0,
                            result={
                                "success": False,
                                "message": str(e),
                                "processed_count": 0,
                                "errors": [str(e)],
                            },
                        )
                
                # Handle pipeline failure
                elif not result.success:
                    try:
                        await annotated.delete_annotated_regest(regest_id, request.guideline_version)
                    except Exception: 
                        pass
                    await finalize_progress(
                        session_id=session_id,
                        owner_user_id=owner_user_id,
                        step="Error",
                        percent=1.0,
                        result={
                            "success": False,
                            "message": result.message,
                            "processed_count": 0,
                            "errors": result.errors,
                        },
                    )
                
            # Handle unexpected exceptions
            except Exception as e:
                logger.error(f"Background pipeline error: {e}")
                try:
                    await annotated.delete_annotated_regest(regest_id, request.guideline_version)
                except Exception: 
                    pass
                await finalize_progress(
                    session_id=session_id,
                    owner_user_id=owner_user_id,
                    step="Error",
                    percent=1.0,
                    result={
                        "success": False,
                        "message": str(e),
                        "processed_count": 0,
                        "errors": [str(e)],
                    },
                )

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
async def get_ner_progress(
    session_id: str,
    current_user=Depends(get_current_user),
):
    """Get current progress for a NER generation session."""
    owner_user_id = str(current_user["_id"])
    progress = await get_progress(session_id=session_id, owner_user_id=owner_user_id)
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
    if progress.get("result") is not None:
        response["result"] = progress["result"]
    
    return response

@app.post("/api/ner/review")
async def review_ner_annotation(
    request: AnnotationReviewRequest,
    current_user=Depends(get_current_user),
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
        
        # Normalize to 0-based indices for editor logic.
        normalized_subentry_entities = _normalize_subentry_entities(
            annotation_entry.subentry_entities,
            target_base=0,
        )

        # Format the response for the review dialog
        return {
            "success": True,
            "data": {
                "regest_id": annotation_entry.regest_id,
                "version": annotation_entry.version,
                "header_entities": annotation_entry.header_entities,
                "subentry_entities": normalized_subentry_entities,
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
    current_user=Depends(get_current_user),
):
    """Accept and save modified annotations to the database."""
    try:
        # Persist normalized 0-based indices to keep pipeline/indexing consistent.
        normalized_subentry_entities = _normalize_subentry_entities(
            request.subentry_entities,
            target_base=0,
        )

        # Prepare updates
        updates = {
            "header_entities": request.header_entities,
            "subentry_entities": normalized_subentry_entities,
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
    current_user=Depends(get_current_user),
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
    current_user=Depends(get_current_user)
):
    """Get all available tags from the Ontology-Development repository."""
    try:
        tag_list = _get_github_tags(ONTOLOGY_REPO_NAME)
        return {"success": True, "tags": tag_list}
    except requests.RequestException as e:
        logger.error(f"Error fetching ontology tags from GitHub: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/github_ontology/files/{tag}")
async def get_ontology_files(
    tag, 
    current_user=Depends(get_current_user)
):
    """Get ttl file (raw and processed) from a tag/version."""
    try:
        files = {}
        file_paths = [
            ("ttl_raw", ONTOLOGY_TTL_RAW),
            ("ttl_processed", ONTOLOGY_TTL_PROCESSED),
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

# Ontology generation
# ---------------------------------------------------------------
@app.post("/api/github_ontology/upload")
async def upload_ontology_files(
    payload: OntologyUploadRequest,
    current_user=Depends(get_current_user),
):
    """
    Upload and process ttl ontology file.
    Processes it using uuid_to_label and pushes to the Ontology-Development repository.
    Also auto-generates annotation guidelines from the processed ontology.
    
    Args:
        payload: Contains raw content, version, and changelog entry
        current_user: Authenticated user
    
    Returns:
        Success response with file paths and commit SHA
    """
    try:
        prefix = payload.commit_prefix or "[RELEASE]"
        ver = payload.version

        logger.info(f"Processing ontology file for version {ver}...")
        
        logger.info(f"  Processing TTL content...")
        processed_ttl_content = process_ttl_content(payload.ttl_content)

        logger.info("Generating annotation guidelines from ontology...")
        try:
            guidelines_content = generate_guidelines_from_string(processed_ttl_content, ver)
        except Exception as e:
            logger.error(f"Failed to generate guidelines: {e}")
            raise HTTPException(
                status_code=500,
                detail=f"Failed to generate annotation guidelines: {str(e)}"
            )

        logger.info(f"Uploading raw file...")
        _put_github_file(
            ONTOLOGY_REPO_NAME,
            ONTOLOGY_TTL_RAW,
            payload.ttl_content,
            f"{prefix} add raw TTL {ver}",
            _get_file_sha(ONTOLOGY_REPO_NAME, ONTOLOGY_TTL_RAW),
        )

        logger.info(f"Uploading processed file...")
        _put_github_file(
            ONTOLOGY_REPO_NAME,
            ONTOLOGY_TTL_PROCESSED,
            processed_ttl_content,
            f"{prefix} update processed TTL to {ver}",
            _get_file_sha(ONTOLOGY_REPO_NAME, ONTOLOGY_TTL_PROCESSED),
        )

        logger.info("Uploading annotation guidelines...")
        _put_github_file(
            ONTOLOGY_REPO_NAME,
            ANNOTATION_GUIDELINES_PATH,
            guidelines_content,
            f"{prefix} auto-generate guidelines for {ver}",
            _get_file_sha(ONTOLOGY_REPO_NAME, ANNOTATION_GUIDELINES_PATH),
        )

        logger.info(f"Updating version file...")
        _put_github_file(
            ONTOLOGY_REPO_NAME,
            VERSION_FILE,
            ver + "\n",
            f"{prefix} bump VERSION to {ver}",
            _get_file_sha(ONTOLOGY_REPO_NAME, VERSION_FILE),
        )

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
            expire_after=60,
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
                ONTOLOGY_TTL_PROCESSED,
                ANNOTATION_GUIDELINES_PATH,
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
                "processed_ttl": ONTOLOGY_TTL_PROCESSED,
                "guidelines": ANNOTATION_GUIDELINES_PATH,
            },
            "message": f"Ontology files and annotation guidelines successfully uploaded and processed for version {ver}",
        }

    except requests.RequestException as e:
        logger.error(f"Error uploading ontology files: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        logger.error(f"Error processing ontology files: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/ontology/context-mode-capabilities")
async def get_ontology_context_mode_capabilities(
    model_name: str,
    ontology_version: str,
    current_user=Depends(get_current_user),
):
    """Return whether full ontology context is allowed for the selected model/version."""
    try:
        ttl_content = _get_processed_ontology_content(ontology_version)
    except Exception as e:
        logger.warning(
            "Could not fetch ontology content for context capability check (version=%s, model=%s): %s",
            ontology_version,
            model_name,
            e,
        )
        return {
            "success": False,
            "message": f"Failed to load ontology content: {e}",
        }

    policy = _resolve_context_mode_policy(
        requested_context_mode=CONTEXT_MODE_FULL_ONTOLOGY,
        model_name=model_name,
        ttl_content=ttl_content,
    )

    return {
        "success": True,
        "model_name": model_name,
        "ontology_version": ontology_version,
        "can_use_full_ontology": policy["can_use_full_ontology"],
        "estimated_ontology_tokens": policy["estimated_ontology_tokens"],
        "threshold_tokens": policy["threshold_tokens"],
        "context_window_tokens": policy["context_window_tokens"],
        "context_window_source": policy["context_window_source"],
        "token_count_source": policy["token_count_source"],
        "context_exceeded": policy["context_exceeded"],
        "show_overflow_warning": policy["show_overflow_warning"],
        "overflow_warning_message": policy["overflow_warning_message"],
    }


@app.post("/api/ontology/generate", response_model=OntologyGenerateStartResponse)
async def generate_ontology(
    request: OntologyGenerateRequest,
    current_user=Depends(get_current_user),
):
    """Generate ontology snippet using AI pipeline."""
    regest_id = request.regest_id
    version = request.version
    annotation_version = request.annotation_version
    ontology_version = request.ontology_version
    user_id = str(current_user["_id"])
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

        # Ensure annotation subentry indices are 0-based before OPA prompt generation.
        normalized_subentry_entities = _normalize_subentry_entities(
            annotation.subentry_entities,
            target_base=0,
            total_subentries=len(raw_regest.subentries),
        )
        normalize_success = await annotated.update_annotated_regest(
            regest_id,
            annotation_version,
            {"subentry_entities": normalized_subentry_entities},
        )
        if not normalize_success:
            raise HTTPException(
                status_code=500,
                detail=f"Failed to normalize annotation indices for regest {regest_id} v{annotation_version}",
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
            logger.info(
                "Fetching ontology context from %s/%s...",
                ONTOLOGY_REPO_NAME,
                ONTOLOGY_TTL_PROCESSED,
            )
            ttl_content = _get_processed_ontology_content(ontology_version)
            if ttl_content:
                logger.debug(
                    "DEBUG: Successfully fetched ontology content. Length: %s chars",
                    len(ttl_content),
                )
            else:
                logger.debug("DEBUG: Fetched ontology content was empty")
        except Exception as e:
            logger.warning(f"Warning: Could not fetch ontology for RAG context: {e}")

        context_mode_policy = _resolve_context_mode_policy(
            requested_context_mode=request.context_mode,
            model_name=request.model_name,
            ttl_content=ttl_content,
        )
        ontology_chars = len(ttl_content or "")
        opa_limit_adjustment = _ensure_opa_full_ontology_char_limit(
            requested_context_mode=request.context_mode,
            ontology_chars=ontology_chars,
        )
        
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
        await create_progress_session(
            session_id=session_id,
            kind="ontology",
            owner_user_id=user_id,
            step="Initializing...",
            percent=0.0,
        )

        progress_loop = asyncio.get_running_loop()

        def update_progress_callback(step: str, percent: float):
            """Callback function to update progress asynchronously."""
            _schedule_progress_update(
                session_id=session_id,
                owner_user_id=user_id,
                step=step,
                percent=percent,
                target_loop=progress_loop,
            )
        
        # Run pipeline in background
        async def run_ontology_pipeline_background():
            try:
                generation_request_data = build_ontology_generation_request_data(
                    user_id=user_id,
                    regest_id=regest_id,
                    user_input=request.user_input,
                    min_example_version=request.min_example_version,
                    ttl_content=ttl_content,
                    context_mode=context_mode_policy["effective_context_mode"],
                    use_only_existing_ontology_terms=request.use_only_existing_ontology_terms,
                )
                generated_data, pipeline_error = await _run_generate_ontology_with_unavailable_retries(
                    request_data=generation_request_data,
                    model_name=request.model_name,
                    progress_callback=update_progress_callback,
                )
                if pipeline_error:
                    try:
                        await ontologies.delete_ontology(placeholder_id)
                    except Exception:
                        pass
                    await finalize_progress(
                        session_id=session_id,
                        owner_user_id=user_id,
                        step="Error",
                        percent=1.0,
                        result={
                            "success": False,
                            "message": pipeline_error,
                        },
                    )
                    return
                if generated_data is None:
                    try:
                        await ontologies.delete_ontology(placeholder_id)
                    except Exception:
                        pass
                    await finalize_progress(
                        session_id=session_id,
                        owner_user_id=user_id,
                        step="Error",
                        percent=1.0,
                        result={
                            "success": False,
                            "message": "Ontology generation finished without payload.",
                        },
                    )
                    return
                generated_payload = OntologyGeneratedData.model_validate(generated_data)
                
                # Update ontology with generated data
                try:
                    updates = {
                        "explanation": generated_payload.explanation,
                        "tbox": generated_payload.tbox,
                        "abox": generated_payload.abox,
                    }
                    
                    success = await ontologies.update_ontology(regest_id, version, updates)
                    if not success:
                        raise Exception("Failed to update ontology entry with generated data")
                    
                    await finalize_progress(
                        session_id=session_id,
                        owner_user_id=user_id,
                        step="Complete",
                        percent=1.0,
                        result={
                            "success": True,
                            "message": f"Ontology generated for regest {regest_id} v{version}",
                            "data": generated_payload.model_dump(),
                            "ontology_id": str(placeholder_id),
                        },
                    )

                    # DEBUG: store the data in a file for inspection
                    debug_output_path = f"debug_ontology_{regest_id}_v{version}.json"
                    debug_dir = "debug_output"
                    if not os.path.exists(debug_dir):
                        os.makedirs(debug_dir)
                    debug_output_path = os.path.join(debug_dir, f"debug_ontology_{regest_id}_v{version}.json")
                    
                    debug_data = {
                        "timestamp": datetime.now().isoformat(),
                        "annotation_version": annotation_version,
                        "ontology_version": ontology_version,
                        "user_input": request.user_input,
                        "context_mode_requested": context_mode_policy["requested_context_mode"],
                        "context_mode_effective": context_mode_policy["effective_context_mode"],
                        "context_mode_threshold_tokens": context_mode_policy["threshold_tokens"],
                        "context_mode_estimated_ontology_tokens": context_mode_policy["estimated_ontology_tokens"],
                        "context_mode_ontology_chars": ontology_chars,
                        "context_mode_opa_limit_before_chars": opa_limit_adjustment["limit_before"],
                        "context_mode_opa_limit_after_chars": opa_limit_adjustment["limit_after"],
                        "context_mode_opa_limit_auto_raised": opa_limit_adjustment["auto_raised"],
                        "use_only_existing_ontology_terms": bool(request.use_only_existing_ontology_terms),
                        "explanation": generated_payload.explanation,
                        "tbox": generated_payload.tbox,
                        "abox": generated_payload.abox,
                        "prompts": generated_payload.prompts.model_dump(),
                    }
                    with open(debug_output_path, "w", encoding='utf-8') as debug_file:
                        json.dump(debug_data, debug_file, indent=2, ensure_ascii=False)
                    logger.info(f"Debug data written to: {debug_output_path}")

                # Handle save errors   
                except Exception as e:
                    try:
                        await ontologies.delete_ontology(placeholder_id)
                    except Exception:
                        pass
                    await finalize_progress(
                        session_id=session_id,
                        owner_user_id=user_id,
                        step="Error",
                        percent=1.0,
                        result={
                            "success": False,
                            "message": f"Failed to save generated ontology: {str(e)}",
                        },
                    )
                    
            except Exception as e:
                logger.error(f"Background ontology pipeline error: {e}")
                try:
                    await ontologies.delete_ontology(placeholder_id)
                except Exception:
                    pass
                await finalize_progress(
                    session_id=session_id,
                    owner_user_id=user_id,
                    step="Error",
                    percent=1.0,
                    result={
                        "success": False,
                        "message": str(e),
                    },
                )

        asyncio.create_task(run_ontology_pipeline_background())

        # Return immediately with session ID
        return OntologyGenerateStartResponse(
            success=True,
            message="Ontology generation started",
            session_id=session_id,
            ontology_id=str(placeholder_id),
            use_only_existing_ontology_terms=bool(request.use_only_existing_ontology_terms),
            context_mode_requested=context_mode_policy["requested_context_mode"],
            context_mode_effective=context_mode_policy["effective_context_mode"],
            context_mode_threshold_tokens=context_mode_policy["threshold_tokens"],
            context_mode_estimated_ontology_tokens=context_mode_policy["estimated_ontology_tokens"],
            context_mode_context_window_tokens=context_mode_policy["context_window_tokens"],
            context_mode_context_window_source=context_mode_policy["context_window_source"],
            context_mode_token_count_source=context_mode_policy["token_count_source"],
            context_mode_context_exceeded=context_mode_policy["context_exceeded"],
            context_mode_show_overflow_warning=context_mode_policy["show_overflow_warning"],
        )
    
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

@app.get("/api/ontology/progress/{session_id}", response_model=OntologyProgressResponse)
async def get_ontology_progress(
    session_id: str,
    current_user=Depends(get_current_user),
):
    """Get current progress for an ontology generation session."""
    owner_user_id = str(current_user["_id"])
    progress = await get_progress(session_id=session_id, owner_user_id=owner_user_id)
    if not progress:
        return OntologyProgressResponse(
            success=False,
            message="Session not found or expired",
        )

    terminal_result = None
    if progress.get("result") is not None:
        try:
            terminal_result = OntologyGenerationTerminalResult.model_validate(progress["result"])
        except Exception:
            logger.warning(
                "Ontology progress session '%s' contains invalid terminal result payload.",
                session_id,
            )

    return OntologyProgressResponse(
        success=True,
        step=progress["step"],
        percent=progress["percent"],
        result=terminal_result,
    )

@app.post("/api/ontology/generate_test")
async def generate_ontology_test(
    request: OntologyGenerateRequest,
    current_user=Depends(get_current_user),
):
    """
    Test endpoint that generates a dummy ontology without calling the AI pipeline.
    Useful for efficient testing of the frontend and database operations.
    Uses session tracking like the real /generate endpoint.
    """
    regest_id = request.regest_id
    version = request.version
    annotation_version = request.annotation_version
    user_id = str(current_user["_id"])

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
        await create_progress_session(
            session_id=session_id,
            kind="ontology-test",
            owner_user_id=user_id,
            step="Initializing...",
            percent=0.0,
        )

        progress_loop = asyncio.get_running_loop()

        def update_progress_callback(step: str, percent: float):
            """Callback function to update progress asynchronously."""
            _schedule_progress_update(
                session_id=session_id,
                owner_user_id=user_id,
                step=step,
                percent=percent,
                target_loop=progress_loop,
            )
        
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
                    await finalize_progress(
                        session_id=session_id,
                        owner_user_id=user_id,
                        step="Complete",
                        percent=1.0,
                        result={
                            "success": True,
                            "message": f"Test ontology generated for regest {regest_id} v{version}",
                            "data": {
                                "explanation": dummy_explanation,
                                "tbox": dummy_tbox,
                                "abox": dummy_abox,
                            },
                            "ontology_id": placeholder_id,
                        },
                    )
                
                # Handle save errors   
                except Exception as e:
                    try:
                        await ontologies.delete_ontology(placeholder_id)
                    except Exception:
                        pass
                    await finalize_progress(
                        session_id=session_id,
                        owner_user_id=user_id,
                        step="Error",
                        percent=1.0,
                        result={
                            "success": False,
                            "message": f"Failed to save test ontology: {str(e)}",
                        },
                    )
                    
            except Exception as e:
                print(f"Background test ontology error: {e}", file=sys.stderr)
                try:
                    await ontologies.delete_ontology(placeholder_id)
                except Exception:
                    pass
                await finalize_progress(
                    session_id=session_id,
                    owner_user_id=user_id,
                    step="Error",
                    percent=1.0,
                    result={
                        "success": False,
                        "message": str(e),
                    },
                )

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
    current_user=Depends(get_current_user),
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


@app.post("/api/ontology/tbox-diff")
async def ontology_tbox_diff(
    request: OntologyTboxDiffRequest,
    current_user=Depends(get_current_user),
):
    """Compare review TBox against base ontology TBox from processed ontology file."""
    try:
        ontology_entry = await ontologies.get_ontology_by_id_and_version(
            request.regest_id,
            request.version,
        )
        if not ontology_entry:
            raise HTTPException(
                status_code=404,
                detail=f"Ontology not found for regest_id='{request.regest_id}', version='{request.version}'",
            )

        candidate_tbox = (request.tbox or "").strip() or str(ontology_entry.tbox or "").strip()
        if not candidate_tbox:
            raise HTTPException(
                status_code=400,
                detail="No candidate TBox content available for diff.",
            )

        selected_ontology_version = (request.ontology_version or request.version or "").strip()
        if not selected_ontology_version:
            raise HTTPException(status_code=400, detail="ontology_version is missing.")

        tag = selected_ontology_version if selected_ontology_version.startswith("v") else f"v{selected_ontology_version}"
        base_ttl, _ = _get_file_from_tag(ONTOLOGY_REPO_NAME, ONTOLOGY_TTL_PROCESSED, tag)
        diff_payload = _build_tbox_diff(base_ttl=base_ttl, candidate_ttl=candidate_tbox)

        return {
            "success": True,
            "data": {
                "regest_id": request.regest_id,
                "version": request.version,
                "ontology_version": selected_ontology_version.lstrip("v"),
                **diff_payload,
            },
        }

    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except requests.RequestException as e:
        logger.error(f"Error loading base ontology for TBox diff: {e}")
        raise HTTPException(status_code=502, detail=f"Could not load base ontology version '{request.ontology_version or request.version}'.")
    except Exception as e:
        logger.error(f"Error computing ontology TBox diff: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/ontology/reject")
async def reject_ontology(
    request: OntologyRejectRequest,
    current_user=Depends(get_current_user),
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
    
@app.post("/api/ontology/accept")
async def accept_ontology(
    request: OntologyAcceptRequest,
    current_user=Depends(get_current_user),
):
    """Accept and finalize the generated ontology by updating it with edited content."""
    try:
        # Get annotation for linking
        annotation = await annotated.get_annotated_regest_by_id_and_version(
            request.regest_id,
            request.annotation_version
        )
        
        if not annotation:
            logger.warning(f"Annotation not found for linking: {request.regest_id} v{request.annotation_version}")
        
        # Update ontology with final edited content
        ontology_updates = {
            "explanation": request.explanation,
            "tbox": request.tbox,
            "abox": request.abox,
        }
        
        if annotation:
            ontology_updates["annotations"] = [{"annotations_collection_id": annotation.mongo_id}]
        
        success = await ontologies.update_ontology(
            request.regest_id,
            request.version,
            ontology_updates
        )
        
        if not success:
            raise HTTPException(
                status_code=400,
                detail=f"Failed to update ontology for regest_id='{request.regest_id}', version='{request.version}'"
            )
        
        # Create bidirectional link in annotation entry
        if annotation:
            ontology_entry = await ontologies.get_ontology_by_id_and_version(
                request.regest_id,
                request.version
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

        return {
            "success": True,
            "message": f"Ontologie akzeptiert und gespeichert für Regest {request.regest_id} v{request.version}"
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error accepting ontology: {e}")
        raise HTTPException(status_code=500, detail=str(e))
if __name__ == "__main__":

    if not GITHUB_TOKEN:
        print(
            "Warning: GITHUB_TOKEN is not set. GitHub API calls will not work.",
            file=sys.stderr,
        )

    uvicorn.run(app, host="0.0.0.0", port=8000)


