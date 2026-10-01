# ruff: noqa: E402
from contextlib import asynccontextmanager
from collections.abc import AsyncIterator
from typing import Any
from pymongo.asynchronous.collection import AsyncCollection
from dataclasses import replace
import sys
import logging

from .runtime_bootstrap import ensure_stdlib_uuid_preload, install_global_log_redaction

ensure_stdlib_uuid_preload()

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

from .runtime.github_auth import is_github_auth_configured
from .runtime.snapshots import (
    close_snapshot_source,
    get_snapshot_source,
    load_cq_catalogue,
)
from .i18n import tr as _tr
from .request_logging import (
    sanitize_request_body_for_logging,
    should_omit_request_body_logging,
    sanitize_validation_errors,
)
from MongoDBAPI.database_connector import close_mongo_client, get_db
from .mongo_topology import require_transactions
from .routes.ner import create_ner_router
from .routes.ontology import create_ontology_router
from .routes.core_preview import create_core_preview_router
from .routes.github_annotation import create_github_annotation_router
from .routes.github_webhook import create_github_webhook_router
from .routes.datamodel_snapshots import create_snapshot_router
from .routes.threads import create_thread_router
from .routes.thread_dependencies import (
    ExtractionPreparations,
    ThreadPreparations,
    ThreadServices,
    ThreadSources,
)
from .routes.thread_batches import create_batch_router
from .runtime.corpus.sources import reprocessing_source_references
from .runtime.modelling import prepare_modelling_request
from .runtime.extraction import (
    prepare_extraction_candidate,
    prepare_extraction_request,
    prepare_saved_modelling_candidate,
    prepare_released_extraction_request,
)
from .runtime.extraction_publication import prepare_published_extraction
from functools import partial
from .routes.prompts import create_prompt_router
from .routes.validation import create_validation_router
from .runtime.generation import (
    check_branch,
    prepare_request,
    thread_capabilities,
    thread_service,
)
from .runtime.inputs import CurrentCorpusAccess, load_thread_references
from .runtime.exports import export_service
from .export.service import ExportService
from .export.config import ExportConfig
from .application_settings import (
    get_jwt_settings,
    load_database_settings,
    load_http_settings,
    load_github_settings,
)
from .runtime.bounded_execution import configure_sandbox, close_sandbox
from datamodel_workflow.core.text_references import DocumentRef
from datamodel_workflow.core.scopes import ThreadScope
from .threads.repository import ThreadRepository

current_corpus_access = CurrentCorpusAccess(application_settings)
from .routes.issues import create_issue_router
from .routes.regests import create_regests_router
from .routes.corpus import create_corpus_router
from .routes.connections import create_connections_router
from .routes.model_catalog import create_model_catalog_router
from .routes.runners import create_runners_router
from .routes.profile_portrait import create_profile_portrait_router
from .connections.service import COLLECTION as CONNECTIONS_COLLECTION, ConnectionService
from .connections.usage import ConnectionUsageService
from .runtime.credentials import (
    configured_provider_base_urls,
    installation_credentials,
)

installed_provider_credentials = installation_credentials()
from .runtime.runners import build_runner_service
from .runners.service import RunnerService
from .corpus.service import CorpusService
from .runtime.corpus.repository import CorpusRepository
from .runtime.corpus.imports.service import ImportService
from .runtime.corpus.sources import (
    installed_corpus_source,
    normalize_source_document_id,
)

database_settings = load_database_settings()
http_settings = load_http_settings()
github_settings = load_github_settings()
DB_NAME = database_settings.name
RAW_COLLECTION_NAME = database_settings.raw_collection
ANNOTATED_COLLECTION_NAME = database_settings.annotations_collection
ONTOLOGY_COLLECTION_NAME = database_settings.ontologies_collection

# Configure Logging (Adjust level as needed: INFO or DEBUG)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def _app_lifespan(_app: FastAPI) -> AsyncIterator[None]:
    get_jwt_settings()
    try:
        configure_sandbox(application_settings.sandbox)
        await require_transactions(await get_db(DB_NAME))
        await auth.ensure_auth_indexes()
        await branch_storage.ensure_main_branch()
        await ImportService(
            (await _corpus_service()).repository,
            limits=application_settings.project.corpus_imports.limits,
        ).ensure_indexes()
        await ConnectionService(
            (await get_db(DB_NAME))[CONNECTIONS_COLLECTION]
        ).ensure_indexes()
        await ConnectionUsageService(await get_db(DB_NAME)).ensure_indexes()
        await (await _runner_service()).ensure_indexes()
        await (await _export_service()).repository.ensure_indexes()
        yield
    finally:
        close_sandbox()
        close_snapshot_source()
        await close_mongo_client()


