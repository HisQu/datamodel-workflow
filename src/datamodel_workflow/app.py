# ruff: noqa: E402
import asyncio
import concurrent.futures
from contextlib import asynccontextmanager
from dataclasses import replace
from typing import Optional
import os
import sys
import logging

from .runtime_bootstrap import ensure_stdlib_uuid_preload, install_global_log_redaction

ensure_stdlib_uuid_preload()

from .upstream_compat import install_all_upstream_compat_patches
from .env import capture_application_environment, load_application_runtime

install_global_log_redaction()
# Capture application settings before compatibility bootstrap mutates process values.
application_environment = capture_application_environment()
application_settings = load_application_runtime(environ=application_environment)

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import uvicorn
from . import auth
from . import branch_storage

from .progress_sessions import ensure_progress_indexes, update_progress
from .workflow_events import ensure_workflow_event_indexes
from .github_io import is_github_auth_configured
from .runtime.snapshots import close_snapshot_source, get_snapshot_source, load_cq_catalogue
from .i18n import tr as _tr
from .ontology_helpers import OPA_FULL_ONTOLOGY_MAX_CHARS
from .request_logging import (
    sanitize_request_body_for_logging,
    should_omit_request_body_logging,
    sanitize_validation_errors,
)
from .background_workers import shutdown_background_workers
from MongoDBAPI.database_connector import close_mongo_client, get_db
from .routes.ner import create_ner_router
from .routes.ontology import create_ontology_router
from .routes.core_preview import create_core_preview_router
from .routes.events import create_workflow_events_router
from .routes.e2e import create_e2e_router
from .routes.github_annotation import create_github_annotation_router
from .routes.github_webhook import create_github_webhook_router
from .routes.datamodel_snapshots import create_snapshot_router
from .routes.threads import create_thread_router
from .routes.thread_batches import create_batch_router
from .runtime.modelling import prepare_modelling_request
from .runtime.extraction import (
    prepare_extraction_candidate, prepare_extraction_request,
    prepare_saved_modelling_candidate,
)
from functools import partial
from .routes.prompts import create_prompt_router
from .routes.validation import create_validation_router
from .runtime.generation import check_branch, prepare_request, thread_capabilities, thread_service
from .runtime.inputs import CurrentCorpusAccess, load_thread_references
from .text_references import DocumentRef
from .threads.models import ThreadScope
from .threads.repository import ThreadRepository

current_corpus_access = CurrentCorpusAccess(application_settings.project,
                                            application_environment)
from .routes.issues import create_issue_router
from .routes.regests import create_regests_router
from .routes.corpus import create_corpus_router
from .routes.connections import create_connections_router
from .routes.model_catalog import create_model_catalog_router
from .routes.runners import create_runners_router
from .routes.profile_portrait import create_profile_portrait_router
from .connections.service import COLLECTION as CONNECTIONS_COLLECTION, ConnectionService
from .connections.usage import ConnectionUsageService
from .generation.credentials import configured_provider_base_urls
from .runtime.runners import build_runner_service
from .corpus.service import CorpusService
from .corpus.imports.service import ImportService
from .projects.corpus_sources import installed_corpus_source, normalize_source_document_id

DB_NAME = os.getenv("MONGO_DB", "UserData")
RAW_COLLECTION_NAME = os.getenv("RG_RAW_COLLECTION", "RG_raw")
ANNOTATED_COLLECTION_NAME = os.getenv("ANNOTATION_COLLECTION", "annotations")
ONTOLOGY_COLLECTION_NAME = os.getenv("ONTOLOGIES_COLLECTION", "ontologies")

# Configure Logging (Adjust level as needed: INFO or DEBUG)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)
install_all_upstream_compat_patches()


@asynccontextmanager
async def _app_lifespan(_app: FastAPI):
    await auth.ensure_auth_indexes()
    await branch_storage.ensure_main_branch()
    await ensure_progress_indexes()
    await ensure_workflow_event_indexes()
    await ImportService(
        (await _corpus_service()).repository,
        limits=application_settings.project.corpus_imports.limits,
    ).ensure_indexes()
    await ConnectionService((await get_db(DB_NAME))[CONNECTIONS_COLLECTION]).ensure_indexes()
    await ConnectionUsageService(await get_db(DB_NAME)).ensure_indexes()
    await (await _runner_service()).ensure_indexes()
    try:
        yield
    finally:
        try:
            await asyncio.to_thread(shutdown_background_workers)
        finally:
            close_snapshot_source()
            await close_mongo_client()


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
app.include_router(create_profile_portrait_router(application_settings.portrait))
app.include_router(create_validation_router())


async def _connection_collection():
    return (await get_db(DB_NAME))[CONNECTIONS_COLLECTION]


app.include_router(create_connections_router(_connection_collection))


async def _personal_connections() -> ConnectionService:
    return ConnectionService(
        await _connection_collection(), provider_base_urls=configured_provider_base_urls(),
    )


async def _runner_service():
    return build_runner_service(await get_db(DB_NAME), policy=application_settings.runners)


app.include_router(create_runners_router(service_factory=_runner_service))
app.include_router(create_model_catalog_router(
    connections=_personal_connections, runners=_runner_service,
))


async def _corpus_service() -> CorpusService:
    return installed_corpus_source(application_settings.project, await get_db(DB_NAME))


