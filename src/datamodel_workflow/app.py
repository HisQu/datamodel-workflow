import asyncio
import concurrent.futures
from contextlib import asynccontextmanager
from typing import Optional
import os
import sys
import logging
from types import SimpleNamespace
from dotenv import load_dotenv

from .runtime_bootstrap import ensure_stdlib_uuid_preload, install_global_log_redaction

ensure_stdlib_uuid_preload()

install_global_log_redaction()

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import uvicorn
from . import auth

from .progress_sessions import ensure_progress_indexes, update_progress
from .workflow_events import ensure_workflow_event_indexes
from .github_io import GITHUB_TOKEN
from .ontology_helpers import OPA_FULL_ONTOLOGY_MAX_CHARS
from .background_workers import shutdown_background_workers
from .routes.ner import create_ner_router
from .routes.ontology import create_ontology_router
from .routes.events import create_workflow_events_router
from .routes.e2e import create_e2e_router
from .routes.github_annotation import create_github_annotation_router
from .routes.regests import create_regests_router
from .thread_logging_resilience import resilient_add_message_to_thread

import opa.generation_methods as opa_generation_methods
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
    return await resilient_add_message_to_thread(
        original_add_message=_original_opa_add_message_to_thread,
        thread_id=thread_id,
        message=message,
        user_id=user_id,
        agent=agent,
        transient_errors=TRANSIENT_MONGO_WRITE_ERRORS,
        logger=logger,
        sleep=asyncio.sleep,
    )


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

@asynccontextmanager
async def _app_lifespan(_app: FastAPI):
    await auth.ensure_auth_indexes()
    await ensure_progress_indexes()
    await ensure_workflow_event_indexes()
    try:
        yield
    finally:
        await asyncio.to_thread(shutdown_background_workers)


app = FastAPI(lifespan=_app_lifespan)
ALLOWED_ORIGINS = os.getenv("ALLOWED_ORIGINS", "*").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(auth.router, prefix="/auth", tags=["auth"])


async def handle_request_validation_error(request: Request, exc: RequestValidationError):
    """
    Log FastAPI request validation payloads to make 422 causes actionable in production logs.
    """
    body_bytes = await request.body()
    body_text = body_bytes.decode("utf-8", errors="replace") if body_bytes else ""
    logger.warning(
        "Request validation failed for %s %s: errors=%s body=%s",
        request.method,
        request.url.path,
        exc.errors(),
        body_text,
    )
    return JSONResponse(
        status_code=422,
        content={"detail": exc.errors()},
    )

app.add_exception_handler(RequestValidationError, handle_request_validation_error)

# Keep OPA's own runtime guardrail in sync with configured startup value.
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
app.include_router(
    create_github_annotation_router(),
    tags=["github-annotation"],
)
app.include_router(
    create_regests_router(
        db_name=DB_NAME,
        raw_collection_name=RAW_COLLECTION_NAME,
        annotated_collection_name=ANNOTATED_COLLECTION_NAME,
        ontology_collection_name=ONTOLOGY_COLLECTION_NAME,
    ),
    tags=["regests"],
)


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