app = FastAPI(lifespan=_app_lifespan)
ALLOWED_ORIGINS = http_settings.allowed_origins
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


async def _connection_collection() -> AsyncCollection[dict[str, Any]]:
    collection: AsyncCollection[dict[str, Any]] = (await get_db(DB_NAME))[
        CONNECTIONS_COLLECTION
    ]
    return collection


app.include_router(create_connections_router(_connection_collection))


async def _personal_connections() -> ConnectionService:
    return ConnectionService(
        await _connection_collection(),
        provider_base_urls=configured_provider_base_urls(),
    )


async def _runner_service() -> RunnerService:
    return build_runner_service(
        await get_db(DB_NAME), policy=application_settings.runners
    )


app.include_router(create_runners_router(service_factory=_runner_service))
app.include_router(
    create_model_catalog_router(
        connections=_personal_connections,
        runners=_runner_service,
        routing_policy=application_settings.project.connection_policy,
        installation_credentials=installed_provider_credentials,
    )
)


async def _corpus_service() -> CorpusService[CorpusRepository]:
    return installed_corpus_source(application_settings.project, await get_db(DB_NAME))


app.include_router(
    create_corpus_router(
        service_factory=_corpus_service,
        policy=application_settings.project.corpus_policy,
        policy_reader=current_corpus_access.current_policy,
        imports=application_settings.project.corpus_imports,
    )
)
configured_modelling = application_settings.workflow.modelling
app.include_router(
    create_prompt_router(
        default_source=application_settings.workflow.prompt_source,
        modelling_source=configured_modelling.prompt_source
        if configured_modelling
        else None,
        write_branch=application_settings.workflow.prompt_write_branch,
        corpus_search_policy=configured_modelling.corpus_search
        if configured_modelling
        else None,
    )
)


async def _check_thread_sources(
    repository: ThreadRepository,
    scope: ThreadScope,
    references: tuple[DocumentRef, ...],
) -> None:
    await replace(
        current_corpus_access,
        database=repository.threads.database,
    ).require_frozen_sources(scope.owner_id, references)


async def _check_reprocessing_sources(
    repository: ThreadRepository,
    scope: ThreadScope,
    references: tuple[DocumentRef, ...],
) -> None:
    await replace(
        current_corpus_access, database=repository.threads.database
    ).require_readonly_sources(scope.owner_id, references)


def _current_export_config() -> ExportConfig:
    return application_settings.current().exports


async def _export_service() -> ExportService:
    return export_service(
        await get_db(DB_NAME),
        project_id=application_settings.project.project_id,
        config=_current_export_config,
        check_sources=_check_thread_sources,
    )


_thread_catalogue_reader = (
    partial(
        load_cq_catalogue,
        catalog=application_settings.snapshot_catalog,
        source_factory=get_snapshot_source,
    )
    if application_settings.snapshot_catalog is not None
    else None
)


app.include_router(
    create_thread_router(
        project_id=application_settings.project.project_id,
        capabilities=lambda: thread_capabilities(application_settings),
        publication_repository=application_settings.workflow.publication_repository,
        export_service_factory=_export_service,
        services=ThreadServices(
            service_factory=lambda: thread_service(application_settings),
            check_branch=check_branch,
            corpus_policy=current_corpus_access.allows_read,
            check_frozen_sources=_check_thread_sources,
            catalogue_reader=_thread_catalogue_reader,
            usage_policy=application_settings.project.usage_limits,
        ),
        preparations=ThreadPreparations(
            annotation=lambda body, scope: prepare_request(
                body,
                scope,
                application_settings,
                context_choice=body.context_choice,
            ),
            modelling=partial(prepare_modelling_request, settings=application_settings),
        ),
        extraction=ExtractionPreparations(
            candidate=partial(prepare_extraction_candidate, application_settings),
            saved_candidate=partial(
                prepare_saved_modelling_candidate,
                application_settings,
                check_frozen_sources=_check_thread_sources,
            ),
            run=partial(prepare_extraction_request, application_settings),
            released=partial(prepare_released_extraction_request, application_settings),
            published=partial(
                prepare_published_extraction,
                application_settings,
                check_frozen_sources=_check_thread_sources,
            ),
        ),
        sources=ThreadSources(
            corpus_id=application_settings.project.corpus_id,
            load_documents=lambda document_ids, scope: load_thread_references(
                document_ids, scope, application_settings
            ),
            normalize_document_id=lambda document_id: normalize_source_document_id(
                application_settings.project, document_id
            ),
        ),
    )
)