app.include_router(create_corpus_router(
    service_factory=_corpus_service, policy=application_settings.project.corpus_policy,
    policy_reader=current_corpus_access.current_policy,
    imports=application_settings.project.corpus_imports,
))
configured_modelling = application_settings.workflow.modelling
app.include_router(create_prompt_router(
    default_source=application_settings.workflow.prompt_source,
    modelling_source=configured_modelling.prompt_source if configured_modelling else None,
    write_branch=application_settings.workflow.prompt_write_branch,
    corpus_search_policy=configured_modelling.corpus_search if configured_modelling else None,
))
async def _check_thread_sources(
    repository: ThreadRepository, scope: ThreadScope, references: tuple[DocumentRef, ...],
) -> None:
    await replace(
        current_corpus_access, database=repository.threads.database,
    ).require_frozen_sources(scope.owner_id, references)


app.include_router(create_thread_router(
    project_id=application_settings.project.project_id,
    corpus_policy=current_corpus_access.allows_read,
    service_factory=lambda: thread_service(application_settings),
    prepare=lambda body, scope: prepare_request(
        body, scope, application_settings, context_choice=body.context_choice,
    ),
    check_branch=check_branch,
    prepare_model=partial(prepare_modelling_request, settings=application_settings),
    extraction_candidate=partial(prepare_extraction_candidate, application_settings),
    saved_extraction_candidate=partial(
        prepare_saved_modelling_candidate, application_settings,
        check_frozen_sources=_check_thread_sources,
    ),
    prepare_extraction=partial(prepare_extraction_request, application_settings),
    load_documents=lambda document_ids, scope: load_thread_references(
        document_ids, scope, application_settings
    ),
    normalize_document_id=lambda document_id: normalize_source_document_id(
        application_settings.project, document_id
    ),
    corpus_id=application_settings.project.corpus_id,
    capabilities=lambda: thread_capabilities(application_settings),
    publication_repository=application_settings.workflow.publication_repository,
    check_frozen_sources=_check_thread_sources,
    catalogue_reader=partial(
        load_cq_catalogue, catalog=application_settings.snapshot_catalog,
        source_factory=get_snapshot_source,
    ) if application_settings.snapshot_catalog is not None else None,
))


app.include_router(create_batch_router(
    project_id=application_settings.project.project_id,
    corpus_policy=current_corpus_access.allows_read,
    service_factory=lambda: thread_service(application_settings),
    prepare=lambda body, scope: prepare_request(
        body, scope, application_settings, context_choice=body.context_choice,
    ),
    check_branch=check_branch,
    prepare_model=partial(prepare_modelling_request, settings=application_settings),
    max_batch_documents=application_settings.workflow.max_batch_documents,
    check_frozen_sources=_check_thread_sources,
    saved_candidate=partial(
        prepare_saved_modelling_candidate, application_settings,
        check_frozen_sources=_check_thread_sources,
    ),
    prepare_extraction=partial(prepare_extraction_request, application_settings),
))
app.include_router(create_snapshot_router(
    catalog=application_settings.snapshot_catalog,
    project_id=application_settings.project.project_id,
    source_factory=get_snapshot_source,
))


def _configured_snapshot_repositories() -> frozenset[str]:
    repositories = {f"HisQu/{application_settings.project.datamodel_source.repository}"}
    catalog = application_settings.snapshot_catalog
    if catalog is not None:
        for module in catalog.modules:
            sources = (module.tbox, *(artifact.source for artifact in module.artifacts))
            repositories.update(
                source.repository for source in sources if source.ref_type in {"branch", "tag"}
            )
    return frozenset(repositories)


app.include_router(create_github_webhook_router(
    secret=os.environ.get("GITHUB_WEBHOOK_SECRET", ""),
    repositories=_configured_snapshot_repositories(),
    source_factory=get_snapshot_source,
))


async def handle_request_validation_error(
    request: Request, exc: RequestValidationError
):
    """
    Log FastAPI request validation failures with sanitized payload snippets.
    """
    if should_omit_request_body_logging(request.url.path):
        sanitized_body = "<omitted for sensitive route>"
    else:
        body_bytes = await request.body()
        sanitized_body = sanitize_request_body_for_logging(
            body_bytes,
            path=request.url.path,
            content_type=request.headers.get("content-type", ""),
        )
    logger.warning(
        "Request validation failed for %s %s: errors=%s body=%s",
        request.method,
        request.url.path,
        sanitize_validation_errors(exc.errors(), request.url.path),
        sanitized_body,
    )
    return JSONResponse(
        status_code=422,
        content={
            "detail": jsonable_encoder(sanitize_validation_errors(
                exc.errors(), request.url.path,
            )),
            "message": _tr(request, "common.request_validation_failed"),
        },
    )


app.add_exception_handler(RequestValidationError, handle_request_validation_error)

# Keep OPA's own runtime guardrail in sync with configured startup value.
os.environ["OPA_FULL_ONTOLOGY_MAX_CHARS"] = str(OPA_FULL_ONTOLOGY_MAX_CHARS)
os.environ.setdefault("OPA_REQUIRE_ONTOLOGY_REF", "true")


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
        if target_loop and target_loop.is_running() and target_loop is not current_loop:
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
    create_ner_router(settings=application_settings),
    tags=["ner"],
)
app.include_router(
    create_ontology_router(
        schedule_progress_update=_schedule_progress_update,
        settings=application_settings,
    ),
    tags=["ontology"],
)
app.include_router(
    create_core_preview_router(
        settings=application_settings, source_factory=get_snapshot_source,
    ),
    tags=["ontology"],
)
app.include_router(
    create_workflow_events_router(),
    tags=["workflow-events"],
)
app.include_router(
    create_e2e_router(settings=application_settings),
    tags=["workflow-e2e"],
)
app.include_router(
    create_github_annotation_router(),
    tags=["github-annotation"],
)
app.include_router(
    create_issue_router(),
    tags=["issues"],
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
    if not is_github_auth_configured():
        print(
            "Warning: GitHub App auth is not configured. GitHub API calls will not work.",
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
