import asyncio
import concurrent.futures
import importlib.util
import json
import random
from typing import Any, Awaitable, Callable, Dict, Optional
import os
import sys
import logging
import re
from types import SimpleNamespace
import requests
from dotenv import load_dotenv


def _ensure_stdlib_uuid_preload() -> None:
    """
    Force stdlib `uuid` into sys.modules before importing FastAPI/Pydantic.
    Some environments accidentally install the legacy PyPI `uuid` package
    (Python 2 syntax), which crashes Python 3.12 imports with `32L` literals.
    """
    loaded_uuid = sys.modules.get("uuid")
    loaded_uuid_path = str(getattr(loaded_uuid, "__file__", "")).replace("\\", "/").lower()
    if loaded_uuid is not None and "/site-packages/uuid.py" not in loaded_uuid_path:
        return

    if loaded_uuid is not None:
        sys.modules.pop("uuid", None)

    stdlib_uuid_path = os.path.join(os.path.dirname(os.__file__), "uuid.py")
    spec = importlib.util.spec_from_file_location("uuid", stdlib_uuid_path)
    if spec is None or spec.loader is None:
        import uuid as stdlib_uuid  # noqa: PLC0415

        sys.modules["uuid"] = stdlib_uuid
        return

    uuid_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(uuid_module)
    sys.modules["uuid"] = uuid_module


_ensure_stdlib_uuid_preload()


_MONGO_URI_CREDENTIALS_PATTERN = re.compile(
    r"(mongodb(?:\+srv)?://[^:/\s@]+:)([^@\s/]+)(@)",
    re.IGNORECASE,
)


def _redact_sensitive_text(value: str) -> str:
    return _MONGO_URI_CREDENTIALS_PATTERN.sub(r"\1***\3", value)


def _install_global_log_redaction() -> None:
    if getattr(logging, "_datamodel_log_redaction_installed", False):
        return

    original_factory = logging.getLogRecordFactory()

    def _redacting_factory(*args, **kwargs):
        record = original_factory(*args, **kwargs)
        if isinstance(record.msg, str):
            record.msg = _redact_sensitive_text(record.msg)

        if isinstance(record.args, tuple):
            record.args = tuple(
                _redact_sensitive_text(arg) if isinstance(arg, str) else arg
                for arg in record.args
            )
        elif isinstance(record.args, dict):
            record.args = {
                key: _redact_sensitive_text(arg) if isinstance(arg, str) else arg
                for key, arg in record.args.items()
            }
        elif isinstance(record.args, str):
            record.args = _redact_sensitive_text(record.args)

        return record

    logging.setLogRecordFactory(_redacting_factory)
    setattr(logging, "_datamodel_log_redaction_installed", True)


_install_global_log_redaction()

from fastapi import Body, Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
from . import auth
from .auth import get_current_user

from MongoDBAPI import RG_raw as rg_raw
from MongoDBAPI import annotated
from MongoDBAPI import ontologies
from MongoDBAPI.database_connector import get_collection
from .progress_sessions import ensure_progress_indexes, update_progress
from .workflow_events import ensure_workflow_event_indexes
from .ontology_contracts import normalize_ontology_generation_payload
from .api_models import OntologyGenerateRequest
from .annotation_entities import (
    normalize_subentry_entities as _normalize_subentry_entities,
)
from .ontology_helpers import (
    OPA_FULL_ONTOLOGY_MAX_CHARS,
    _build_tbox_diff,
    _ensure_opa_full_ontology_char_limit,
    _estimate_token_count,
    _resolve_context_mode_policy,
)
from .github_io import (
    ANNOTATION_GUIDELINES_PATH,
    GITHUB_TOKEN,
    ONTOLOGY_REPO_NAME,
    _get_file_from_tag,
    _get_github_tags,
)
from .background_workers import shutdown_background_workers
from .routes.ner import create_ner_router
from .routes.ontology import create_ontology_router
from .routes.events import create_workflow_events_router
from .routes.e2e import create_e2e_router

import opa.generation_methods as opa_generation_methods
from opa.generation_methods import generate_ontology_snippet
from gta.AssistantAPI.assistant_api import AssistantAPIClient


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
    await ensure_workflow_event_indexes()


@app.on_event("shutdown")
async def _shutdown_background_worker_pool():
    await asyncio.to_thread(shutdown_background_workers)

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
    def _dispatch_to_loop(loop: asyncio.AbstractEventLoop) -> None:
        thread_future = asyncio.run_coroutine_threadsafe(
            update_progress(
                session_id=session_id,
                owner_user_id=owner_user_id,
                step=step,
                percent=percent,
            ),
            loop,
        )
        _attach_progress_future_logging(thread_future, session_id=session_id)

    try:
        current_loop = asyncio.get_running_loop()

        # If caller provided an explicit target loop and we're currently on a
        # different loop/thread, dispatch there to avoid dropping updates on
        # short-lived worker loops.
        if (
            target_loop
            and target_loop.is_running()
            and target_loop is not current_loop
        ):
            _dispatch_to_loop(target_loop)
            return

        task = current_loop.create_task(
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
            _dispatch_to_loop(target_loop)
            return
        logger.warning(
            "Skipping progress update for session '%s': no running event loop",
            session_id,
        )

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
        "failed to get owl conversion response",
        "failed to get final owl code from assistant",
        "failed to get ontology modeling response",
        "failed to get initial ontology modeling response",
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


app.include_router(
    create_ner_router(),
    tags=["ner"],
)
app.include_router(
    create_ontology_router(
        schedule_progress_update=_schedule_progress_update,
    ),
    tags=["ontology"],
)
app.include_router(
    create_workflow_events_router(),
    tags=["workflow-events"],
)
app.include_router(
    create_e2e_router(),
    tags=["workflow-e2e"],
)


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

            if not selected_annotation:
                selected_annotation = next(
                    (ann for ann in annotations if ann.version == version),
                    annotations[-1] if annotations else None,
                )
                if selected_annotation:
                    logger.warning(
                        "No annotation linked to ontology %s for regest %s; "
                        "falling back to annotation version %s.",
                        version,
                        regest_id,
                        selected_annotation.version,
                    )
                else:
                    raise HTTPException(
                        status_code=404,
                        detail=f"No annotation found for regest {regest_id}",
                    )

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
        raise HTTPException(status_code=500, detail=str(e))


# NER and ontology endpoints moved to dedicated router modules.

if __name__ == "__main__":

    if not GITHUB_TOKEN:
        print(
            "Warning: GITHUB_TOKEN is not set. GitHub API calls will not work.",
            file=sys.stderr,
        )

    try:
        uvicorn_workers = max(1, int(os.getenv("UVICORN_WORKERS", "1")))
    except ValueError:
        uvicorn_workers = 1

    if uvicorn_workers > 1:
        logger.warning(
            "UVICORN_WORKERS=%s configured. If backend child processes keep dying, "
            "set UVICORN_WORKERS=1 (common on memory-constrained hosts).",
            uvicorn_workers,
        )

    uvicorn.run(
        "src.datamodel_workflow.app:app",
        host="0.0.0.0",
        port=8000,
        workers=uvicorn_workers,
    )