app.include_router(
    create_batch_router(
        source_references=reprocessing_source_references,
        project_id=application_settings.project.project_id,
        max_batch_documents=application_settings.workflow.max_batch_documents,
        check_reprocessing_sources=_check_reprocessing_sources,
        services=ThreadServices(
            service_factory=lambda: thread_service(application_settings),
            check_branch=check_branch,
            corpus_policy=current_corpus_access.allows_read,
            check_frozen_sources=_check_thread_sources,
            catalogue_reader=_thread_catalogue_reader,
            usage_policy=application_settings.project.usage_limits,
        ),
        preparations=ThreadPreparations(
            annotation=lambda body, scope: prepare_request(
                body,
                scope,
                application_settings,
                context_choice=body.context_choice,
            ),
            modelling=partial(prepare_modelling_request, settings=application_settings),
        ),
        extraction=ExtractionPreparations(
            saved_candidate=partial(
                prepare_saved_modelling_candidate,
                application_settings,
                check_frozen_sources=_check_thread_sources,
            ),
            run=partial(prepare_extraction_request, application_settings),
            released=partial(prepare_released_extraction_request, application_settings),
        ),
    )
)
app.include_router(
    create_snapshot_router(
        catalog=application_settings.snapshot_catalog,
        project_id=application_settings.project.project_id,
        source_factory=get_snapshot_source,
    )
)


def _configured_snapshot_repositories() -> frozenset[str]:
    repositories = {f"HisQu/{application_settings.project.datamodel_source.repository}"}
    catalog = application_settings.snapshot_catalog
    if catalog is not None:
        for module in catalog.modules:
            sources = (module.tbox, *(artifact.source for artifact in module.artifacts))
            repositories.update(
                source.repository
                for source in sources
                if source.ref_type in {"branch", "tag"}
            )
    return frozenset(repositories)


app.include_router(
    create_github_webhook_router(
        secret=(
            github_settings.webhook_secret.get_secret_value()
            if github_settings.webhook_secret is not None
            else ""
        ),
        repositories=_configured_snapshot_repositories(),
        source_factory=get_snapshot_source,
    )
)


async def handle_request_validation_error(
    request: Request, exc: Exception
) -> JSONResponse:
    """
    Log FastAPI request validation failures with sanitized payload snippets.
    """
    if not isinstance(exc, RequestValidationError):
        raise exc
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
        sanitize_validation_errors(list(exc.errors()), request.url.path),
        sanitized_body,
    )
    return JSONResponse(
        status_code=422,
        content={
            "detail": jsonable_encoder(
                sanitize_validation_errors(
                    list(exc.errors()),
                    request.url.path,
                )
            ),
            "message": _tr(request, "common.request_validation_failed"),
        },
    )


app.add_exception_handler(RequestValidationError, handle_request_validation_error)

app.include_router(
    create_ner_router(),
    tags=["ner"],
)
app.include_router(
    create_ontology_router(settings=application_settings),
    tags=["ontology"],
)
app.include_router(
    create_core_preview_router(
        settings=application_settings,
        source_factory=get_snapshot_source,
    ),
    tags=["ontology"],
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

    uvicorn_workers = http_settings.uvicorn_workers

    if uvicorn_workers > 1:
        logger.warning(
            "UVICORN_WORKERS=%s configured. If backend child processes keep dying, "
            "set UVICORN_WORKERS=1 (common on memory-constrained hosts).",
            uvicorn_workers,
        )

    uvicorn.run(
        "datamodel_workflow.app:app",
        host="0.0.0.0",
        port=8000,
        workers=uvicorn_workers,
    )
